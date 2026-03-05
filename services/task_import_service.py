"""
任务导入服务 - 支持 CSV 和 Excel 文件批量导入
"""
import pandas as pd
from datetime import datetime
from typing import List, Dict, Optional
from io import BytesIO

from schemas.task_schema import TaskCreate
from repositories.user_repository import UserRepository
from repositories.task_repository import TaskRepository
from services.task_service import TaskService
from utils.time_utils import get_shanghai_now, parse_datetime_with_tz


class TaskImportService:
    """任务导入服务"""

    def __init__(self):
        self.user_repo = UserRepository()
        self.task_service = TaskService()

    def import_tasks_from_file(
        self, file_content: bytes, filename: str, creator_id: str = "system_import"
    ) -> Dict:
        """
        从文件导入任务

        Args:
            file_content: 文件内容（字节）
            filename: 文件名
            creator_id: 创建者ID

        Returns:
            导入结果统计
        """
        # 读取文件为 DataFrame
        try:
            df = self._read_file(file_content, filename)
        except Exception as e:
            return {
                "success": False,
                "error": f"文件读取失败: {str(e)}",
                "total": 0,
                "success_count": 0,
                "failed_count": 0,
                "errors": []
            }

        # 验证必填列
        required_columns = ["task_name", "task_message", "trigger_time"]
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            return {
                "success": False,
                "error": f"缺少必填列: {', '.join(missing_columns)}",
                "total": 0,
                "success_count": 0,
                "failed_count": 0,
                "errors": []
            }

        # 处理每一行
        total = len(df)
        success_count = 0
        failed_count = 0
        errors = []

        for index, row in df.iterrows():
            row_num = index + 2  # Excel/CSV 行号（从1开始，+1表头）
            try:
                # 解析并创建任务
                task_data = self._parse_row_to_task(row, creator_id)
                self.task_service.create_task(task_data)
                success_count += 1
            except Exception as e:
                failed_count += 1
                errors.append({
                    "row": row_num,
                    "task_name": str(row.get("task_name", "")),
                    "error": str(e)
                })

        return {
            "success": True,
            "total": total,
            "success_count": success_count,
            "failed_count": failed_count,
            "errors": errors
        }

    def _read_file(self, file_content: bytes, filename: str) -> pd.DataFrame:
        """读取文件内容为 DataFrame"""
        file_ext = filename.lower().split(".")[-1]

        if file_ext == "csv":
            # 尝试多种编码读取 CSV
            for encoding in ["utf-8", "gbk", "gb2312", "utf-8-sig"]:
                try:
                    df = pd.read_csv(BytesIO(file_content), encoding=encoding)
                    return df
                except UnicodeDecodeError:
                    continue
            raise ValueError("CSV 文件编码不支持，请使用 UTF-8 编码")

        elif file_ext in ["xlsx", "xls"]:
            df = pd.read_excel(BytesIO(file_content))
            return df

        else:
            raise ValueError(f"不支持的文件格式: {file_ext}")

    def _parse_row_to_task(self, row: pd.Series, creator_id: str) -> TaskCreate:
        """将 DataFrame 行数据解析为 TaskCreate 对象"""

        # 1. 基础字段验证
        task_name = str(row.get("task_name", "")).strip()
        if not task_name or task_name == "nan":
            raise ValueError("任务名称不能为空")

        task_message = str(row.get("task_message", "")).strip()
        if not task_message or task_message == "nan":
            raise ValueError("任务描述不能为空")

        # 2. 解析触发时间
        trigger_time_str = str(row.get("trigger_time", "")).strip()
        if not trigger_time_str or trigger_time_str == "nan":
            raise ValueError("触发时间不能为空")

        trigger_time = self._parse_datetime(trigger_time_str)
        if not trigger_time:
            raise ValueError(f"触发时间格式错误: {trigger_time_str}，正确格式：YYYY-MM-DD HH:mm")

        # 3. 优先级
        priority = str(row.get("priority", "normal")).strip().lower()
        if priority == "nan" or not priority:
            priority = "normal"
        if priority not in ["urgent", "high", "normal", "low"]:
            raise ValueError(f"优先级错误: {priority}，只能是 urgent/high/normal/low")

        # 4. 解析分配用户
        assigned_users = self._parse_assigned_users(row.get("assigned_ding_ids", ""))

        # 5. 解析重复规则
        recurrence_rule_str = str(row.get("recurrence_rule", "")).strip()
        recurrence = self._parse_recurrence_rule(recurrence_rule_str, trigger_time)

        # 6. 解析结束日期
        end_date_str = str(row.get("end_date", "")).strip()
        end_date = None
        if end_date_str and end_date_str != "nan":
            end_date = self._parse_date(end_date_str)
            if end_date and end_date < trigger_time:
                raise ValueError("结束日期不能早于触发时间")

        # 构造 TaskCreate 对象
        task_data = TaskCreate(
            name=task_name,
            message=task_message,
            trigger_time=trigger_time,
            priority=priority,
            is_one_time=recurrence["is_one_time"],
            repeat_pattern=recurrence["repeat_pattern"],
            repeat_interval=recurrence["repeat_interval"],
            weekdays=recurrence["weekdays"],
            cron_expression=recurrence["cron_expression"],
            end_date=end_date,
            assigned_users=assigned_users,
            creator_id=creator_id
        )

        return task_data

    def _parse_datetime(self, datetime_str: str) -> datetime:
        """解析日期时间字符串"""
        try:
            # 尝试解析 YYYY-MM-DD HH:mm 格式
            dt = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M")
            # 添加时区信息
            return parse_datetime_with_tz(dt.isoformat())
        except:
            try:
                # 尝试解析 YYYY-MM-DD HH:mm:ss 格式
                dt = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
                return parse_datetime_with_tz(dt.isoformat())
            except:
                return None

    def _parse_date(self, date_str: str) -> datetime:
        """解析日期字符串"""
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            return parse_datetime_with_tz(dt.isoformat())
        except:
            return None

    def _parse_assigned_users(self, assigned_ding_ids_str) -> List[Dict]:
        """解析分配用户"""
        assigned_users = []

        # 处理空值
        if pd.isna(assigned_ding_ids_str):
            return assigned_users

        ding_ids_str = str(assigned_ding_ids_str).strip()
        if not ding_ids_str or ding_ids_str == "nan":
            return assigned_users

        # 分割钉钉ID（使用分号分隔）
        ding_ids = [did.strip() for did in ding_ids_str.split(";") if did.strip()]

        for ding_id in ding_ids:
            # 从数据库查询用户
            user = self.user_repo.find_by_ding_id(ding_id)
            if not user:
                raise ValueError(f"钉钉ID不存在: {ding_id}")

            assigned_users.append({
                "user_id": user["_id"],
                "name": user["name"],
                "ding_id": user["ding_id"]
            })

        return assigned_users

    def _parse_recurrence_rule(self, recurrence_rule_str, trigger_time: datetime) -> Dict[str, Optional[object]]:
        """
        解析重复规则，转换为后端存储所需字段

        支持的格式：
        - weekly:1;3;5  每周一、三、五（使用 1-7 表示周一到周日）
        - monthly:15    每月15号（当前仅支持单一日期，需与触发时间日期一致）
        - interval:3    每隔3天（转换为 daily + interval）

        返回字段：
            {
                "is_one_time": bool,
                "repeat_pattern": Optional[str],
                "repeat_interval": int,
                "weekdays": Optional[List[int]],  # 0-6，周一到周日
                "cron_expression": Optional[str]
            }
        """
        result: Dict[str, Optional[object]] = {
            "is_one_time": True,
            "repeat_pattern": None,
            "repeat_interval": 1,
            "weekdays": None,
            "cron_expression": None
        }

        # 处理空值
        if pd.isna(recurrence_rule_str):
            return result

        rule_str = str(recurrence_rule_str).strip()
        if not rule_str or rule_str == "nan":
            return result

        try:
            if ":" not in rule_str:
                raise ValueError(f"重复规则格式错误: {rule_str}")

            rule_type, rule_value = rule_str.split(":", 1)
            rule_type = rule_type.strip().lower()
            rule_value = rule_value.strip()

            if rule_type == "weekly":
                tokens = [token.strip() for token in rule_value.split(";") if token.strip()]
                if not tokens:
                    raise ValueError("请至少指定一个重复星期")

                normalized_days = set()
                for token in tokens:
                    day_num = int(token)
                    if day_num < 1 or day_num > 7:
                        raise ValueError("周几必须是1-7之间的数字")
                    mapped = 6 if day_num == 7 else day_num - 1
                    normalized_days.add(mapped)

                if not normalized_days:
                    raise ValueError("请至少指定一个有效的重复星期")

                result.update({
                    "is_one_time": False,
                    "repeat_pattern": "weekly",
                    "repeat_interval": 1,
                    "weekdays": sorted(normalized_days)
                })
                return result

            if rule_type == "monthly":
                tokens = [token.strip() for token in rule_value.split(";") if token.strip()]
                if not tokens:
                    raise ValueError("请提供每月重复的日期")
                if len(tokens) > 1:
                    raise ValueError("目前仅支持单个日期的每月重复")

                month_day = int(tokens[0])
                if month_day < 1 or month_day > 31:
                    raise ValueError("月份日期必须是1-31之间的数字")
                if trigger_time.day != month_day:
                    raise ValueError("每月重复日期需与触发时间的日期一致，请调整触发时间")

                result.update({
                    "is_one_time": False,
                    "repeat_pattern": "monthly",
                    "repeat_interval": 1
                })
                return result

            if rule_type == "interval":
                interval_days = int(rule_value)
                if interval_days < 1:
                    raise ValueError("间隔天数必须大于0")
                result.update({
                    "is_one_time": False,
                    "repeat_pattern": "daily",
                    "repeat_interval": interval_days
                })
                return result

            raise ValueError(f"不支持的重复类型: {rule_type}")

        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"重复规则解析失败: {str(e)}") from e

        return result
