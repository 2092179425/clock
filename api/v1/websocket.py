"""
WebSocket API 路由 - 实时任务推送
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import List, Any
import json
import asyncio
import logging
from datetime import datetime

router = APIRouter()
logger = logging.getLogger(__name__)

# WebSocket 连接管理
class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        """接受新连接"""
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"新WebSocket连接，当前连接数: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        """断开连接"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket断开，当前连接数: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        """广播消息到所有连接"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(_to_json_safe(message))
            except Exception as e:
                logger.error(f"发送消息失败: {str(e)}")
                disconnected.append(connection)

        # 移除断开的连接
        for conn in disconnected:
            self.disconnect(conn)


manager = ConnectionManager()


@router.websocket("/ws/tasks")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 端点 - 任务实时推送"""
    await manager.connect(websocket)

    try:
        while True:
            # 接收客户端心跳或消息
            data = await websocket.receive_text()

            # 简单的心跳响应
            if data == "ping":
                await websocket.send_text("pong")
            else:
                # 处理其他消息（可扩展）
                pass

    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("客户端主动断开连接")
    except Exception as e:
        manager.disconnect(websocket)
        logger.error(f"WebSocket异常: {str(e)}")


async def notify_task_triggered(task_data: dict):
    """通知任务已触发（供调度器调用）"""
    message = {
        "type": "task_triggered",
        "data": _to_json_safe(task_data),
        "timestamp": task_data.get("triggered_at")
    }
    await manager.broadcast(message)


async def notify_task_confirmed(task_data: dict):
    """通知任务已确认（供API调用）"""
    message = {
        "type": "task_confirmed",
        "data": _to_json_safe(task_data),
        "timestamp": task_data.get("confirmed_at")
    }
    await manager.broadcast(message)
def _to_json_safe(obj: Any) -> Any:
    """递归将对象中的 datetime 等不可序列化类型转换为可序列化格式。"""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_json_safe(v) for v in obj]
    return obj
