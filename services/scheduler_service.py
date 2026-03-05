"""
调度器 Service - 任务扫描和触发逻辑
"""
import threading
import time
import hmac
import hashlib
import base64
import urllib.parse
import urllib.request
from redis import Redis
import uuid
import json
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

from repositories.task_repository import TaskRepository
from repositories.notification_repository import NotificationRepository
from services.task_service import TaskService
from utils.time_utils import get_shanghai_now
from models.models import TaskStatus, TaskType
from config import settings
from utils.scheduler import get_scheduler

# 可选的 Redis 客户端
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..'))
try:
    from Redis.redis_client import get_redis_client
    from Redis.redis_config import get_redis_config
    REDIS_AVAILABLE = True
except Exception:
    REDIS_AVAILABLE = False

logger = logging.getLogger(__name__)

# 全局锁（保护 Redis 操作）
redis_operation_lock = threading.Lock()


def seek_clock_task():
    """
    定时扫描即将触发的任务（APScheduler 调用）
    逻辑：
    - 找到 5 分钟窗内的 pending 任务
    - 原子更新为 triggered 并记录 triggered_at
    - 按类型启动精确触发线程（普通/执行流）
    """
    task_repo = TaskRepository()
    notification_repo = NotificationRepository()

    redis_client = None
    if REDIS_AVAILABLE:
        try:
            redis_client = get_redis_client(get_redis_config())
            if not redis_client.connect():
                logger.warning("Redis 连接失败，将跳过消息推送")
                redis_client = None
        except Exception as e:
            logger.warning(f"Redis 初始化失败: {e}")
            redis_client = None

    execution_id = str(uuid.uuid4())

    try:
        shanghai_now = get_shanghai_now()

        # 简单分布式锁（如有 Redis）
        lock_acquired = False
        lock_key = "seek_clock_task_lock"
        if redis_client:
            try:
                lock_acquired = redis_client.set_value(lock_key, execution_id, expire=300)
                if not lock_acquired:
                    logger.info("另一个实例正在执行，跳过本次扫描")
                    return
            except Exception as e:
                logger.warning(f"获取锁失败: {e}，继续执行")
                lock_acquired = False

        try:
            try:
                repair_repeat_task_status()
            except Exception:
                pass
            upcoming_tasks = task_repo.find_pending_tasks(window_minutes=5)
            logger.info(f"[{execution_id}] 扫描到 {len(upcoming_tasks)} 个待处理任务")

            triggered_count = 0
            skipped_count = 0

            for task in upcoming_tasks:
                try:
                    # 解析触发时间
                    trigger_val = task.get('trigger_time')
                    if isinstance(trigger_val, str):
                        trigger_time = datetime.fromisoformat(trigger_val.replace('Z', '+00:00'))
                        if trigger_time.tzinfo is None:
                            trigger_time = trigger_time.replace(tzinfo=shanghai_now.tzinfo)
                    elif isinstance(trigger_val, datetime):
                        trigger_time = trigger_val if trigger_val.tzinfo else trigger_val.replace(tzinfo=shanghai_now.tzinfo)
                    else:
                        trigger_time = shanghai_now

                    seconds_to_trigger = (trigger_time - shanghai_now).total_seconds()
                    if seconds_to_trigger > 300:
                        continue

                    # 原子更新 pending -> triggered
                    from bson import ObjectId
                    task_id = task['_id'] if isinstance(task['_id'], ObjectId) else ObjectId(task['_id'])
                    success = task_repo.atomic_update(
                        {"_id": task_id, "status": TaskStatus.PENDING},
                        {"$set": {
                            "status": TaskStatus.TRIGGERED,
                            "triggered_at": shanghai_now.isoformat(),
                            "processing_execution_id": execution_id
                        }}
                    )
                    if not success:
                        skipped_count += 1
                        continue

                    # 注册精确触发作业（替代线程睡眠，防止长时间等待失败）
                    try:
                        schedule_task_exact(task)
                        logger.info(f"任务 '{task.get('name')}' 已注册精确触发作业")
                    except Exception as _e:
                        logger.warning(f"注册精确触发失败，使用线程触发回退: {_e}")
                        if task.get('task_type') == TaskType.WORKFLOW:
                            t = threading.Thread(target=asyncio.run, args=(trigger_workflow_task(task, trigger_time, execution_id),), daemon=False)
                        else:
                            t = threading.Thread(target=delayed_trigger_task, args=(task, trigger_time, execution_id, redis_client, notification_repo), daemon=False)
                        t.start()

                    triggered_count += 1
                    logger.info(f"任务 '{task.get('name')}' 已安排触发，倒计时 {max(0, seconds_to_trigger):.0f}秒")
                except Exception as task_err:
                    logger.error(f"处理任务失败: {task_err}")
                    continue

            logger.info(f"[{execution_id}] 扫描完成: 触发{triggered_count}个, 跳过{skipped_count}个")
        finally:
            if redis_client and lock_acquired:
                try:
                    redis_client.delete_keys(lock_key)
                except Exception:
                    pass
    except Exception as e:
        logger.error(f"扫描任务时发生错误: {e}")


