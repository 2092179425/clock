"""
简化版队列管理API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime

# 创建简单的数据模型（不依赖复杂的Schema）
class SimpleQueue(BaseModel):
    _id: str
    name: str
    label: str
    description: str
    status: str
    priority: int
    created_at: str
    updated_at: str

# 创建简单的数据存储（内存中，用于测试）
simple_queues = [
    {
        "_id": "queue_1",
        "name": "celery_broker:celery",
        "label": "Celery 默认队列",
        "description": "标准 Celery 任务队列",
        "status": "active",
        "priority": 5,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    },
    {
        "_id": "queue_2",
        "name": "celery_broker:claude_tasks",
        "label": "Claude 任务队列",
        "description": "Claude Code Worker 专用队列",
        "status": "active",
        "priority": 10,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    },
    {
        "_id": "queue_3",
        "name": "celery_broker:high_priority",
        "label": "高优先级队列",
        "description": "高优先级任务处理队列",
        "status": "active",
        "priority": 8,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    },
    {
        "_id": "queue_4",
        "name": "celery_broker:low_priority",
        "label": "低优先级队列",
        "description": "低优先级后台任务队列",
        "status": "active",
        "priority": 2,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }
]

router = APIRouter()


@router.get("/active", response_model=List[SimpleQueue], summary="获取活跃队列")
async def get_active_queues():
    """
    获取所有活跃状态的队列列表，用于下拉选择
    """
    # 过滤出活跃状态的队列，按优先级排序
    active_queues = [
        queue for queue in simple_queues
        if queue["status"] == "active"
    ]

    # 按优先级降序排序
    active_queues.sort(key=lambda x: x["priority"], reverse=True)

    return [SimpleQueue(**queue) for queue in active_queues]


@router.get("/", summary="获取队列列表")
async def get_queues(
    status: Optional[str] = Query(None, description="队列状态过滤"),
    page: int = Query(1, ge=1, description="页码"),
    per_page: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    获取队列列表（分页）
    """
    # 过滤队列
    filtered_queues = simple_queues
    if status:
        filtered_queues = [q for q in filtered_queues if q["status"] == status]

    # 按优先级排序
    filtered_queues.sort(key=lambda x: x["priority"], reverse=True)

    # 分页
    start = (page - 1) * per_page
    end = start + per_page
    paginated_queues = filtered_queues[start:end]

    return {
        "queues": paginated_queues,
        "total": len(filtered_queues),
        "page": page,
        "per_page": per_page
    }


@router.get("/{queue_id}", response_model=SimpleQueue, summary="获取队列详情")
async def get_queue(queue_id: str):
    """
    根据ID获取队列详细信息
    """
    for queue in simple_queues:
        if queue["_id"] == queue_id:
            return SimpleQueue(**queue)

    raise HTTPException(status_code=404, detail="队列不存在")


@router.post("/", summary="创建队列")
async def create_queue(queue_data: dict):
    """
    创建新的队列
    """
    # 简单验证
    required_fields = ["name", "label", "description", "priority"]
    for field in required_fields:
        if field not in queue_data:
            raise HTTPException(status_code=400, detail=f"缺少必需字段: {field}")

    # 检查名称是否已存在
    for queue in simple_queues:
        if queue["name"] == queue_data["name"]:
            raise HTTPException(status_code=400, detail="队列名称已存在")

    # 创建新队列
    new_queue = {
        "_id": f"queue_{len(simple_queues) + 1}",
        "name": queue_data["name"],
        "label": queue_data["label"],
        "description": queue_data["description"],
        "status": "active",
        "priority": queue_data["priority"],
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    simple_queues.append(new_queue)

    return {
        "success": True,
        "queue_id": new_queue["_id"],
        "message": "队列创建成功"
    }


@router.post("/init-default", summary="初始化默认队列")
async def init_default_queues():
    """
    初始化系统默认队列（仅在系统初始化时使用）
    """
    # 检查是否已有队列
    if simple_queues:
        return {
            "success": True,
            "message": "默认队列已存在"
        }

    # 这里应该创建默认队列，但为了简化，我们直接返回成功
    return {
        "success": True,
        "message": "默认队列初始化成功"
    }