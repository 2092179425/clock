"""
用户 Service - 业务逻辑层
"""
from typing import List, Optional
from repositories.user_repository import UserRepository
from schemas.user_schema import UserCreate, UserUpdate


class UserService:
    """用户业务逻辑"""

    def __init__(self):
        self.user_repo = UserRepository()

    def create_user(self, user_data: UserCreate) -> dict:
        """创建用户"""
        # 检查钉钉ID是否已存在
        existing = self.user_repo.find_by_ding_id(user_data.ding_id)
        if existing:
            raise ValueError("钉钉ID已存在")

        user_dict = user_data.model_dump()
        user_dict["is_active"] = True

        user_id = self.user_repo.create(user_dict)

        return {
            "status": "success",
            "message": "用户创建成功",
            "user_id": user_id
        }

    def get_user(self, user_id: str) -> Optional[dict]:
        """获取用户详情"""
        return self.user_repo.find_by_id(user_id)

    def get_all_users(self, skip: int = 0, limit: int = 100, is_active: bool = None) -> dict:
        """获取所有用户"""
        users = self.user_repo.find_all(skip, limit, is_active)
        total = self.user_repo.count(is_active)

        return {
            "users": users,
            "total": total,
            "page": skip // limit + 1 if limit > 0 else 1,
            "limit": limit
        }

    def search_users(self, keyword: str, skip: int = 0, limit: int = 100) -> dict:
        """搜索用户"""
        users = self.user_repo.search(keyword, skip, limit)

        return {
            "users": users,
            "total": len(users)
        }

    def update_user(self, user_id: str, update_data: UserUpdate) -> dict:
        """更新用户"""
        user = self.user_repo.find_by_id(user_id)
        if not user:
            raise ValueError("用户不存在")

        update_dict = update_data.model_dump(exclude_unset=True)
        success = self.user_repo.update(user_id, update_dict)

        return {
            "status": "success" if success else "error",
            "message": "用户更新成功" if success else "用户更新失败"
        }

    def delete_user(self, user_id: str) -> dict:
        """删除用户"""
        success = self.user_repo.delete(user_id)

        return {
            "status": "success" if success else "error",
            "message": "用户删除成功" if success else "用户删除失败"
        }
