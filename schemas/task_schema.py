"""
Pydantic Schemas - 任务相关
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from models.models import TaskStatus, TaskPriority, RepeatPattern, TaskType, WorkflowStatus


class AssignedUserSchema(BaseModel):
    """分配用户Schema"""
    user_id: str
    name: str
    ding_id: str


class WorkflowConfigSchema(BaseModel):
    """工作流配置Schema"""
    target_queue: str = Field(..., description="目标Redis队列名")
    result_notify_time: datetime = Field(..., description="结果提醒时间")
    notify_offset_minutes: Optional[int] = Field(None, description="提醒相对于执行的偏移分钟数")
    workflow_status: Optional[WorkflowStatus] = Field(WorkflowStatus.PENDING, description="工作流状态")
    workflow_task_id: Optional[str] = Field(None, description="Celery任务ID")
    workflow_result: Optional[str] = Field(None, description="执行结果")
    workflow_error: Optional[str] = Field(None, description="错误信息")
    executed_at: Optional[datetime] = Field(None, description="执行时间")


class TaskBase(BaseModel):
    """任务基础模型"""
    name: str = Field(..., description="任务名称")
    message: str = Field(..., description="提醒消息/执行指令")
    trigger_time: datetime = Field(..., description="触发时间/执行时间")
    assigned_users: List[AssignedUserSchema] = Field(..., description="分配的用户列表")
    priority: TaskPriority = Field(TaskPriority.NORMAL, description="优先级")
    task_type: TaskType = Field(TaskType.NORMAL, description="任务类型")
    workflow_config: Optional[WorkflowConfigSchema] = Field(None, description="工作流配置（仅workflow类型）")
    is_one_time: bool = Field(True, description="是否一次性任务")
    repeat_pattern: Optional[RepeatPattern] = Field(None, description="重复模式")
    repeat_interval: int = Field(1, ge=1, description="重复间隔")
    cron_expression: Optional[str] = Field(None, description="Cron表达式（自定义模式）")
    weekdays: Optional[List[int]] = Field(None, description="星期几重复（周重复模式）")
    end_date: Optional[datetime] = Field(None, description="重复结束日期")
    need_confirmation: bool = Field(True, description="是否需要手动确认")


class TaskCreate(TaskBase):
    """创建任务请求"""
    creator_id: str = Field(..., description="创建者ID")


class TaskUpdate(BaseModel):
    """更新任务请求"""
    name: Optional[str] = None
    message: Optional[str] = None
    trigger_time: Optional[datetime] = None
    assigned_users: Optional[List[AssignedUserSchema]] = None
    priority: Optional[TaskPriority] = None
    task_type: Optional[TaskType] = None
    workflow_config: Optional[WorkflowConfigSchema] = None
    is_one_time: Optional[bool] = None
    repeat_pattern: Optional[RepeatPattern] = None
    repeat_interval: Optional[int] = Field(None, ge=1, description="重复间隔")
    cron_expression: Optional[str] = None
    weekdays: Optional[List[int]] = None
    end_date: Optional[datetime] = None
    need_confirmation: Optional[bool] = None


class TaskPriorityUpdate(BaseModel):
    """更新优先级请求"""
    priority: TaskPriority = Field(..., description="新的优先级")


class TaskConfirm(BaseModel):
    """确认任务请求"""
    confirmed_by: str = Field(..., description="确认人ID")


class TaskResponse(TaskBase):
    """任务响应"""
    id: str = Field(..., alias="_id", description="任务ID")
    creator_id: str
    status: TaskStatus
    task_type: TaskType
    workflow_config: Optional[WorkflowConfigSchema] = None
    triggered_at: Optional[datetime] = None
    confirmed_at: Optional[datetime] = None
    confirmed_by: Optional[str] = None
    last_triggered_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    is_overdue: bool = Field(False, description="是否逾期（前端计算字段）")

    class Config:
        populate_by_name = True
        from_attributes = True


class TaskListQuery(BaseModel):
    """任务列表查询参数"""
    days: Optional[int] = Field(None, description="显示几天内的任务")
    priority: Optional[TaskPriority] = Field(None, description="优先级筛选")
    status: Optional[TaskStatus] = Field(None, description="状态筛选")
    task_type: Optional[TaskType] = Field(None, description="任务类型筛选")
    assigned_user: Optional[str] = Field(None, description="按人员筛选")
    creator_id: Optional[str] = Field(None, description="创建者筛选")
    search: Optional[str] = Field(None, description="搜索关键词")
    page: int = Field(1, ge=1, description="页码")
    limit: int = Field(20, ge=1, le=100, description="每页数量")


class TaskListResponse(BaseModel):
    """任务列表响应"""
    tasks: List[TaskResponse]
    total: int
    page: int
    limit: int
    has_more: bool
