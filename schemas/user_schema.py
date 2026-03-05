"""
Pydantic Schemas - 用户相关
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """用户基础模型"""
    name: str = Field(..., description="用户姓名")
    ding_id: str = Field(..., description="钉钉ID")
    telephone: str = Field(..., description="电话号码")
    email: Optional[str] = Field(None, description="邮箱")
    department: Optional[str] = Field(None, description="部门")
    avatar_url: Optional[str] = Field(None, description="头像URL")


class UserCreate(UserBase):
    """创建用户请求"""
    pass


class UserUpdate(BaseModel):
    """更新用户请求"""
    name: Optional[str] = None
    telephone: Optional[str] = None
    email: Optional[str] = None
    department: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """用户响应"""
    id: str = Field(..., alias="_id", description="用户ID")
    is_active: bool = Field(..., description="是否激活")
    created_at: datetime
    updated_at: datetime

    class Config:
        populate_by_name = True
        from_attributes = True


class UserSimple(BaseModel):
    """简化用户信息（用于任务分配）"""
    user_id: str
    name: str
    ding_id: str