def delayed_trigger_task(
    task_data: dict,
    trigger_time: datetime,
    execution_id: str,
    redis_client,
    notification_repo: NotificationRepository
):
    """
    延迟触发任务：等待到精确时间后发送通知
    - 发送通知到所有 assigned_users
    - 创建 notification_history 记录
    - 任务保持 triggered 状态，等待手动确认
    """
    try:
        # 等待到触发时刻
        shanghai_now = get_shanghai_now()
        delay_seconds = (trigger_time - shanghai_now).total_seconds()
        if delay_seconds > 0:
            time.sleep(delay_seconds)

        actual_trigger_time = get_shanghai_now()
        logger.info(f"[TRIGGER] 任务 '{task_data.get('name')}' 触发，时间: {actual_trigger_time.isoformat()}")
    
        # 通知历史
        recipients = []
        for user in task_data.get('assigned_users', []):
            recipients.append({
                "user_id": user['user_id'],
                "name": user['name'],
                "ding_id": user['ding_id'],
                "send_status": "pending",
                "send_time": None
            })
        notification_data = {
            "task_id": str(task_data['_id']),
            "task_name": task_data['name'],
            "trigger_time": task_data['trigger_time'],
            "actual_trigger_time": actual_trigger_time.isoformat(),
            "recipients": recipients,
            "notification_type": "ding"
        }
        notification_repo.create(notification_data)

        # WebSocket 广播（通过主事件循环）
        try:
            from api.v1.websocket import notify_task_triggered
            from utils import app_state
            payload = dict(task_data)
            payload["triggered_at"] = actual_trigger_time.isoformat()
            if isinstance(payload.get("trigger_time"), datetime):
                payload["trigger_time"] = payload["trigger_time"].isoformat()
            if app_state.event_loop:
                asyncio.run_coroutine_threadsafe(notify_task_triggered(payload), app_state.event_loop)
        except Exception as _e:
            logger.warning(f"WebSocket广播失败: {_e}")

        pushed_once = False
        try:
            assigned_users_for_ding = [{"user_id": u['user_id'], "name": u['name'], "ding_id": u['ding_id']} for u in task_data.get('assigned_users', [])]
            redis_message = {
                "task_id": str(task_data['_id']),
                "name": task_data['name'],
                "message": task_data['message'],
                "trigger_time": task_data['trigger_time'].isoformat() if isinstance(task_data['trigger_time'], datetime) else task_data['trigger_time'],
                "triggered_at": actual_trigger_time.isoformat(),
                "assigned_users": assigned_users_for_ding,
                "priority": task_data.get('priority', 'normal'),
                "execution_id": execution_id,
                "precision_triggered": True
            }
            queue_name = getattr(settings, "NOTIFY_QUEUE_NAME", "clock_tasks")
            clock_queue = "clock_tasks"

            if redis_client:
                try:
                    with redis_operation_lock:
                        attempts = 0
                        while attempts < 3 and not pushed_once:
                            attempts += 1
                            try:
                                qlen = redis_client.push_to_list(queue_name, json.dumps(redis_message))
                                pushed_once = bool(qlen and qlen > 0)
                                if pushed_once:
                                    logger.info(f"[SUCCESS] 任务已发送到Redis队列({queue_name}): {task_data.get('name')}, 队列长度: {qlen}")
                                else:
                                    logger.warning(f"[WARNING] Redis推送可能失败({queue_name}) 尝试{attempts}: {task_data.get('name')}")
                            except Exception as _re:
                                logger.warning(f"[WARNING] Redis推送异常({queue_name}) 尝试{attempts}: {_re}")
                                time.sleep(0.5 * attempts)
                        if not pushed_once and queue_name != clock_queue:
                            alt_len = redis_client.push_to_list(clock_queue, json.dumps(redis_message))
                            pushed_once = bool(alt_len and alt_len > 0)
                            if pushed_once:
                                logger.info(f"[SUCCESS] 任务已同步到默认队列({clock_queue}): {task_data.get('name')}, 队列长度: {alt_len}")
                            else:
                                logger.warning(f"[WARNING] 默认队列同步可能失败({clock_queue}): {task_data.get('name')}")
                except Exception as redis_error:
                    logger.error(f"[ERROR] Redis操作失败: {str(redis_error)}")

            if not pushed_once:
                try:
                    notify_db = getattr(settings, "NOTIFY_REDIS_DB", 0)
                    r_conf = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, password=settings.REDIS_PASSWORD, db=notify_db, decode_responses=True)
                    attempts2 = 0
                    while attempts2 < 3 and not pushed_once:
                        attempts2 += 1
                        try:
                            qlen2 = r_conf.lpush(queue_name, json.dumps(redis_message))
                            pushed_once = bool(qlen2 and qlen2 > 0)
                            if pushed_once:
                                logger.info(f"[SUCCESS] 任务已发送到Redis队列(DB:{notify_db}, {queue_name}): {task_data.get('name')}, 队列长度: {qlen2}")
                            else:
                                logger.warning(f"[WARNING] Redis推送可能失败(DB:{notify_db}, {queue_name}) 尝试{attempts2}: {task_data.get('name')}")
                        except Exception as _e2:
                            logger.warning(f"[WARNING] 直连Redis推送异常(DB:{notify_db}, {queue_name}) 尝试{attempts2}: {_e2}")
                            time.sleep(0.5 * attempts2)
                    if not pushed_once and queue_name != clock_queue:
                        alt_len2 = r_conf.lpush(clock_queue, json.dumps(redis_message))
                        pushed_once = bool(alt_len2 and alt_len2 > 0)
                        if pushed_once:
                            logger.info(f"[SUCCESS] 任务已同步到默认队列(DB:{notify_db}, {clock_queue}): {task_data.get('name')}, 队列长度: {alt_len2}")
                        else:
                            logger.warning(f"[WARNING] 默认队列同步可能失败(DB:{notify_db}, {clock_queue}): {task_data.get('name')}")
                except Exception as e:
                    logger.error(f"[ERROR] 直连Redis推送失败(DB:{getattr(settings, 'NOTIFY_REDIS_DB', 0)}): {e}")
        except Exception:
            pass
        try:
            webhook = getattr(settings, "DINGTALK_WEBHOOK", None)
            secret = getattr(settings, "DINGTALK_SECRET", None)
            if webhook:
                text = f"任务触发\n名称: {task_data.get('name')}\n时间: {actual_trigger_time.strftime('%Y-%m-%d %H:%M:%S')}\n内容: {task_data.get('message') or ''}"
                ts = str(int(time.time() * 1000))
                url = webhook
                if secret:
                    sign_str = f"{ts}\n{secret}"
                    sign_bytes = hmac.new(secret.encode('utf-8'), sign_str.encode('utf-8'), hashlib.sha256).digest()
                    sign = base64.b64encode(sign_bytes).decode('utf-8')
                    parsed = urllib.parse.urlparse(url)
                    q = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
                    q.append(("timestamp", ts))
                    q.append(("sign", sign))
                    url = urllib.parse.urlunparse(parsed._replace(query=urllib.parse.urlencode(q)))
                payload = json.dumps({"msgtype": "text", "text": {"content": text}}).encode('utf-8')
                req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    code = resp.getcode()
                    if 200 <= code < 300:
                        logger.info("[DING] 推送成功")
                    else:
                        logger.warning(f"[DING] 推送返回码: {code}")
        except Exception as e:
            logger.error(f"[DING] 推送失败: {e}")
    
        try:
            is_repeat = (not task_data.get('is_one_time', True)) or bool(task_data.get('repeat_pattern')) or bool(task_data.get('cron_expression')) or bool(task_data.get('weekdays')) or bool(task_data.get('end_date'))
            need_conf = task_data.get('need_confirmation', True)
            if is_repeat or not need_conf:
                repo_check = TaskRepository()
                current = repo_check.find_by_id(str(task_data['_id']))
                if current and current.get('status') == TaskStatus.TRIGGERED:
                    from services.task_service import TaskService
                    task_service = TaskService()
                    result = task_service.confirm_task(str(task_data['_id']), 'system_auto')
                    if result.get('status') == 'success':
                        logger.info(f"[AUTO-CONFIRM] 任务 '{task_data.get('name')}' 已自动确认完成")
                    else:
                        logger.warning(f"[AUTO-CONFIRM] 任务 '{task_data.get('name')}' 自动确认失败")
            else:
                logger.info(f"[INFO] 任务 '{task_data.get('name')}' 已触发，等待用户确认")
        except Exception as e:
            logger.error(f"[AUTO-CONFIRM] 自动确认异常: {str(e)}")
        return True
    except Exception as e:
        logger.error(f"[ERROR] 延迟触发任务失败 - Task: {task_data.get('name')}, Error: {str(e)}")
        return False


