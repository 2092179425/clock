"""
任务 API 路由 - Mock 版本（不依赖 MongoDB）
"""
from fastapi import APIRouter, HTTPException, Query
from schemas.common_schema import ResponseModel
from mock_data import mock_task_repo
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime

router = APIRouter(prefix="/tasks")


class AssignedUser(BaseModel):
    user_id: str
    name: str
    ding_id: str


class RepeatConfig(BaseModel):
    mode: str
    interval: int
    end_date: Optional[str] = None


class TaskCreate(BaseModel):
    name: str
    message: str
    trigger_time: str
    priority: str
    creator_id: str
    assigned_users: List[AssignedUser]
    repeat_enabled: bool = False
    repeat_config: Optional[RepeatConfig] = None


class TaskUpdate(BaseModel):
    name: Optional[str] = None
    message: Optional[str] = None
    trigger_time: Optional[str] = None
    priority: Optional[str] = None
    assigned_users: Optional[List[AssignedUser]] = None
    repeat_enabled: Optional[bool] = None
    repeat_config: Optional[RepeatConfig] = None


class TaskConfirm(BaseModel):
    confirmed_by: str


@router.post("", response_model=ResponseModel)
async def create_task(task_data: TaskCreate):
    """创建任务"""
    try:
        data = task_data.model_dump()
        # 转换 assigned_users
        data["assigned_users"] = [u.model_dump() if isinstance(u, AssignedUser) else u for u in task_data.assigned_users]
        if task_data.repeat_config:
            data["repeat_config"] = task_data.repeat_config.model_dump()

        result = mock_task_repo.create(data)
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


@router.get("", response_model=ResponseModel)
async def get_tasks(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=1000),
    days: Optional[int] = Query(None),
    priority: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None)
):
    """获取任务列表"""
    try:
        filters = {}
        if days is not None:
            filters["days"] = days
        if priority:
            filters["priority"] = priority
        if status:
            filters["status"] = status
        if search:
            filters["search"] = search

        skip = (page - 1) * limit
        tasks = mock_task_repo.find_with_filters(filters, skip, limit)
        total = mock_task_repo.count_with_filters(filters)

        return ResponseModel(data={"tasks": tasks, "total": total})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取任务列表失败: {str(e)}")


@router.get("/statistics", response_model=ResponseModel)
async def get_statistics():
    """获取统计数据"""
    try:
        stats = mock_task_repo.get_statistics()
        return ResponseModel(data=stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")


@router.get("/{task_id}", response_model=ResponseModel)
async def get_task(task_id: str):
    """获取任务详情"""
    try:
        task = mock_task_repo.find_by_id(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        return ResponseModel(data=task)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取任务详情失败: {str(e)}")


@router.put("/{task_id}", response_model=ResponseModel)
async def update_task(task_id: str, update_data: TaskUpdate):
    """更新任务"""
    try:
        data = update_data.model_dump(exclude_none=True)
        if "assigned_users" in data:
            data["assigned_users"] = [u.model_dump() if isinstance(u, AssignedUser) else u for u in update_data.assigned_users]
        if update_data.repeat_config:
            data["repeat_config"] = update_data.repeat_config.model_dump()

        result = mock_task_repo.update(task_id, data)
        if not result:
            raise HTTPException(status_code=404, detail="任务不存在")
        return ResponseModel(data=result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新任务失败: {str(e)}")


@router.delete("/{task_id}", response_model=ResponseModel)
async def delete_task(task_id: str):
    """删除任务"""
    try:
        success = mock_task_repo.delete(task_id)
        if not success:
            raise HTTPException(status_code=404, detail="任务不存在")
        return ResponseModel(data={"message": "任务已删除", "task_id": task_id})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除任务失败: {str(e)}")


@router.patch("/{task_id}/priority", response_model=ResponseModel)
async def update_priority(task_id: str, priority: str = Query(...)):
    """更新任务优先级"""
    try:
        result = mock_task_repo.update(task_id, {"priority": priority})
        if not result:
            raise HTTPException(status_code=404, detail="任务不存在")
        return ResponseModel(data=result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新优先级失败: {str(e)}")


@router.post("/{task_id}/confirm", response_model=ResponseModel)
async def confirm_task(task_id: str, confirm_data: TaskConfirm):
    """确认任务"""
    try:
        task = mock_task_repo.find_by_id(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")

        if task["status"] != "triggered":
            raise HTTPException(status_code=400, detail="只能确认已触发的任务")

        # 更新任务状态
        update_data = {
            "status": "confirmed",
            "confirmed_at": datetime.now().isoformat(),
            "confirmed_by": confirm_data.confirmed_by,
            "is_overdue": False
        }

        result = mock_task_repo.update(task_id, update_data)
        return ResponseModel(data=result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"确认任务失败: {str(e)}")


@router.delete("/completed/batch", response_model=ResponseModel)
async def delete_completed_tasks(creator_id: Optional[str] = Query(None)):
    """批量删除已完成任务"""
    try:
        deleted_count = mock_task_repo.delete_completed(creator_id)
        return ResponseModel(data={"deleted_count": deleted_count, "message": f"已删除 {deleted_count} 个任务"})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量删除失败: {str(e)}")
