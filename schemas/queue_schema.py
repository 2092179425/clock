"""
队列相关的Pydantic模型
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, validator


class QueueBase(BaseModel):
    """队列基础模型"""
    name: str = Field(..., min_length=2, max_length=100, description="队列名称")
    label: str = Field(..., min_length=1, max_length=50, description="队列显示标签")
    description: str = Field(..., min_length=1, max_length=200, description="队列描述")
    celery_app: str = Field(..., min_length=1, max_length=100, description="Celery应用名称")
    celery_task: str = Field(..., min_length=1, max_length=150, description="Celery任务名称")
    priority: int = Field(default=0, ge=0, le=10, description="队列优先级")

    @validator('name')
    def validate_name(cls, v):
        """验证队列名称格式"""
        import re
        pattern = r'^[a-zA-Z0-9_:-]+$'
        if not re.match(pattern, v):
            raise ValueError('队列名称只能包含字母、数字、下划线、冒号和连字符')
        return v

    @validator('celery_app', 'celery_task')
    def validate_celery_identifiers(cls, v):
        """验证Celery相关标识格式"""
        import re
        pattern = r'^[a-zA-Z0-9_.:-]+$'
        if not re.match(pattern, v):
            raise ValueError('只允许字母、数字、下划线、点、冒号和连字符')
        return v


class QueueCreate(QueueBase):
    """创建队列模型"""
    pass


class QueueUpdate(BaseModel):
    """更新队列模型"""
    name: Optional[str] = Field(None, min_length=2, max_length=100, description="队列名称")
    label: Optional[str] = Field(None, min_length=1, max_length=50, description="队列显示标签")
    description: Optional[str] = Field(None, min_length=1, max_length=200, description="队列描述")
    status: Optional[str] = Field(None, pattern=r'^(active|inactive)$', description="队列状态")
    celery_app: Optional[str] = Field(None, min_length=1, max_length=100, description="Celery应用名称")
    celery_task: Optional[str] = Field(None, min_length=1, max_length=150, description="Celery任务名称")
    priority: Optional[int] = Field(None, ge=0, le=10, description="队列优先级")


class QueueResponse(QueueBase):
    """队列响应模型"""
    id: str = Field(..., alias="_id", description="队列ID")
    status: str = Field(..., description="队列状态")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class QueueStatusUpdate(BaseModel):
    """队列状态更新模型"""
    status: str = Field(..., pattern=r'^(active|inactive)$', description="队列状态")


class QueueListResponse(BaseModel):
    """队列列表响应模型"""
    queues: list[QueueResponse] = Field(..., description="队列列表")
    total: int = Field(..., description="总数")
    page: int = Field(..., description="当前页码")
    per_page: int = Field(..., description="每页数量")