async def trigger_workflow_task(task_data: dict, trigger_time: datetime, execution_id: str):
    """触发工作流任务"""
    from services.workflow_scheduler import workflow_scheduler
    try:
        shanghai_now = get_shanghai_now()
        delay_seconds = (trigger_time - shanghai_now).total_seconds()
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)
        logger.info(f"[WORKFLOW] 开始执行工作流任务: {task_data.get('name')}")
        success = await workflow_scheduler.execute_workflow_task(task_data)
        if success:
            logger.info(f"[WORKFLOW] 工作流任务执行成功: {task_data.get('name')}")
        else:
            logger.error(f"[WORKFLOW] 工作流任务执行失败: {task_data.get('name')}")
    except Exception as e:
        logger.error(f"[WORKFLOW] 工作流任务执行异常 - Task: {task_data.get('name')}, Error: {str(e)}")
def repair_repeat_task_status():
    task_repo = TaskRepository()
    task_service = TaskService()
    try:
        triggered = task_repo.find_many({"status": TaskStatus.TRIGGERED})
        for t in triggered:
            repeat_related = bool(t.get("repeat_pattern")) or bool(t.get("cron_expression")) or bool(t.get("weekdays")) or bool(t.get("end_date"))
            if repeat_related and t.get("is_one_time", True):
                try:
                    task_repo.update(str(t["_id"]), {"is_one_time": False})
                except Exception:
                    pass
            if not t.get("is_one_time", True):
                try:
                    ta = t.get("triggered_at")
                    if ta:
                        from utils.time_utils import parse_datetime_with_tz, get_shanghai_now
                        dt = parse_datetime_with_tz(ta) if isinstance(ta, str) else ta
                        now = get_shanghai_now()
                        if (now - dt).total_seconds() > 60:
                            task_service.confirm_task(str(t["_id"]), "system_repair")
                except Exception:
                    pass
    except Exception:
        pass

