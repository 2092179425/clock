"""
队列业务逻辑层
"""
from typing import List, Optional, Dict, Any, Tuple
from repositories.queue_repository import queue_repository
from schemas.queue_schema import QueueCreate, QueueUpdate, QueueStatusUpdate
from models.models import QueueStatus
import logging

logger = logging.getLogger(__name__)


class QueueService:
    """队列业务逻辑层"""

    def __init__(self):
        self.queue_repo = queue_repository

    @staticmethod
    def _ensure_queue_defaults(queue: Dict[str, Any]) -> None:
        """为缺失的Celery配置填充默认值"""
        if queue is None:
            return
        queue.setdefault("celery_app", "celery_app_linux")
        queue.setdefault("celery_task", "claude_code_agent_1")
        if isinstance(queue.get("status"), QueueStatus):
            queue["status"] = queue["status"].value

    def create_queue(self, queue_data: QueueCreate) -> Dict[str, Any]:
        """创建队列"""
        try:
            # 检查队列名称是否已存在
            if self.queue_repo.name_exists(queue_data.name):
                return {
                    "success": False,
                    "error": "队列名称已存在"
                }

            # 准备队列数据
            queue_dict = {
                "name": queue_data.name,
                "label": queue_data.label,
                "description": queue_data.description,
                "celery_app": queue_data.celery_app,
                "celery_task": queue_data.celery_task,
                "status": QueueStatus.ACTIVE.value,
                "priority": queue_data.priority
            }

            # 创建队列
            queue_id = self.queue_repo.create(queue_dict)

            logger.info(f"队列创建成功: {queue_data.name} (ID: {queue_id})")

            return {
                "success": True,
                "queue_id": queue_id,
                "message": "队列创建成功"
            }
        except Exception as e:
            logger.error(f"创建队列失败: {str(e)}")
            return {
                "success": False,
                "error": f"创建队列失败: {str(e)}"
            }

    def get_queue_by_id(self, queue_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取队列"""
        try:
            queue = self.queue_repo.get_by_id(queue_id)
            if queue:
                # 转换ObjectId为字符串
                queue["_id"] = str(queue["_id"])
                self._ensure_queue_defaults(queue)
            return queue
        except Exception as e:
            logger.error(f"获取队列失败: {str(e)}")
            return None

    def get_queue_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """根据名称获取队列"""
        try:
            queue = self.queue_repo.get_by_name(name)
            if queue:
                # 转换ObjectId为字符串
                queue["_id"] = str(queue["_id"])
                self._ensure_queue_defaults(queue)
            return queue
        except Exception as e:
            logger.error(f"获取队列失败: {str(e)}")
            return None

    def get_queues(
        self,
        status: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> Dict[str, Any]:
        """获取队列列表"""
        try:
            queues, total = self.queue_repo.get_all(status, page, per_page)

            # 转换ObjectId为字符串
            for queue in queues:
                queue["_id"] = str(queue["_id"])
                self._ensure_queue_defaults(queue)

            return {
                "success": True,
                "queues": queues,
                "total": total,
                "page": page,
                "per_page": per_page,
                "pages": (total + per_page - 1) // per_page
            }
        except Exception as e:
            logger.error(f"获取队列列表失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取队列列表失败: {str(e)}",
                "queues": [],
                "total": 0,
                "page": page,
                "per_page": per_page
            }

    def update_queue(self, queue_id: str, update_data: QueueUpdate) -> Dict[str, Any]:
        """更新队列"""
        try:
            # 获取现有队列
            existing_queue = self.queue_repo.get_by_id(queue_id)
            if not existing_queue:
                return {
                    "success": False,
                    "error": "队列不存在"
                }

            # 如果更新名称，检查是否与其他队列冲突
            if update_data.name and update_data.name != existing_queue["name"]:
                if self.queue_repo.name_exists(update_data.name, exclude_id=queue_id):
                    return {
                        "success": False,
                        "error": "队列名称已存在"
                    }

            # 准备更新数据
            update_dict = {}
            if update_data.label is not None:
                update_dict["label"] = update_data.label
            if update_data.description is not None:
                update_dict["description"] = update_data.description
            if update_data.status is not None:
                update_dict["status"] = update_data.status
            if update_data.priority is not None:
                update_dict["priority"] = update_data.priority
            if update_data.celery_app is not None:
                update_dict["celery_app"] = update_data.celery_app
            if update_data.celery_task is not None:
                update_dict["celery_task"] = update_data.celery_task
            if update_data.name is not None:
                update_dict["name"] = update_data.name

            if not update_dict:
                return {
                    "success": False,
                    "error": "没有提供要更新的字段"
                }

            # 执行更新
            success = self.queue_repo.update(queue_id, update_dict)

            if success:
                logger.info(f"队列更新成功: {queue_id}")
                return {
                    "success": True,
                    "message": "队列更新成功"
                }
            else:
                return {
                    "success": False,
                    "error": "队列更新失败"
                }
        except Exception as e:
            logger.error(f"更新队列失败: {str(e)}")
            return {
                "success": False,
                "error": f"更新队列失败: {str(e)}"
            }

    def update_queue_status(self, queue_id: str, status_update: QueueStatusUpdate) -> Dict[str, Any]:
        """更新队列状态"""
        try:
            # 检查队列是否存在
            existing_queue = self.queue_repo.get_by_id(queue_id)
            if not existing_queue:
                return {
                    "success": False,
                    "error": "队列不存在"
                }

            # 执行状态更新
            success = self.queue_repo.update_status(queue_id, status_update.status)

            if success:
                logger.info(f"队列状态更新成功: {queue_id} -> {status_update.status}")
                return {
                    "success": True,
                    "message": "队列状态更新成功"
                }
            else:
                return {
                    "success": False,
                    "error": "队列状态更新失败"
                }
        except Exception as e:
            logger.error(f"更新队列状态失败: {str(e)}")
            return {
                "success": False,
                "error": f"更新队列状态失败: {str(e)}"
            }

    def delete_queue(self, queue_id: str) -> Dict[str, Any]:
        """删除队列"""
        try:
            # 检查队列是否存在
            existing_queue = self.queue_repo.get_by_id(queue_id)
            if not existing_queue:
                return {
                    "success": False,
                    "error": "队列不存在"
                }

            # 执行删除
            success = self.queue_repo.delete(queue_id)

            if success:
                logger.info(f"队列删除成功: {queue_id}")
                return {
                    "success": True,
                    "message": "队列删除成功"
                }
            else:
                return {
                    "success": False,
                    "error": "队列删除失败"
                }
        except Exception as e:
            logger.error(f"删除队列失败: {str(e)}")
            return {
                "success": False,
                "error": f"删除队列失败: {str(e)}"
            }

    def get_active_queues(self) -> List[Dict[str, Any]]:
        """获取所有活跃队列"""
        try:
            queues = self.queue_repo.get_active_queues()

            # 转换ObjectId为字符串
            for queue in queues:
                queue["_id"] = str(queue["_id"])
                self._ensure_queue_defaults(queue)

            return queues
        except Exception as e:
            logger.error(f"获取活跃队列失败: {str(e)}")
            return []

    def init_default_queues(self) -> None:
        """初始化默认队列"""
        default_queues = [
            {
                "name": "celery_broker:celery",
                "label": "Celery 默认队列",
                "description": "标准 Celery 任务队列",
                "celery_app": "celery_app_linux",
                "celery_task": "default_task",
                "priority": 5
            },
            {
                "name": "celery_broker:claude_tasks",
                "label": "Claude 任务队列",
                "description": "Claude Code Worker 专用队列",
                "celery_app": "celery_app_linux",
                "celery_task": "claude_code_agent_1",
                "priority": 10
            },
            {
                "name": "celery_broker:high_priority",
                "label": "高优先级队列",
                "description": "高优先级任务处理队列",
                "celery_app": "celery_app_linux",
                "celery_task": "high_priority_worker",
                "priority": 8
            },
            {
                "name": "celery_broker:low_priority",
                "label": "低优先级队列",
                "description": "低优先级后台任务队列",
                "celery_app": "celery_app_linux",
                "celery_task": "low_priority_worker",
                "priority": 2
            }
        ]

        for queue_data in default_queues:
            try:
                # 检查队列是否已存在
                if not self.queue_repo.name_exists(queue_data["name"]):
                    queue_dict = {
                        **queue_data,
                        "status": QueueStatus.ACTIVE.value
                    }
                    queue_id = self.queue_repo.create(queue_dict)
                    logger.info(f"默认队列创建成功: {queue_data['name']} (ID: {queue_id})")
                else:
                    logger.info(f"默认队列已存在: {queue_data['name']}")
            except Exception as e:
                logger.error(f"创建默认队列失败: {queue_data['name']}, 错误: {str(e)}")


# 创建全局实例
queue_service = QueueService()
