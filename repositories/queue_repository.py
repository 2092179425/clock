"""
队列数据访问层
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from bson import ObjectId
from pymongo import MongoClient
from pydantic import BaseModel
from models.models import QueueStatus
from config import settings
import logging


class QueueRepository:
    """队列数据访问层"""

    def __init__(self):
        """初始化MongoDB连接"""
        self.client = MongoClient(
            host=settings.MONGODB_HOST,
            port=settings.MONGODB_PORT,
            username=settings.MONGODB_USER,
            password=settings.MONGODB_PASSWORD
        )
        self.db = self.client[settings.MONGODB_DB]
        self.collection = self.db.queues

    @staticmethod
    def _to_object_id(value: str):
        if value in (None, "", "None"):
            return None
        try:
            return ObjectId(value)
        except Exception:
            return value

    def create(self, queue_data: Dict[str, Any]) -> str:
        """创建队列"""
        logging.info("[QueueRepository] inserting data: %s", queue_data)
        if isinstance(queue_data, BaseModel):
            data = queue_data.model_dump()
        else:
            data = dict(queue_data)
        data.pop("_id", None)
        now = datetime.utcnow().isoformat()
        if isinstance(data.get("status"), QueueStatus):
            data["status"] = data["status"].value
        data.setdefault("created_at", now)
        data.setdefault("updated_at", now)
        result = self.collection.insert_one(data)
        return str(result.inserted_id)

    def get_by_id(self, queue_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取队列"""
        oid = self._to_object_id(queue_id)
        queue_dict = self.collection.find_one({"_id": oid})
        return queue_dict

    def get_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """根据名称获取队列"""
        queue_dict = self.collection.find_one({"name": name})
        return queue_dict

    def get_all(
        self,
        status: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> tuple[List[Dict[str, Any]], int]:
        """获取队列列表"""
        query = {}
        if status:
            query["status"] = status

        # 计算跳过的数量
        skip = (page - 1) * per_page

        # 获取总数
        total = self.collection.count_documents(query)

        # 获取分页数据，按优先级降序，创建时间降序排序
        cursor = self.collection.find(query).sort([
            ("priority", -1),
            ("created_at", -1)
        ]).skip(skip).limit(per_page)

        queues = list(cursor)
        return queues, total

    def update(self, queue_id: str, update_data: Dict[str, Any]) -> bool:
        """更新队列"""
        if isinstance(update_data, BaseModel):
            update_doc = update_data.model_dump(exclude_none=True)
        else:
            update_doc = dict(update_data)
        if isinstance(update_doc.get("status"), QueueStatus):
            update_doc["status"] = update_doc["status"].value
        update_doc["updated_at"] = datetime.utcnow().isoformat()
        result = self.collection.update_one(
            {"_id": self._to_object_id(queue_id)},
            {"$set": update_doc}
        )
        return result.modified_count > 0

    def delete(self, queue_id: str) -> bool:
        """删除队列"""
        result = self.collection.delete_one({"_id": self._to_object_id(queue_id)})
        return result.deleted_count > 0

    def update_status(self, queue_id: str, status: str) -> bool:
        """更新队列状态"""
        result = self.collection.update_one(
            {"_id": self._to_object_id(queue_id)},
            {"$set": {
                "status": status,
                "updated_at": datetime.now().isoformat()
            }}
        )
        return result.modified_count > 0

    def get_active_queues(self) -> List[Dict[str, Any]]:
        """获取所有活跃队列"""
        cursor = self.collection.find({"status": QueueStatus.ACTIVE}).sort([
            ("priority", -1),
            ("created_at", -1)
        ])
        return list(cursor)

    def name_exists(self, name: str, exclude_id: Optional[str] = None) -> bool:
        """检查队列名称是否存在"""
        query = {"name": name}
        if exclude_id:
            query["_id"] = {"$ne": self._to_object_id(exclude_id)}
        count = self.collection.count_documents(query)
        return count > 0

    def close(self):
        """关闭数据库连接"""
        self.client.close()


# 创建全局实例
queue_repository = QueueRepository()
