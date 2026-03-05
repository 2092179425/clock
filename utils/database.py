"""
数据库连接工具
"""
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection
from config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class MongoDB:
    """MongoDB 连接管理"""

    def __init__(self):
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None

    def connect(self):
        """连接数据库"""
        try:
            if settings.MONGODB_USER and settings.MONGODB_PASSWORD:
                connection_string = f"mongodb://{settings.MONGODB_USER}:{settings.MONGODB_PASSWORD}@{settings.MONGODB_HOST}:{settings.MONGODB_PORT}/{settings.MONGODB_DB}"
            else:
                connection_string = f"mongodb://{settings.MONGODB_HOST}:{settings.MONGODB_PORT}/{settings.MONGODB_DB}"

            self.client = MongoClient(connection_string, serverSelectionTimeoutMS=5000)
            self.db = self.client[settings.MONGODB_DB]

            # 测试连接
            self.client.admin.command('ping')
            logger.info(f"MongoDB 连接成功: {settings.MONGODB_DB}")

            # 创建索引
            self._create_indexes()

            return True
        except Exception as e:
            logger.error(f"MongoDB 连接失败: {str(e)}")
            return False

    def _create_indexes(self):
        """创建索引"""
        try:
            # 用户集合索引
            self.db.users.create_index([("ding_id", ASCENDING)], unique=True)
            self.db.users.create_index([("telephone", ASCENDING)])

            # 任务集合索引
            self.db.tasks.create_index([("status", ASCENDING), ("trigger_time", ASCENDING)])
            self.db.tasks.create_index([("creator_id", ASCENDING)])
            self.db.tasks.create_index([("assigned_users.user_id", ASCENDING)])
            self.db.tasks.create_index([("priority", ASCENDING), ("trigger_time", ASCENDING)])

            # 通知历史索引
            self.db.notification_history.create_index([("task_id", ASCENDING), ("created_at", DESCENDING)])

            logger.info("数据库索引创建成功")
        except Exception as e:
            logger.warning(f"索引创建警告: {str(e)}")

    def disconnect(self):
        """断开连接"""
        if self.client:
            self.client.close()
            logger.info("MongoDB 连接已关闭")

    def get_collection(self, name: str) -> Collection:
        """获取集合"""
        return self.db[name]


# 全局实例
mongo_db = MongoDB()


def get_db() -> MongoDB:
    """获取数据库实例（依赖注入）"""
    if not mongo_db.client:
        mongo_db.connect()
    return mongo_db
