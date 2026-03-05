"""
临时内存数据存储 - 用于前端测试（不依赖 MongoDB）
"""
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import uuid

# 内存数据存储
users_db: List[Dict] = []
tasks_db: List[Dict] = []
notifications_db: List[Dict] = []

# 初始化一些测试数据
def init_mock_data():
    """初始化测试数据"""
    global users_db, tasks_db

    # 创建测试用户
    users_db = [
        {
            "_id": str(uuid.uuid4()),
            "name": "张三",
            "ding_id": "ding_zhangsan",
            "telephone": "13800138001",
            "created_at": datetime.now().isoformat()
        },
        {
            "_id": str(uuid.uuid4()),
            "name": "李四",
            "ding_id": "ding_lisi",
            "telephone": "13800138002",
            "created_at": datetime.now().isoformat()
        },
        {
            "_id": str(uuid.uuid4()),
            "name": "王五",
            "ding_id": "ding_wangwu",
            "telephone": "13800138003",
            "created_at": datetime.now().isoformat()
        }
    ]

    # 创建测试任务
    now = datetime.now()
    tasks_db = [
        {
            "_id": str(uuid.uuid4()),
            "name": "项目周会",
            "message": "每周一上午10点项目进度汇报会议",
            "trigger_time": (now + timedelta(hours=2)).isoformat(),
            "priority": "high",
            "status": "pending",
            "creator_id": users_db[0]["_id"],
            "assigned_users": [
                {"user_id": users_db[0]["_id"], "name": users_db[0]["name"], "ding_id": users_db[0]["ding_id"]},
                {"user_id": users_db[1]["_id"], "name": users_db[1]["name"], "ding_id": users_db[1]["ding_id"]}
            ],
            "repeat_enabled": True,
            "repeat_config": {
                "mode": "weekly",
                "interval": 1,
                "end_date": None
            },
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "triggered_at": None,
            "confirmed_at": None,
            "confirmed_by": None,
            "is_overdue": False
        },
        {
            "_id": str(uuid.uuid4()),
            "name": "紧急Bug修复",
            "message": "生产环境登录失败问题需要立即处理",
            "trigger_time": (now - timedelta(hours=3)).isoformat(),
            "priority": "urgent",
            "status": "triggered",
            "creator_id": users_db[0]["_id"],
            "assigned_users": [
                {"user_id": users_db[2]["_id"], "name": users_db[2]["name"], "ding_id": users_db[2]["ding_id"]}
            ],
            "repeat_enabled": False,
            "repeat_config": None,
            "created_at": (now - timedelta(hours=4)).isoformat(),
            "updated_at": (now - timedelta(hours=3)).isoformat(),
            "triggered_at": (now - timedelta(hours=3)).isoformat(),
            "confirmed_at": None,
            "confirmed_by": None,
            "is_overdue": True  # 已触发超过2小时
        },
        {
            "_id": str(uuid.uuid4()),
            "name": "代码审查",
            "message": "新功能代码提交后需要进行代码审查",
            "trigger_time": (now + timedelta(days=1)).isoformat(),
            "priority": "normal",
            "status": "pending",
            "creator_id": users_db[1]["_id"],
            "assigned_users": [
                {"user_id": users_db[0]["_id"], "name": users_db[0]["name"], "ding_id": users_db[0]["ding_id"]}
            ],
            "repeat_enabled": False,
            "repeat_config": None,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "triggered_at": None,
            "confirmed_at": None,
            "confirmed_by": None,
            "is_overdue": False
        },
        {
            "_id": str(uuid.uuid4()),
            "name": "每日站会",
            "message": "团队每日站会同步进度",
            "trigger_time": (now - timedelta(hours=1)).isoformat(),
            "priority": "normal",
            "status": "confirmed",
            "creator_id": users_db[0]["_id"],
            "assigned_users": [
                {"user_id": users_db[0]["_id"], "name": users_db[0]["name"], "ding_id": users_db[0]["ding_id"]},
                {"user_id": users_db[1]["_id"], "name": users_db[1]["name"], "ding_id": users_db[1]["ding_id"]},
                {"user_id": users_db[2]["_id"], "name": users_db[2]["name"], "ding_id": users_db[2]["ding_id"]}
            ],
            "repeat_enabled": True,
            "repeat_config": {
                "mode": "daily",
                "interval": 1,
                "end_date": None
            },
            "created_at": (now - timedelta(days=1)).isoformat(),
            "updated_at": (now - timedelta(minutes=30)).isoformat(),
            "triggered_at": (now - timedelta(hours=1)).isoformat(),
            "confirmed_at": (now - timedelta(minutes=30)).isoformat(),
            "confirmed_by": users_db[0]["_id"],
            "is_overdue": False
        }
    ]

    print(f"[INFO] 初始化测试数据：{len(users_db)} 个用户，{len(tasks_db)} 个任务")

# 启动时初始化
init_mock_data()


