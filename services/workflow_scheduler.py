"""
工作流调度服务
负责调度和执行workflow类型任务
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from repositories.task_repository import TaskRepository
from services.workflow_executor import workflow_executor
from services.task_service import TaskService
from services.queue_service import QueueService
from models.models import TaskStatus, TaskType, WorkflowStatus
from schemas.task_schema import TaskCreate, AssignedUserSchema
from utils.time_utils import get_shanghai_now

logger = logging.getLogger(__name__)


class WorkflowScheduler:
    """工作流任务调度器"""

    def __init__(self):
        self.task_repo = TaskRepository()
        self.task_service = TaskService()
        self.queue_service = QueueService()

    async def execute_workflow_task(self, task: dict) -> bool:
        """
        执行工作流任务

        Args:
            task: 任务数据字典

        Returns:
            是否执行成功
        """
        try:
            task_id = str(task['_id'])
            task_name = task.get('name', 'Unnamed Task')
            workflow_config = task.get('workflow_config', {})

            if not workflow_config:
                logger.error(f"Task {task_id} missing workflow_config")
                return False

            target_queue = workflow_config.get('target_queue')
            result_notify_time = workflow_config.get('result_notify_time')

            if not target_queue or not result_notify_time:
                logger.error(f"Task {task_id} missing required workflow config")
                return False

            queue_meta = self.queue_service.get_queue_by_name(target_queue)
            if not queue_meta and len(target_queue) == 24:
                queue_meta = self.queue_service.get_queue_by_id(target_queue)

            if not queue_meta:
                logger.error(f"Queue metadata missing for target_queue={target_queue}")
                return False

            celery_app = queue_meta.get('celery_app', 'celery_app_linux')
            celery_task = queue_meta.get('celery_task', 'claude_code_agent_1')
            broker_queue = queue_meta.get('name', target_queue)
            celery_queue = queue_meta.get('name', target_queue)

            logger.info(f"开始执行工作流任务: {task_name} (ID: {task_id})")

            # 1. 更新状态为 RUNNING
            self.task_service.update_workflow_result(
                task_id=task_id,
                workflow_status=WorkflowStatus.RUNNING
            )

            # 2. 执行工作流任务
            assigned_users = task.get('assigned_users') or []
            primary_user_id = None
            for user in assigned_users:
                if isinstance(user, dict) and user.get('user_id'):
                    primary_user_id = user['user_id']
                    break
            if not primary_user_id:
                primary_user_id = task.get('creator_id')

            execution_result = await workflow_executor.execute_workflow_task(
                task_id=task_id,
                task_data={
                    'message': task.get('message'),
                    'target_queue': target_queue,
                    'broker_queue': broker_queue,
                    'celery_queue': celery_queue,
                    'celery_app': celery_app,
                    'celery_task': celery_task,
                    'user_id': primary_user_id
                }
            )

            if not execution_result['success']:
                logger.error(f"工作流任务执行失败: {task_name}, 错误: {execution_result.get('error')}")
                self.task_service.update_workflow_result(
                    task_id=task_id,
                    workflow_status=WorkflowStatus.FAILED,
                    workflow_error=execution_result.get('error')
                )
                try:
                    await self._create_result_notification_task(
                        original_task=task,
                        result_content=execution_result.get('result'),
                        notify_time=result_notify_time,
                        is_success=False
                    )
                except Exception:
                    pass
                return False

            # 3. 执行成功，保存结果
            celery_task_id = execution_result.get('celery_task_id')
            formatted_result = execution_result.get('result')

            logger.info(f"工作流任务执行成功: {task_name}, Celery任务ID: {celery_task_id}")

            self.task_service.update_workflow_result(
                task_id=task_id,
                workflow_status=WorkflowStatus.COMPLETED,
                workflow_task_id=celery_task_id,
                workflow_result=formatted_result
            )

            # 4. 自动确认任务完成（执行流任务触发即完成）
            try:
                current_task = self.task_repo.find_by_id(task_id)
                if current_task and current_task.get('status') == TaskStatus.TRIGGERED:
                    confirm_result = self.task_service.confirm_task(task_id, confirmed_by='system_workflow')
                else:
                    confirm_result = {"status": "success", "next_trigger": None}
                if confirm_result.get('status') == 'success':
                    logger.info(f"[WORKFLOW-CONFIRM] 执行流任务 '{task_name}' 已自动确认完成")
                    if confirm_result.get('next_trigger'):
                        logger.info(f"[WORKFLOW-REPEAT] 任务 '{task_name}' 下次触发时间: {confirm_result.get('next_trigger')}")
                        try:
                            next_trigger_str = confirm_result.get('next_trigger')
                            if next_trigger_str:
                                tzinfo = get_shanghai_now().tzinfo
                                next_trigger_dt = datetime.fromisoformat(next_trigger_str.replace('Z', '+00:00'))
                                if next_trigger_dt.tzinfo is None:
                                    next_trigger_dt = next_trigger_dt.replace(tzinfo=tzinfo)
                                orig_notify = workflow_config.get('result_notify_time')
                                if isinstance(orig_notify, str):
                                    orig_dt = datetime.fromisoformat(orig_notify.replace('Z', '+00:00'))
                                else:
                                    orig_dt = orig_notify
                                if orig_dt and orig_dt.tzinfo is None:
                                    orig_dt = orig_dt.replace(tzinfo=tzinfo)
                                trig_val = task.get('triggered_at')
                                if isinstance(trig_val, str):
                                    trig_dt = datetime.fromisoformat(trig_val.replace('Z', '+00:00'))
                                else:
                                    trig_dt = trig_val
                                if trig_dt and trig_dt.tzinfo is None:
                                    trig_dt = trig_dt.replace(tzinfo=tzinfo)
                                plan_val = task.get('trigger_time')
                                if isinstance(plan_val, str):
                                    plan_dt = datetime.fromisoformat(plan_val.replace('Z', '+00:00'))
                                else:
                                    plan_dt = plan_val
                                if plan_dt and plan_dt.tzinfo is None:
                                    plan_dt = plan_dt.replace(tzinfo=tzinfo)
                                base_dt = plan_dt if (plan_dt and trig_dt and abs((trig_dt - plan_dt).total_seconds()) <= 300) else (trig_dt or plan_dt)
                                offset_min = (workflow_config.get('notify_offset_minutes')
                                              if isinstance(workflow_config, dict) else None)
                                if isinstance(offset_min, int) and offset_min > 0:
                                    next_notify = next_trigger_dt + timedelta(minutes=offset_min)
                                else:
                                    delta = (orig_dt - base_dt) if (orig_dt and base_dt) else timedelta(minutes=1)
                                    if delta.total_seconds() <= 0:
                                        delta = timedelta(minutes=1)
                                    next_notify = next_trigger_dt + delta
                                self.task_repo.update(task_id, {"workflow_config.result_notify_time": next_notify.replace(tzinfo=None)})
                                try:
                                    from services.scheduler_service import schedule_task_exact
                                    fresh_task = self.task_repo.find_by_id(task_id)
                                    if fresh_task and fresh_task.get('status') == TaskStatus.PENDING:
                                        schedule_task_exact(fresh_task)
                                        logger.info(f"[WORKFLOW-SCHEDULE] 已注册下一次精确触发: {task_name}")
                                except Exception as _se:
                                    logger.warning(f"[WORKFLOW-SCHEDULE] 注册下一次精确触发失败: {_se}")
                        except Exception:
                            pass
                else:
                    logger.warning(f"[WORKFLOW-CONFIRM] 执行流任务 '{task_name}' 自动确认失败")
            except Exception as e:
                logger.error(f"[WORKFLOW-CONFIRM] 执行流任务自动确认异常 - Task: {task_name}, Error: {str(e)}")

            # 5. 创建延迟推送任务
            await self._create_result_notification_task(
                original_task=task,
                result_content=formatted_result,
                notify_time=result_notify_time,
                is_success=execution_result.get('success', False)
            )

            logger.info(f"已创建结果推送任务，将在 {result_notify_time} 推送")

            return True

        except Exception as e:
            logger.error(f"执行工作流任务时发生错误: {str(e)}")
            try:
                self.task_service.update_workflow_result(
                    task_id=str(task['_id']),
                    workflow_status=WorkflowStatus.FAILED,
                    workflow_error=str(e)
                )
            except:
                pass
            return False

    async def _create_result_notification_task(
        self,
        original_task: dict,
        result_content: str,
        notify_time: datetime,
        is_success: bool
    ):
        """
        创建结果通知任务（普通闹钟任务）

        Args:
            original_task: 原始工作流任务
            result_content: 执行结果内容
            notify_time: 通知时间
        """
        try:
            # 构建结果通知任务
            task_name = f"[执行结果] {original_task.get('name')}"
            task_message = ("工作流任务执行完成\n\n" if is_success else "工作流任务执行失败\n\n") + result_content

            # 转换 assigned_users 为 schema 格式
            assigned_users = []
            for user in original_task.get('assigned_users', []):
                assigned_users.append(AssignedUserSchema(
                    user_id=user['user_id'],
                    name=user['name'],
                    ding_id=user['ding_id']
                ))

            # 解析 notify_time
            if isinstance(notify_time, str):
                notify_time = datetime.fromisoformat(notify_time.replace('Z', '+00:00'))

            # 创建任务
            notification_task = TaskCreate(
                name=task_name,
                message=task_message,
                trigger_time=notify_time,
                assigned_users=assigned_users,
                priority=original_task.get('priority', 'normal'),
                creator_id=original_task.get('creator_id'),
                task_type=TaskType.NORMAL,  # 结果通知是普通任务
                is_one_time=True,
                repeat_pattern=None,
                repeat_interval=1,
                cron_expression=None,
                weekdays=None,
                end_date=None,
                need_confirmation=False
            )

            result = self.task_service.create_task(notification_task)
            logger.info(f"结果通知任务创建成功: {result.get('task_id')}")

        except Exception as e:
            logger.error(f"创建结果通知任务失败: {str(e)}")


# 创建全局实例
workflow_scheduler = WorkflowScheduler()


async def trigger_workflow_task(task: dict) -> bool:
    """
    触发工作流任务（供调度器调用）

    Args:
        task: 任务数据

    Returns:
        是否触发成功
    """
    return await workflow_scheduler.execute_workflow_task(task)
