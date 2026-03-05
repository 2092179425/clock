"""
测试队列API
"""
from fastapi import APIRouter

router = APIRouter()

@router.get("/active")
async def get_active_queues():
    """获取活跃队列"""
    return [
        {
            "_id": "queue_1",
            "name": "celery_broker:celery",
            "label": "Celery 默认队列",
            "description": "标准 Celery 任务队列",
            "status": "active",
            "priority": 5
        },
        {
            "_id": "queue_2",
            "name": "celery_broker:claude_tasks",
            "label": "Claude 任务队列",
            "description": "Claude Code Worker 专用队列",
            "status": "active",
            "priority": 10
        },
        {
            "_id": "queue_3",
            "name": "celery_broker:high_priority",
            "label": "高优先级队列",
            "description": "高优先级任务处理队列",
            "status": "active",
            "priority": 8
        },
        {
            "_id": "queue_4",
            "name": "celery_broker:low_priority",
            "label": "低优先级队列",
            "description": "低优先级后台任务队列",
            "status": "active",
            "priority": 2
        }
    ]