def execute_task_now(task_id: str) -> bool:
    try:
        repo = TaskRepository()
        notification_repo = NotificationRepository()
        task = repo.find_by_id(task_id)
        if not task:
            return False
        shanghai_now = get_shanghai_now()
        try:
            from bson import ObjectId
            obj_id = ObjectId(task_id)
            repo.atomic_update({"_id": obj_id, "status": TaskStatus.PENDING}, {"$set": {"status": TaskStatus.TRIGGERED, "triggered_at": shanghai_now.isoformat()}})
        except Exception:
            pass
        if task.get('task_type') == TaskType.WORKFLOW:
            try:
                from services.workflow_scheduler import workflow_scheduler
                import asyncio as _asyncio
                _asyncio.run(workflow_scheduler.execute_workflow_task(task))
            except Exception:
                return False
            return True
        recipients = []
        for u in task.get('assigned_users', []):
            recipients.append({"user_id": u['user_id'], "name": u['name'], "ding_id": u['ding_id'], "send_status": "pending", "send_time": None})
        notification_repo.create({"task_id": str(task['_id']), "task_name": task['name'], "trigger_time": task['trigger_time'], "actual_trigger_time": shanghai_now.isoformat(), "recipients": recipients, "notification_type": "ding"})
        try:
            from api.v1.websocket import notify_task_triggered
            from utils import app_state
            payload = dict(task)
            payload["triggered_at"] = shanghai_now.isoformat()
            if isinstance(payload.get("trigger_time"), datetime):
                payload["trigger_time"] = payload["trigger_time"].isoformat()
            if app_state.event_loop:
                asyncio.run_coroutine_threadsafe(notify_task_triggered(payload), app_state.event_loop)
        except Exception:
            pass
        try:
            assigned_users_for_ding = [{"user_id": u['ding_id'], "name": u['name'], "ding_id": u['ding_id']} for u in task.get('assigned_users', [])]
            redis_message = {"task_id": str(task['_id']), "name": task['name'], "message": task['message'], "trigger_time": task['trigger_time'].isoformat() if isinstance(task['trigger_time'], datetime) else task['trigger_time'], "triggered_at": shanghai_now.isoformat(), "assigned_users": assigned_users_for_ding, "priority": task.get('priority', 'normal'), "execution_id": str(uuid.uuid4()), "precision_triggered": True}
            queue_name = getattr(settings, "NOTIFY_QUEUE_NAME", "clock_tasks")
            clock_queue = "clock_tasks"
            notify_db = getattr(settings, "NOTIFY_REDIS_DB", 0)
            r_conf = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, password=settings.REDIS_PASSWORD, db=notify_db, decode_responses=True)
            pushed_once = False
            try:
                qlen = r_conf.lpush(queue_name, json.dumps(redis_message))
                pushed_once = bool(qlen and qlen > 0)
            except Exception:
                pushed_once = False
            if not pushed_once and queue_name != clock_queue:
                try:
                    alt_len = r_conf.lpush(clock_queue, json.dumps(redis_message))
                    pushed_once = bool(alt_len and alt_len > 0)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            if not task.get('is_one_time', True):
                TaskService().confirm_task(str(task['_id']), 'system_auto')
        except Exception:
            pass
        return True
    except Exception:
        return False

def schedule_task_exact(task: dict) -> bool:
    try:
        scheduler = get_scheduler()
        if not scheduler:
            return False
        trigger_val = task.get('trigger_time')
        if isinstance(trigger_val, str):
            run_dt = datetime.fromisoformat(trigger_val.replace('Z', '+00:00'))
        else:
            run_dt = trigger_val
        shanghai_now = get_shanghai_now()
        if run_dt and run_dt.tzinfo is None:
            run_dt = run_dt.replace(tzinfo=shanghai_now.tzinfo)
        elif run_dt:
            run_dt = run_dt.astimezone(shanghai_now.tzinfo)
        job_id = f"task:{task['_id']}"
        from apscheduler.triggers.date import DateTrigger
        scheduler.add_job(func=execute_task_now, trigger=DateTrigger(run_date=run_dt, timezone=settings.TIMEZONE), id=job_id, args=[str(task['_id'])], replace_existing=True, coalesce=True, misfire_grace_time=60)
        return True
    except Exception:
        return False

def schedule_pending_tasks_on_start():
    try:
        repo = TaskRepository()
        tasks = repo.find_pending_tasks(window_minutes=1440)
        for t in tasks:
            schedule_task_exact(t)
    except Exception:
        pass
