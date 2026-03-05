"""
FastAPI 应用入口
"""
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient

from config import settings
from utils.scheduler import init_scheduler
from utils import app_state
from api.v1 import tasks, users, notifications, websocket
from services.queue_service import queue_service
from schemas.queue_schema import QueueCreate, QueueUpdate, QueueStatusUpdate


# 调度器与 Mongo 连接
scheduler = None
mongo_client: Optional[MongoClient] = None


def _ensure_queue_defaults(queue: dict) -> dict:
    """为返回的队列补全必要字段。"""
    queue.setdefault("celery_app", "celery_app_linux")
    queue.setdefault("celery_task", "claude_code_agent_1")
    queue.setdefault("priority", 0)
    return queue


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global scheduler, mongo_client

    print(f"[INFO] 启动 {settings.APP_NAME} v{settings.APP_VERSION}")

    # 初始化调度器
    scheduler = init_scheduler()
    scheduler.start()

    # 初始化 MongoDB
    try:
        mongo_client = MongoClient(
            host=settings.MONGODB_HOST,
            port=settings.MONGODB_PORT,
            username=settings.MONGODB_USER,
            password=settings.MONGODB_PASSWORD,
        )
        db = mongo_client[settings.MONGODB_DB]
        queues_col = db.get_collection("queues")
        print(f"[INFO] MongoDB 连接成功: {settings.MONGODB_HOST}:{settings.MONGODB_PORT}")

        # 创建索引
        queues_col.create_index("name", unique=True)
        queues_col.create_index("priority")
        queues_col.create_index("status")
        print("[INFO] 队列集合索引创建完成")

        # 初始化默认队列
        queue_service.init_default_queues()
        try:
            from services.scheduler_service import schedule_pending_tasks_on_start
            schedule_pending_tasks_on_start()
        except Exception:
            pass
    except Exception as exc:
        print(f"[ERROR] MongoDB 初始化失败: {exc}")
        queues_col = None

    # 记录事件循环
    app_state.event_loop = asyncio.get_running_loop()
    print("[INFO] 调度器已启动，事件循环已记录")

    yield

    if scheduler:
        scheduler.shutdown()
        print("[INFO] 调度器已关闭")

    if mongo_client:
        mongo_client.close()
        print("[INFO] MongoDB 连接已关闭")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="企业任务提醒系统 - 支持多人分配、优先级管理、手动确认",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册公共路由
app.include_router(users.router, prefix=settings.API_V1_PREFIX, tags=["用户管理"])
app.include_router(tasks.router, prefix=settings.API_V1_PREFIX, tags=["任务管理"])
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX, tags=["通知管理"])
app.include_router(websocket.router, prefix=settings.API_V1_PREFIX, tags=["WebSocket"])


# 队列 API（使用 QueueService）
@app.get("/api/v1/queues/active", tags=["队列管理"])
async def get_active_queues():
    try:
        queues = [_ensure_queue_defaults(queue) for queue in queue_service.get_active_queues()]
        return queues
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"获取队列列表失败: {exc}") from exc


@app.get("/api/v1/queues", tags=["队列管理"])
async def get_queues(status: Optional[str] = None, page: int = 1, per_page: int = 20):
    try:
        result = queue_service.get_queues(status, page, per_page)
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "获取队列失败"))

        queues = [_ensure_queue_defaults(queue) for queue in result["queues"]]
        return {
            "queues": queues,
            "total": result["total"],
            "page": result["page"],
            "per_page": result["per_page"],
            "pages": result["pages"],
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"获取队列列表失败: {exc}") from exc


@app.get("/api/v1/queues/{queue_id}", tags=["队列管理"])
async def get_queue(queue_id: str):
    try:
        queue = queue_service.get_queue_by_id(queue_id)
        if not queue:
            raise HTTPException(status_code=404, detail="队列不存在")
        return _ensure_queue_defaults(queue)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"获取队列详情失败: {exc}") from exc


@app.post("/api/v1/queues", tags=["队列管理"])
async def create_queue(queue_data: QueueCreate):
    try:
        result = queue_service.create_queue(queue_data)
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "队列创建失败"))
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"创建队列失败: {exc}") from exc


@app.put("/api/v1/queues/{queue_id}", tags=["队列管理"])
async def update_queue(queue_id: str, queue_data: QueueUpdate):
    try:
        result = queue_service.update_queue(queue_id, queue_data)
        if not result.get("success"):
            error = result.get("error", "队列更新失败")
            status_code = 404 if "不存在" in error else 400
            raise HTTPException(status_code=status_code, detail=error)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"更新队列失败: {exc}") from exc


@app.delete("/api/v1/queues/{queue_id}", tags=["队列管理"])
async def delete_queue(queue_id: str):
    try:
        result = queue_service.delete_queue(queue_id)
        if not result.get("success"):
            error = result.get("error", "队列删除失败")
            status_code = 404 if "不存在" in error else 400
            raise HTTPException(status_code=status_code, detail=error)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"删除队列失败: {exc}") from exc


@app.patch("/api/v1/queues/{queue_id}/status", tags=["队列管理"])
async def update_queue_status(queue_id: str, status_update: QueueStatusUpdate):
    try:
        result = queue_service.update_queue_status(queue_id, status_update)
        if not result.get("success"):
            error = result.get("error", "更新队列状态失败")
            status_code = 404 if "不存在" in error else 400
            raise HTTPException(status_code=status_code, detail=error)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"更新队列状态失败: {exc}") from exc

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )

