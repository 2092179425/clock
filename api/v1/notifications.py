"""
通知 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from schemas.common_schema import ResponseModel
from repositories.notification_repository import NotificationRepository

router = APIRouter(prefix="/notifications")
notification_repo = NotificationRepository()


@router.get("", response_model=ResponseModel)
async def get_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500)
):
    """获取最近的通知历史"""
    try:
        notifications = notification_repo.find_recent(skip, limit)
        return ResponseModel(data={"notifications": notifications, "total": len(notifications)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取通知历史失败: {str(e)}")


@router.get("/{task_id}", response_model=ResponseModel)
async def get_task_notifications(
    task_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200)
):
    """获取某任务的通知历史"""
    try:
        notifications = notification_repo.find_by_task_id(task_id, skip, limit)
        count = notification_repo.count_by_task(task_id)
        return ResponseModel(data={
            "notifications": notifications,
            "total": count
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取任务通知历史失败: {str(e)}")
