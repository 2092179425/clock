"""
Pydantic Schemas - ??????
"""
from pydantic import BaseModel, Field
from typing import Any, Optional
from datetime import datetime


class ResponseModel(BaseModel):
    """??????"""
    code: int = 200
    message: str = "success"
    data: Optional[Any] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    """????"""
    code: int
    message: str
    errors: Optional[list] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class StatisticsResponse(BaseModel):
    """??????"""
    pending_count: int = Field(0, description="?????")
    triggered_count: int = Field(0, description="???????")
    overdue_count: int = Field(0, description="??????")
    confirmed_today_count: int = Field(0, description="?????")
    total_count: int = Field(0, description="????")