# Mock Repository 函数
class MockUserRepository:
    """Mock 用户仓储"""

    def find_all(self, skip: int = 0, limit: int = 100) -> List[Dict]:
        """获取所有用户"""
        return users_db[skip:skip + limit]

    def count(self) -> int:
        """用户总数"""
        return len(users_db)

    def find_by_id(self, user_id: str) -> Optional[Dict]:
        """根据ID查找用户"""
        for user in users_db:
            if user["_id"] == user_id:
                return user
        return None

    def create(self, user_data: Dict) -> Dict:
        """创建用户"""
        user = {
            "_id": str(uuid.uuid4()),
            "created_at": datetime.now().isoformat(),
            **user_data
        }
        users_db.append(user)
        return user

    def update(self, user_id: str, user_data: Dict) -> Optional[Dict]:
        """更新用户"""
        for i, user in enumerate(users_db):
            if user["_id"] == user_id:
                users_db[i].update(user_data)
                users_db[i]["updated_at"] = datetime.now().isoformat()
                return users_db[i]
        return None

    def delete(self, user_id: str) -> bool:
        """删除用户"""
        global users_db
        original_len = len(users_db)
        users_db = [u for u in users_db if u["_id"] != user_id]
        return len(users_db) < original_len

    def search(self, keyword: str) -> List[Dict]:
        """搜索用户"""
        keyword_lower = keyword.lower()
        return [
            u for u in users_db
            if keyword_lower in u["name"].lower()
            or keyword_lower in u.get("ding_id", "").lower()
            or keyword_lower in u.get("telephone", "")
        ]


class MockTaskRepository:
    """Mock 任务仓储"""

    def find_with_filters(self, filters: Dict, skip: int = 0, limit: int = 100) -> List[Dict]:
        """根据条件查询任务"""
        result = tasks_db.copy()

        # 状态筛选
        if filters.get("status"):
            result = [t for t in result if t["status"] == filters["status"]]

        # 优先级筛选
        if filters.get("priority"):
            result = [t for t in result if t["priority"] == filters["priority"]]

        # 搜索
        if filters.get("search"):
            keyword = filters["search"].lower()
            result = [
                t for t in result
                if keyword in t["name"].lower() or keyword in t["message"].lower()
            ]

        # 时间范围筛选
        if filters.get("days"):
            days = filters["days"]
            cutoff_time = datetime.now() - timedelta(days=days)
            result = [
                t for t in result
                if datetime.fromisoformat(t["trigger_time"]) >= cutoff_time
            ]

        # 排序：优先级 + 触发时间
        priority_order = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
        result.sort(key=lambda x: (
            priority_order.get(x["priority"], 999),
            x["trigger_time"]
        ))

        return result[skip:skip + limit]

    def count_with_filters(self, filters: Dict) -> int:
        """统计符合条件的任务数"""
        return len(self.find_with_filters(filters, skip=0, limit=9999))

    def find_by_id(self, task_id: str) -> Optional[Dict]:
        """根据ID查找任务"""
        for task in tasks_db:
            if task["_id"] == task_id:
                return task
        return None

    def create(self, task_data: Dict) -> Dict:
        """创建任务"""
        task = {
            "_id": str(uuid.uuid4()),
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "triggered_at": None,
            "confirmed_at": None,
            "confirmed_by": None,
            "is_overdue": False,
            **task_data
        }
        tasks_db.append(task)
        return task

    def update(self, task_id: str, task_data: Dict) -> Optional[Dict]:
        """更新任务"""
        for i, task in enumerate(tasks_db):
            if task["_id"] == task_id:
                tasks_db[i].update(task_data)
                tasks_db[i]["updated_at"] = datetime.now().isoformat()
                return tasks_db[i]
        return None

    def delete(self, task_id: str) -> bool:
        """删除任务"""
        global tasks_db
        original_len = len(tasks_db)
        tasks_db = [t for t in tasks_db if t["_id"] != task_id]
        return len(tasks_db) < original_len

    def delete_completed(self, creator_id: Optional[str] = None) -> int:
        """删除已完成任务"""
        global tasks_db
        original_len = len(tasks_db)
        if creator_id:
            tasks_db = [
                t for t in tasks_db
                if not (t["status"] == "confirmed" and t.get("creator_id") == creator_id)
            ]
        else:
            tasks_db = [t for t in tasks_db if t["status"] != "confirmed"]
        return original_len - len(tasks_db)

    def get_statistics(self) -> Dict:
        """获取统计数据"""
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        pending_count = len([t for t in tasks_db if t["status"] == "pending"])
        triggered_count = len([t for t in tasks_db if t["status"] == "triggered"])
        overdue_count = len([t for t in tasks_db if t.get("is_overdue", False)])
        confirmed_today_count = len([
            t for t in tasks_db
            if t["status"] == "confirmed" and t.get("confirmed_at")
            and datetime.fromisoformat(t["confirmed_at"]) >= today_start
        ])

        return {
            "pending_count": pending_count,
            "triggered_count": triggered_count,
            "overdue_count": overdue_count,
            "confirmed_today_count": confirmed_today_count
        }


# 全局实例
mock_user_repo = MockUserRepository()
mock_task_repo = MockTaskRepository()
