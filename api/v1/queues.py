"""
队列管理API路由
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Optional
from schemas.queue_schema import (
    QueueCreate,
    QueueUpdate,
    QueueResponse,
    QueueStatusUpdate,
    QueueListResponse
)
from services.queue_service import queue_service

router = APIRouter()


@router.post("/", response_model=dict, summary="创建队列")
async def create_queue(queue_data: QueueCreate):
    """
    创建新的队列

    - **name**: 队列名称，格式如 celery_broker:queue_name
    - **label**: 队列显示标签
    - **description**: 队列描述信息
    - **celery_app**: Celery 应用名称
    - **celery_task**: Celery 任务名称
    - **priority**: 队列优先级（0-10，数字越大优先级越高）
    """
    result = queue_service.create_queue(queue_data)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])

    return result


@router.get("/", response_model=QueueListResponse, summary="获取队列列表")
async def get_queues(
    status: Optional[str] = Query(None, description="队列状态过滤 (active/inactive)"),
    page: int = Query(1, ge=1, description="页码"),
    per_page: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    获取队列列表（分页）

    - **status**: 可选的状态过滤器
    - **page**: 页码，从1开始
    - **per_page**: 每页数量，最大100
    """
    result = queue_service.get_queues(status, page, per_page)

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])

    return QueueListResponse(**result)


@router.get("/active", response_model=list[QueueResponse], summary="获取活跃队列")
async def get_active_queues():
    """
    获取所有活跃状态的队列列表，用于下拉选择
    """
    try:
        queues = queue_service.get_active_queues()
        return [QueueResponse(**queue) for queue in queues]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取活跃队列失败: {str(e)}")


@router.get("/{queue_id}", response_model=QueueResponse, summary="获取队列详情")
async def get_queue(queue_id: str):
    """
    根据ID获取队列详细信息
    """
    queue = queue_service.get_queue_by_id(queue_id)

    if not queue:
        raise HTTPException(status_code=404, detail="队列不存在")

    return QueueResponse(**queue)


@router.put("/{queue_id}", response_model=dict, summary="更新队列")
async def update_queue(queue_id: str, update_data: QueueUpdate):
    """
    更新队列信息

    - **label**: 新的队列标签
    - **description**: 新的队列描述
    - **celery_app**: Celery 应用名称
    - **celery_task**: Celery 任务名称
    - **status**: 队列状态 (active/inactive)
    - **priority**: 队列优先级
    """
    result = queue_service.update_queue(queue_id, update_data)

    if not result["success"]:
        if "不存在" in result["error"]:
            raise HTTPException(status_code=404, detail=result["error"])
        else:
            raise HTTPException(status_code=400, detail=result["error"])

    return result


@router.patch("/{queue_id}/status", response_model=dict, summary="更新队列状态")
async def update_queue_status(queue_id: str, status_update: QueueStatusUpdate):
    """
    更新队列状态（启用/禁用）

    - **status**: 新的队列状态 (active/inactive)
    """
    result = queue_service.update_queue_status(queue_id, status_update)

    if not result["success"]:
        if "不存在" in result["error"]:
            raise HTTPException(status_code=404, detail=result["error"])
        else:
            raise HTTPException(status_code=400, detail=result["error"])

    return result


@router.delete("/{queue_id}", response_model=dict, summary="删除队列")
async def delete_queue(queue_id: str):
    """
    删除队列（注意：删除后不可恢复）
    """
    result = queue_service.delete_queue(queue_id)

    if not result["success"]:
        if "不存在" in result["error"]:
            raise HTTPException(status_code=404, detail=result["error"])
        else:
            raise HTTPException(status_code=400, detail=result["error"])

    return result


@router.post("/init-default", response_model=dict, summary="初始化默认队列")
async def init_default_queues():
    """
    初始化系统默认队列（仅在系统初始化时使用）
    """
    try:
        queue_service.init_default_queues()
        return {
            "success": True,
            "message": "默认队列初始化成功"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"初始化默认队列失败: {str(e)}")
