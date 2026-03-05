"""
任务 Service - 业务逻辑层
"""
from typing import List, Optional, Tuple
from repositories.task_repository import TaskRepository
from repositories.user_repository import UserRepository
from repositories.notification_repository import NotificationRepository
from models.models import TaskStatus, TaskPriority, TaskType, WorkflowStatus
from utils.time_utils import calculate_next_trigger_time, is_overdue, get_shanghai_now
from schemas.task_schema import TaskCreate, TaskUpdate, TaskListQuery
from datetime import datetime, timedelta
import pytz


class TaskService:
    """任务业务逻辑"""

    def __init__(self):
        self.task_repo = TaskRepository()
        self.user_repo = UserRepository()
        self.notification_repo = NotificationRepository()

    def create_task(self, task_data: TaskCreate) -> dict:
        """创建任务"""
        # 验证分配的用户是否存在
        user_ids = [user.user_id for user in task_data.assigned_users]
        existing_users = self.user_repo.find_by_ids(user_ids)

        if len(existing_users) != len(user_ids):
            raise ValueError("部分用户不存在")

        # 构建任务数据
        task_dict = task_data.model_dump()
        task_dict["assigned_users"] = [user.model_dump() for user in task_data.assigned_users]
        task_dict["status"] = TaskStatus.PENDING

        try:
            from utils.time_utils import parse_datetime_with_tz, get_shanghai_now
            if task_dict.get("trigger_time"):
                aware = parse_datetime_with_tz(task_dict["trigger_time"])
                task_dict["trigger_time"] = aware.replace(tzinfo=None)
            if task_dict.get("task_type") == TaskType.WORKFLOW and task_dict.get("workflow_config"):
                wf = task_dict.get("workflow_config") or {}
                notify_val = wf.get("result_notify_time")
                trig_val = task_dict.get("trigger_time")
                if notify_val and trig_val:
                    from datetime import datetime, timedelta
                    tzinfo = get_shanghai_now().tzinfo
                    trig_dt = trig_val if isinstance(trig_val, datetime) else datetime.fromisoformat(str(trig_val).replace('Z', '+00:00'))
                    if trig_dt.tzinfo is None:
                        trig_dt = trig_dt.replace(tzinfo=tzinfo)
                    if isinstance(notify_val, str):
                        notify_dt = datetime.fromisoformat(notify_val.replace('Z', '+00:00'))
                    else:
                        notify_dt = notify_val
                    if notify_dt.tzinfo is None:
                        notify_dt = notify_dt.replace(tzinfo=tzinfo)
                    delta = notify_dt - trig_dt
                    if delta.total_seconds() <= 0:
                        delta = timedelta(minutes=1)
                    new_notify = trig_dt + delta
                    wf["result_notify_time"] = new_notify.replace(tzinfo=None)
                    wf["notify_offset_minutes"] = max(1, int(delta.total_seconds() // 60))
                    task_dict["workflow_config"] = wf
        except Exception:
            pass

        repeat_related = any([
            bool(task_dict.get("repeat_pattern")),
            bool(task_dict.get("cron_expression")),
            bool(task_dict.get("weekdays")),
            bool(task_dict.get("end_date"))
        ])
        if repeat_related:
            task_dict["is_one_time"] = False

        # 创建任务
        task_id = self.task_repo.create(task_dict)
        try:
            repo = self.task_repo
            task_fresh = repo.find_by_id(task_id)
            if task_fresh and task_fresh.get("status") == TaskStatus.PENDING:
                from services.scheduler_service import schedule_task_exact
                schedule_task_exact(task_fresh)
        except Exception:
            pass

        return {
            "status": "success",
            "message": "任务创建成功",
            "task_id": task_id
        }

    def get_task(self, task_id: str) -> Optional[dict]:
        """获取任务详情"""
        task = self.task_repo.find_by_id(task_id)
        if not task:
            return None

        # 计算是否逾期
        if task["status"] == TaskStatus.TRIGGERED and task.get("triggered_at"):
            # 获取need_confirmation设置，老数据默认为True（需要确认）
            need_confirmation = task.get("need_confirmation", True)
            task["is_overdue"] = is_overdue(task["triggered_at"], need_confirmation=need_confirmation)
        else:
            task["is_overdue"] = False

        return task

    def get_tasks(self, query: TaskListQuery) -> Tuple[List[dict], int, bool]:
        """获取任务列表"""
        tasks, total = self.task_repo.find_tasks_by_filters(
            days=query.days,
            priority=query.priority,
            status=query.status,
            task_type=query.task_type,
            assigned_user=query.assigned_user,
            creator_id=query.creator_id,
            search=query.search,
            skip=(query.page - 1) * query.limit,
            limit=query.limit
        )

        # 计算每个任务是否逾期
        for task in tasks:
            if task["status"] == TaskStatus.TRIGGERED and task.get("triggered_at"):
                # 获取need_confirmation设置，老数据默认为True（需要确认）
                need_confirmation = task.get("need_confirmation", True)
                task["is_overdue"] = is_overdue(task["triggered_at"], need_confirmation=need_confirmation)
            else:
                task["is_overdue"] = False

        # 重新排序：逾期状态 > 任务状态 > 优先级 > 触发时间
        def get_sort_key(task):
            # 1. 逾期状态（0=逾期，1=不逾期）- 逾期的排最前面
            overdue_order = 0 if task.get('is_overdue') else 1

            # 2. 任务状态（triggered=0, pending=1, confirmed=2）
            status_order = {
                'triggered': 0,  # 已触发最紧急
                'pending': 1,    # 待触发次之
                'confirmed': 2,  # 已确认最后
                'cancelled': 3   # 已取消
            }.get(task.get('status'), 99)

            # 3. 优先级（urgent=0, high=1, normal=2, low=3）
            priority_order = {
                'urgent': 0,
                'high': 1,
                'normal': 2,
                'low': 3
            }.get(task.get('priority'), 99)

            # 4. 触发时间（越早越紧急）
            trigger_time = task.get('trigger_time')

            # 创建带上海时区的最大datetime（用于排序时将空值排到最后）
            # 注意：不使用datetime.max以避免时区转换时的溢出问题
            SHANGHAI_TZ = pytz.timezone('Asia/Shanghai')
            max_time_aware = SHANGHAI_TZ.localize(datetime(9998, 12, 31, 23, 59, 59))

            # 确保trigger_time是datetime类型，且统一为带时区的datetime
            if trigger_time is None or trigger_time == '':
                trigger_time = max_time_aware
            elif isinstance(trigger_time, str):
                try:
                    # 从ISO字符串解析
                    trigger_time = datetime.fromisoformat(trigger_time.replace('Z', '+00:00'))
                    # 如果解析后没有时区，添加上海时区
                    if trigger_time.tzinfo is None:
                        trigger_time = SHANGHAI_TZ.localize(trigger_time)
                    else:
                        # 转换到上海时区
                        trigger_time = trigger_time.astimezone(SHANGHAI_TZ)
                except Exception:
                    trigger_time = max_time_aware
            elif isinstance(trigger_time, datetime):
                # 如果是datetime对象但没有时区，添加上海时区
                if trigger_time.tzinfo is None:
                    trigger_time = SHANGHAI_TZ.localize(trigger_time)
                else:
                    # 转换到上海时区
                    trigger_time = trigger_time.astimezone(SHANGHAI_TZ)
            else:
                # 其他类型设为最大值
                trigger_time = max_time_aware

            return (overdue_order, status_order, priority_order, trigger_time)

        tasks.sort(key=get_sort_key)

        has_more = (query.page * query.limit) < total

        return tasks, total, has_more

    def update_task(self, task_id: str, update_data: TaskUpdate) -> dict:
        """更新任务"""
        task = self.task_repo.find_by_id(task_id)
        if not task:
            raise ValueError("任务不存在")

        # 只允许更新 pending 状态的任务
        if task["status"] != TaskStatus.PENDING:
            raise ValueError("只能修改待触发的任务")

        update_dict = update_data.model_dump(exclude_unset=True)

        # 验证用户
        if "assigned_users" in update_dict:
            user_ids = [user.user_id for user in update_data.assigned_users]
            existing_users = self.user_repo.find_by_ids(user_ids)
            if len(existing_users) != len(user_ids):
                raise ValueError("部分用户不存在")
            update_dict["assigned_users"] = [user.model_dump() for user in update_data.assigned_users]

        try:
            from utils.time_utils import parse_datetime_with_tz, get_shanghai_now
            if update_dict.get("trigger_time"):
                aware = parse_datetime_with_tz(update_dict["trigger_time"])
                update_dict["trigger_time"] = aware.replace(tzinfo=None)
            if (update_dict.get("task_type") == TaskType.WORKFLOW or task.get("task_type") == TaskType.WORKFLOW):
                wf = update_dict.get("workflow_config")
                if wf and wf.get("result_notify_time"):
                    from datetime import datetime, timedelta
                    tzinfo = get_shanghai_now().tzinfo
                    trig_val = update_dict.get("trigger_time") or task.get("trigger_time")
                    trig_dt = trig_val if isinstance(trig_val, datetime) else datetime.fromisoformat(str(trig_val).replace('Z', '+00:00'))
                    if trig_dt.tzinfo is None:
                        trig_dt = trig_dt.replace(tzinfo=tzinfo)
                    notify_val = wf.get("result_notify_time")
                    if isinstance(notify_val, str):
                        notify_dt = datetime.fromisoformat(notify_val.replace('Z', '+00:00'))
                    else:
                        notify_dt = notify_val
                    if notify_dt.tzinfo is None:
                        notify_dt = notify_dt.replace(tzinfo=tzinfo)
                    delta = notify_dt - trig_dt
                    if delta.total_seconds() <= 0:
                        delta = timedelta(minutes=1)
                    new_notify = trig_dt + delta
                    wf["result_notify_time"] = new_notify.replace(tzinfo=None)
                    wf["notify_offset_minutes"] = max(1, int(delta.total_seconds() // 60))
                    update_dict["workflow_config"] = wf
        except Exception:
            pass

        repeat_related = any([
            bool(update_dict.get("repeat_pattern")),
            bool(update_dict.get("cron_expression")),
            bool(update_dict.get("weekdays")),
            bool(update_dict.get("end_date"))
        ])
        if repeat_related:
            update_dict["is_one_time"] = False
        success = self.task_repo.update(task_id, update_dict)
        try:
            if success:
                repo = self.task_repo
                task_fresh = repo.find_by_id(task_id)
                if task_fresh and task_fresh.get("status") == TaskStatus.PENDING:
                    from services.scheduler_service import schedule_task_exact
                    schedule_task_exact(task_fresh)
        except Exception:
            pass

        return {
            "status": "success" if success else "error",
            "message": "任务更新成功" if success else "任务更新失败"
        }

    def update_priority(self, task_id: str, priority: TaskPriority) -> dict:
        """更新任务优先级"""
        task = self.task_repo.find_by_id(task_id)
        if not task:
            raise ValueError("任务不存在")

        success = self.task_repo.update(task_id, {"priority": priority})

        return {
            "status": "success" if success else "error",
            "message": "优先级更新成功" if success else "优先级更新失败"
        }

    def confirm_task(self, task_id: str, confirmed_by: str) -> dict:
        """确认任务完成（支持提前确认pending状态的任务）"""
        task = self.task_repo.find_by_id(task_id)
        if not task:
            raise ValueError("任务不存在")

        # 只允许确认pending和triggered状态的任务
        if task["status"] not in [TaskStatus.PENDING, TaskStatus.TRIGGERED]:
            raise ValueError("只能确认待触发或已触发的任务")

        # 移除用户验证 - 任何人都可以确认任务
        # 用户分配只用于通知，不限制确认权限

        now = get_shanghai_now()

        next_trigger = None

        # 处理一次性任务（若存在重复配置则视为重复）
        repeat_related = bool(task.get("repeat_pattern")) or bool(task.get("cron_expression")) or bool(task.get("weekdays")) or bool(task.get("end_date"))
        is_one_time_effective = task.get("is_one_time", True) and not repeat_related
        if is_one_time_effective:
            update_data = {
                "status": TaskStatus.CONFIRMED,
                "confirmed_at": now.isoformat(),
                "confirmed_by": confirmed_by or "anonymous"
            }
        else:
            # 处理重复任务：计算下次触发时间
            try:
                task['repeat_interval'] = max(1, int(task.get('repeat_interval', 1) or 1))
            except Exception:
                task['repeat_interval'] = 1
            next_trigger = calculate_next_trigger_time(task)

            if next_trigger:
                next_trigger_naive = next_trigger.replace(tzinfo=None)
                update_data = {
                    "trigger_time": next_trigger_naive,
                    "status": TaskStatus.PENDING,
                    "last_triggered_at": task.get("triggered_at"),
                    "last_confirmed_at": now.isoformat(),
                    "last_confirmed_by": confirmed_by or "anonymous"
                }

                # 新增：若为执行流任务，自动顺延结果提醒时间到下一次触发日的相同时间
                if task.get("task_type") == TaskType.WORKFLOW:
                    wf_cfg = task.get("workflow_config") or {}
                    orig_notify = wf_cfg.get("result_notify_time")
                    if orig_notify:
                        if isinstance(orig_notify, str):
                            orig_dt = datetime.fromisoformat(orig_notify.replace("Z", "+00:00"))
                        else:
                            orig_dt = orig_notify
                        tzinfo = get_shanghai_now().tzinfo
                        if orig_dt.tzinfo is None:
                            orig_dt = orig_dt.replace(tzinfo=tzinfo)
                        trig_at = task.get("triggered_at")
                        if isinstance(trig_at, str):
                            trig_dt = datetime.fromisoformat(trig_at.replace("Z", "+00:00"))
                        else:
                            trig_dt = trig_at or get_shanghai_now()
                        if trig_dt.tzinfo is None:
                            trig_dt = trig_dt.replace(tzinfo=tzinfo)
                        plan_val = task.get("trigger_time")
                        if isinstance(plan_val, str):
                            plan_dt = datetime.fromisoformat(plan_val.replace("Z", "+00:00"))
                        else:
                            plan_dt = plan_val
                        if plan_dt and plan_dt.tzinfo is None:
                            plan_dt = plan_dt.replace(tzinfo=tzinfo)
                        base_dt = plan_dt if (plan_dt and abs((trig_dt - plan_dt).total_seconds()) <= 300) else trig_dt
                        next_trigger_aware = next_trigger if next_trigger.tzinfo else next_trigger.replace(tzinfo=tzinfo)
                        offset_min = wf_cfg.get("notify_offset_minutes")
                        if isinstance(offset_min, int) and offset_min > 0:
                            from datetime import timedelta as _td
                            next_notify_aware = next_trigger_aware + _td(minutes=offset_min)
                        else:
                            delta = orig_dt - base_dt
                            if delta.total_seconds() <= 0:
                                delta = timedelta(minutes=1)
                            next_notify_aware = next_trigger_aware + delta
                        update_data["workflow_config.result_notify_time"] = next_notify_aware.replace(tzinfo=None)
            else:
                # 重复结束，标记为已完成
                update_data = {
                    "status": TaskStatus.CONFIRMED,
                    "confirmed_at": now.isoformat(),
                    "confirmed_by": confirmed_by or "anonymous"
                }

        success = self.task_repo.update(task_id, update_data)

        result = {
            "status": "success" if success else "error",
            "message": "任务确认成功" if success else "任务确认失败",
            "next_trigger": next_trigger.isoformat() if next_trigger else None
        }

        # 精确定时注册下一次触发（仅当更新成功且为重复任务）
        try:
            if success and next_trigger:
                from services.scheduler_service import schedule_task_exact
                fresh = self.task_repo.find_by_id(task_id)
                if fresh and fresh.get("status") == TaskStatus.PENDING:
                    schedule_task_exact(fresh)
        except Exception:
            pass

        return result

    def delete_task(self, task_id: str) -> dict:
        """删除任务"""
        success = self.task_repo.delete(task_id)

        return {
            "status": "success" if success else "error",
            "message": "任务删除成功" if success else "任务删除失败"
        }

    def delete_completed_tasks(self, creator_id: str = None) -> dict:
        """批量删除已完成任务"""
        count = self.task_repo.delete_completed_tasks(creator_id)

        return {
            "status": "success",
            "message": f"成功删除 {count} 个已完成任务",
            "deleted_count": count
        }

    def get_statistics(self) -> dict:
        """获取统计数据"""
        stats = self.task_repo.get_statistics()

        # 计算逾期数量
        triggered_tasks = self.task_repo.find_many({"status": TaskStatus.TRIGGERED})
        overdue_count = sum(1 for task in triggered_tasks if is_overdue(task.get("triggered_at"), need_confirmation=task.get("need_confirmation", True)))

        stats["overdue_count"] = overdue_count

        return stats

    def update_workflow_result(
        self,
        task_id: str,
        workflow_status: WorkflowStatus,
        workflow_task_id: str = None,
        workflow_result: str = None,
        workflow_error: str = None
    ) -> dict:
        """更新工作流执行结果"""
        task = self.task_repo.find_by_id(task_id)
        if not task:
            raise ValueError("任务不存在")

        if task.get("task_type") != TaskType.WORKFLOW:
            raise ValueError("只能更新工作流类型任务")

        success = self.task_repo.update_workflow_status(
            task_id=task_id,
            workflow_status=workflow_status,
            workflow_task_id=workflow_task_id,
            workflow_result=workflow_result,
            workflow_error=workflow_error
        )

        return {
            "status": "success" if success else "error",
            "message": "工作流状态更新成功" if success else "工作流状态更新失败"
        }
