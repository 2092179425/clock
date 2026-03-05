"""
用户 Repository - 数据访问层
"""
from typing import List, Optional
from bson import ObjectId
from utils.database import get_db
from datetime import datetime


class UserRepository:
    """用户数据访问"""

    def __init__(self):
        self.db = get_db()
        self.collection = self.db.get_collection("users")

    def create(self, user_data: dict) -> str:
        """创建用户"""
        user_data["created_at"] = datetime.now()
        user_data["updated_at"] = datetime.now()
        result = self.collection.insert_one(user_data)
        return str(result.inserted_id)

    def find_by_id(self, user_id: str) -> Optional[dict]:
        """根据ID查找用户"""
        try:
            user = self.collection.find_one({"_id": ObjectId(user_id)})
            if user:
                user["_id"] = str(user["_id"])
            return user
        except Exception as e:
            print(f"[ERROR] 查找用户失败: {str(e)}")
            return None

    def find_by_ding_id(self, ding_id: str) -> Optional[dict]:
        """根据钉钉ID查找用户"""
        user = self.collection.find_one({"ding_id": ding_id})
        if user:
            user["_id"] = str(user["_id"])
        return user

    def find_all(self, skip: int = 0, limit: int = 100, is_active: bool = None) -> List[dict]:
        """查找所有用户"""
        query = {}
        if is_active is not None:
            query["is_active"] = is_active

        users = list(self.collection.find(query).skip(skip).limit(limit))
        for user in users:
            user["_id"] = str(user["_id"])
        return users

    def search(self, keyword: str, skip: int = 0, limit: int = 100) -> List[dict]:
        """搜索用户"""
        query = {
            "$or": [
                {"name": {"$regex": keyword, "$options": "i"}},
                {"ding_id": {"$regex": keyword, "$options": "i"}},
                {"telephone": {"$regex": keyword, "$options": "i"}},
                {"department": {"$regex": keyword, "$options": "i"}}
            ]
        }
        users = list(self.collection.find(query).skip(skip).limit(limit))
        for user in users:
            user["_id"] = str(user["_id"])
        return users

    def update(self, user_id: str, update_data: dict) -> bool:
        """更新用户"""
        try:
            update_data["updated_at"] = datetime.now()
            result = self.collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": update_data}
            )
            return result.modified_count > 0
        except Exception as e:
            print(f"[ERROR] 更新用户失败: {str(e)}")
            return False

    def delete(self, user_id: str) -> bool:
        """删除用户"""
        try:
            result = self.collection.delete_one({"_id": ObjectId(user_id)})
            return result.deleted_count > 0
        except Exception as e:
            print(f"[ERROR] 删除用户失败: {str(e)}")
            return False

    def count(self, is_active: bool = None) -> int:
        """统计用户数量"""
        query = {}
        if is_active is not None:
            query["is_active"] = is_active
        return self.collection.count_documents(query)

    def find_by_ids(self, user_ids: List[str]) -> List[dict]:
        """批量查找用户"""
        try:
            object_ids = [ObjectId(uid) for uid in user_ids]
            users = list(self.collection.find({"_id": {"$in": object_ids}}))
            for user in users:
                user["_id"] = str(user["_id"])
            return users
        except Exception as e:
            print(f"[ERROR] 批量查找用户失败: {str(e)}")
            return []
