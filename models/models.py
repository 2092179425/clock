"""
数据模型定义
"""
from datetime import datetime
from typing import Optional, List
from enum import Enum


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"          # 待触发
    TRIGGERED = "triggered"      # 已触发待确认
    CONFIRMED = "confirmed"      # 已确认
    CANCELLED = "cancelled"      # 已取消


class TaskPriority(str, Enum):
    """任务优先级枚举"""
    URGENT = "urgent"      # 紧急重要
    HIGH = "high"          # 重要不紧急
    NORMAL = "normal"      # 普通
    LOW = "low"            # 不重要


class RepeatPattern(str, Enum):
    """重复模式枚举"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"
    CUSTOM = "custom"


class TaskType(str, Enum):
    """任务类型枚举"""
    NORMAL = "normal"        # 普通闹钟任务
    WORKFLOW = "workflow"    # 执行流任务


class WorkflowStatus(str, Enum):
    """工作流状态枚举"""
    PENDING = "pending"      # 待执行
    RUNNING = "running"      # 执行中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"        # 执行失败
    TIMEOUT = "timeout"      # 执行超时


class UserModel:
    """用户数据模型"""

    def __init__(
        self,
        name: str,
        ding_id: str,
        telephone: str,
        email: Optional[str] = None,
        department: Optional[str] = None,
        avatar_url: Optional[str] = None,
        is_active: bool = True,
        _id: Optional[str] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self._id = _id
        self.name = name
        self.ding_id = ding_id
        self.telephone = telephone
        self.email = email
        self.department = department
        self.avatar_url = avatar_url
        self.is_active = is_active
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()

    def to_dict(self):
        """转换为字典"""
        return {
            "_id": self._id,
            "name": self.name,
            "ding_id": self.ding_id,
            "telephone": self.telephone,
            "email": self.email,
            "department": self.department,
            "avatar_url": self.avatar_url,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            "updated_at": self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at
        }


class AssignedUser:
    """分配的用户信息（嵌入式文档）"""

    def __init__(self, user_id: str, name: str, ding_id: str):
        self.user_id = user_id
        self.name = name
        self.ding_id = ding_id

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "name": self.name,
            "ding_id": self.ding_id
        }


class WorkflowConfig:
    """工作流配置（嵌入式文档）"""

    def __init__(
        self,
        target_queue: str,
        result_notify_time: datetime,
        workflow_status: WorkflowStatus = WorkflowStatus.PENDING,
        workflow_task_id: Optional[str] = None,
        workflow_result: Optional[str] = None,
        workflow_error: Optional[str] = None,
        executed_at: Optional[datetime] = None,
        notify_offset_minutes: Optional[int] = None
    ):
        self.target_queue = target_queue
        self.result_notify_time = result_notify_time
        self.workflow_status = workflow_status
        self.workflow_task_id = workflow_task_id
        self.workflow_result = workflow_result
        self.workflow_error = workflow_error
        self.executed_at = executed_at
        self.notify_offset_minutes = notify_offset_minutes

    def to_dict(self):
        return {
            "target_queue": self.target_queue,
            "result_notify_time": self.result_notify_time.isoformat() if isinstance(self.result_notify_time, datetime) else self.result_notify_time,
            "workflow_status": self.workflow_status,
            "workflow_task_id": self.workflow_task_id,
            "workflow_result": self.workflow_result,
            "workflow_error": self.workflow_error,
            "executed_at": self.executed_at.isoformat() if isinstance(self.executed_at, datetime) else self.executed_at,
            "notify_offset_minutes": self.notify_offset_minutes
        }


class TaskModel:
    """任务数据模型"""

    def __init__(
        self,
        name: str,
        message: str,
        trigger_time: datetime,
        creator_id: str,
        assigned_users: List[dict],
        priority: TaskPriority = TaskPriority.NORMAL,
        status: TaskStatus = TaskStatus.PENDING,
        task_type: TaskType = TaskType.NORMAL,
        workflow_config: Optional[dict] = None,
        is_one_time: bool = True,
        repeat_pattern: Optional[RepeatPattern] = None,
        repeat_interval: int = 1,
        cron_expression: Optional[str] = None,
        weekdays: Optional[List[int]] = None,
        end_date: Optional[datetime] = None,
        need_confirmation: bool = True,
        triggered_at: Optional[datetime] = None,
        confirmed_at: Optional[datetime] = None,
        confirmed_by: Optional[str] = None,
        last_triggered_at: Optional[datetime] = None,
        _id: Optional[str] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self._id = _id
        self.name = name
        self.message = message
        self.trigger_time = trigger_time
        self.creator_id = creator_id
        self.assigned_users = assigned_users
        self.priority = priority
        self.status = status
        self.task_type = task_type
        self.workflow_config = workflow_config
        self.is_one_time = is_one_time
        self.repeat_pattern = repeat_pattern
        self.repeat_interval = repeat_interval
        self.cron_expression = cron_expression
        self.weekdays = weekdays
        self.end_date = end_date
        self.need_confirmation = need_confirmation
        self.triggered_at = triggered_at
        self.confirmed_at = confirmed_at
        self.confirmed_by = confirmed_by
        self.last_triggered_at = last_triggered_at
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()

    def to_dict(self):
        """转换为字典"""
        return {
            "_id": self._id,
            "name": self.name,
            "message": self.message,
            "trigger_time": self.trigger_time.isoformat() if isinstance(self.trigger_time, datetime) else self.trigger_time,
            "creator_id": self.creator_id,
            "assigned_users": self.assigned_users,
            "priority": self.priority,
            "status": self.status,
            "task_type": self.task_type,
            "workflow_config": self.workflow_config,
            "is_one_time": self.is_one_time,
            "repeat_pattern": self.repeat_pattern,
            "repeat_interval": self.repeat_interval,
            "cron_expression": self.cron_expression,
            "weekdays": self.weekdays,
            "end_date": self.end_date.isoformat() if isinstance(self.end_date, datetime) else self.end_date,
            "need_confirmation": self.need_confirmation,
            "triggered_at": self.triggered_at.isoformat() if isinstance(self.triggered_at, datetime) else self.triggered_at,
            "confirmed_at": self.confirmed_at.isoformat() if isinstance(self.confirmed_at, datetime) else self.confirmed_at,
            "confirmed_by": self.confirmed_by,
            "last_triggered_at": self.last_triggered_at.isoformat() if isinstance(self.last_triggered_at, datetime) else self.last_triggered_at,
            "created_at": self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            "updated_at": self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at
        }


class NotificationRecipient:
    """通知接收人（嵌入式文档）"""

    def __init__(
        self,
        user_id: str,
        name: str,
        ding_id: str,
        send_status: str = "pending",
        send_time: Optional[datetime] = None
    ):
        self.user_id = user_id
        self.name = name
        self.ding_id = ding_id
        self.send_status = send_status
        self.send_time = send_time

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "name": self.name,
            "ding_id": self.ding_id,
            "send_status": self.send_status,
            "send_time": self.send_time.isoformat() if isinstance(self.send_time, datetime) else self.send_time
        }


class QueueStatus(str, Enum):
    """队列状态枚举"""
    ACTIVE = "active"      # 启用
    INACTIVE = "inactive"  # 禁用


class QueueModel:
    """队列数据模型"""

    def __init__(
        self,
        name: str,
        label: str,
        description: str,
        celery_app: str = "celery_app_linux",
        celery_task: str = "claude_code_agent_1",
        status: QueueStatus = QueueStatus.ACTIVE,
        priority: int = 0,
        _id: Optional[str] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self._id = _id
        self.name = name  # 队列名称，如: celery_broker:claude_tasks
        self.label = label  # 显示标签，如: Claude任务队列
        self.description = description  # 描述信息
        self.celery_app = celery_app  # Celery 应用名称
        self.celery_task = celery_task  # Celery 任务名称
        self.status = status  # 状态
        self.priority = priority  # 优先级，数字越大优先级越高
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()

    def to_dict(self):
        """转换为字典"""
        return {
            "_id": self._id,
            "name": self.name,
            "label": self.label,
            "description": self.description,
            "celery_app": self.celery_app,
            "celery_task": self.celery_task,
            "status": self.status,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            "updated_at": self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at
        }


class NotificationHistoryModel:
    """通知历史数据模型"""

    def __init__(
        self,
        task_id: str,
        task_name: str,
        trigger_time: datetime,
        actual_trigger_time: datetime,
        recipients: List[dict],
        notification_type: str = "ding",
        _id: Optional[str] = None,
        created_at: Optional[datetime] = None
    ):
        self._id = _id
        self.task_id = task_id
        self.task_name = task_name
        self.trigger_time = trigger_time
        self.actual_trigger_time = actual_trigger_time
        self.recipients = recipients
        self.notification_type = notification_type
        self.created_at = created_at or datetime.now()

    def to_dict(self):
        return {
            "_id": self._id,
            "task_id": self.task_id,
            "task_name": self.task_name,
            "trigger_time": self.trigger_time.isoformat() if isinstance(self.trigger_time, datetime) else self.trigger_time,
            "actual_trigger_time": self.actual_trigger_time.isoformat() if isinstance(self.actual_trigger_time, datetime) else self.actual_trigger_time,
            "recipients": self.recipients,
            "notification_type": self.notification_type,
            "created_at": self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at
        }
