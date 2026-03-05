"""
通知历史 Repository - 数据访问层
"""
from typing import List, Optional
from bson import ObjectId
from utils.database import get_db
from datetime import datetime
import pytz

SHANGHAI_TZ = pytz.timezone('Asia/Shanghai')


class NotificationRepository:
    """通知历史数据访问"""

    def __init__(self):
        self.db = get_db()
        self.collection = self.db.get_collection("notification_history")

    def create(self, notification_data: dict) -> str:
        """创建通知记录"""
        notification_data["created_at"] = datetime.now(SHANGHAI_TZ)
        result = self.collection.insert_one(notification_data)
        return str(result.inserted_id)

    def find_by_task_id(self, task_id: str, skip: int = 0, limit: int = 50) -> List[dict]:
        """根据任务ID查找通知历史"""
        notifications = list(
            self.collection.find({"task_id": task_id})
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )
        for notif in notifications:
            notif["_id"] = str(notif["_id"])
        return notifications

    def find_recent(self, skip: int = 0, limit: int = 100) -> List[dict]:
        """查找最近的通知记录"""
        notifications = list(
            self.collection.find({})
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )
        for notif in notifications:
            notif["_id"] = str(notif["_id"])
        return notifications

    def count_by_task(self, task_id: str) -> int:
        """统计某任务的通知次数"""
        return self.collection.count_documents({"task_id": task_id})
