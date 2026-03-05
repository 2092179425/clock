"""Task repository - MongoDB access layer."""
from typing import List, Optional
from bson import ObjectId
from datetime import datetime, timedelta
import pytz

from utils.database import get_db
from models.models import TaskStatus, TaskPriority, TaskType

SHANGHAI_TZ = pytz.timezone('Asia/Shanghai')


class TaskRepository:
    """Encapsulates CRUD operations for tasks."""

    def __init__(self) -> None:
        self.db = get_db()
        self.collection = self.db.get_collection("tasks")

    def create(self, task_data: dict) -> str:
        task_data["created_at"] = datetime.now(SHANGHAI_TZ)
        task_data["updated_at"] = datetime.now(SHANGHAI_TZ)
        result = self.collection.insert_one(task_data)
        return str(result.inserted_id)

    def find_by_id(self, task_id: str) -> Optional[dict]:
        try:
            task = self.collection.find_one({"_id": ObjectId(task_id)})
            if task:
                task["_id"] = str(task["_id"])
            return task
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] 查找任务失败: {exc}")
            return None

    def find_many(self, query: dict, skip: int = 0, limit: int = 20, sort: List[tuple] = None) -> List[dict]:
        cursor = self.collection.find(query)
        if sort:
            cursor = cursor.sort(sort)
        tasks = list(cursor.skip(skip).limit(limit))
        for task in tasks:
            task["_id"] = str(task["_id"])
        return tasks

    def find_tasks_by_filters(
        self,
        days: int = None,
        priority: TaskPriority = None,
        status: TaskStatus = None,
        task_type: TaskType = None,
        assigned_user: str = None,
        creator_id: str = None,
        search: str = None,
        skip: int = 0,
        limit: int = 20
    ) -> tuple[List[dict], int]:
        """Compose filters safely (avoid overwriting $or conditions)."""
        and_filters = []

        if days:
            now = datetime.now(SHANGHAI_TZ)
            end_time = now + timedelta(days=days)
            and_filters.append({
                "$or": [
                    # 已触发的任务（无论是否逾期）
                    {"status": TaskStatus.TRIGGERED},
                    # 待触发的任务（在时间范围内）
                    {
                        "status": TaskStatus.PENDING,
                        "trigger_time": {
                            "$gte": now.replace(tzinfo=None),
                            "$lte": end_time.replace(tzinfo=None)
                        }
                    }
                ]
            })

        if priority:
            and_filters.append({"priority": priority})
        if status:
            and_filters.append({"status": status})
        if task_type:
            and_filters.append({"task_type": task_type})
        if assigned_user:
            and_filters.append({"assigned_users.user_id": assigned_user})
        if creator_id:
            and_filters.append({"creator_id": creator_id})
        if search:
            and_filters.append({
                "$or": [
                    {"name": {"$regex": search, "$options": "i"}},
                    {"message": {"$regex": search, "$options": "i"}}
                ]
            })

        query = {"$and": and_filters} if and_filters else {}
        total = self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort([("trigger_time", 1)])
            .skip(skip)
            .limit(limit)
        )
        tasks = list(cursor)
        for task in tasks:
            task["_id"] = str(task["_id"])
        return tasks, total

    def find_pending_tasks(self, window_minutes: int = 5) -> List[dict]:
        now = datetime.now(SHANGHAI_TZ)
        check_until = now + timedelta(minutes=window_minutes)
        query = {
            "status": TaskStatus.PENDING,
            "trigger_time": {
                "$lte": check_until.replace(tzinfo=None)
            }
        }
        tasks = list(self.collection.find(query))
        for task in tasks:
            task["_id"] = str(task["_id"])
        return tasks

    def update(self, task_id: str, update_data: dict) -> bool:
        try:
            update_data["updated_at"] = datetime.now(SHANGHAI_TZ)
            result = self.collection.update_one(
                {"_id": ObjectId(task_id)},
                {"$set": update_data}
            )
            return result.modified_count > 0
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] 更新任务失败: {exc}")
            return False

    def atomic_update(self, query: dict, update: dict) -> bool:
        try:
            result = self.collection.update_one(query, update)
            return result.modified_count > 0
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] 原子更新失败: {exc}")
            return False

    def delete(self, task_id: str) -> bool:
        try:
            result = self.collection.delete_one({"_id": ObjectId(task_id)})
            return result.deleted_count > 0
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] 删除任务失败: {exc}")
            return False

    def delete_completed_tasks(self, creator_id: str = None) -> int:
        query = {"status": TaskStatus.CONFIRMED}
        if creator_id:
            query["creator_id"] = creator_id
        result = self.collection.delete_many(query)
        return result.deleted_count

    def count_by_status(self, status: TaskStatus, additional_query: dict = None) -> int:
        query = {"status": status}
        if additional_query:
            query.update(additional_query)
        return self.collection.count_documents(query)

    def get_statistics(self) -> dict:
        now = datetime.now(SHANGHAI_TZ)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return {
            "pending_count": self.count_by_status(TaskStatus.PENDING),
            "triggered_count": self.count_by_status(TaskStatus.TRIGGERED),
            "confirmed_today_count": self.collection.count_documents({
                "status": TaskStatus.CONFIRMED,
                "confirmed_at": {"$gte": today_start.isoformat()}
            }),
            "total_count": self.collection.count_documents({})
        }

    def update_workflow_status(
        self,
        task_id: str,
        workflow_status: str,
        workflow_task_id: str = None,
        workflow_result: str = None,
        workflow_error: str = None
    ) -> bool:
        try:
            update_data = {
                "workflow_config.workflow_status": workflow_status,
                "updated_at": datetime.now(SHANGHAI_TZ)
            }
            if workflow_task_id:
                update_data["workflow_config.workflow_task_id"] = workflow_task_id
            if workflow_result:
                update_data["workflow_config.workflow_result"] = workflow_result
                update_data["workflow_config.executed_at"] = datetime.now(SHANGHAI_TZ)
            if workflow_error:
                update_data["workflow_config.workflow_error"] = workflow_error

            result = self.collection.update_one(
                {"_id": ObjectId(task_id)},
                {"$set": update_data}
            )
            return result.modified_count > 0
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] 更新工作流状态失败: {exc}")
            return False
