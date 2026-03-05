"""
时间工具函数（保留原有逻辑）
"""
import calendar
from datetime import datetime, timedelta
from typing import Iterable, Optional, Union

import pytz

from config import settings

SHANGHAI_TZ = pytz.timezone(settings.TIMEZONE)


def _to_shanghai_datetime(value: Union[str, datetime]) -> datetime:
    """将传入的时间统一转换为上海时区的 aware datetime。"""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return SHANGHAI_TZ.localize(value)
        return value.astimezone(SHANGHAI_TZ)

    if 'T' in value and '+' not in value and 'Z' not in value:
        dt = datetime.fromisoformat(value)
        return SHANGHAI_TZ.localize(dt)

    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        return SHANGHAI_TZ.localize(dt)
    return dt.astimezone(SHANGHAI_TZ)


def _safe_repeat_interval(interval: Optional[int]) -> int:
    """保证重复间隔为正整数，默认值为 1。"""
    try:
        interval_int = int(interval or 1)
    except (TypeError, ValueError):
        return 1
    return max(interval_int, 1)


def _week_start(day: datetime) -> datetime:
    """获取给定日期所在周（周一为首）00:00 的 datetime，用于比较周间隔。"""
    return day - timedelta(days=day.weekday(), hours=day.hour, minutes=day.minute, seconds=day.second, microseconds=day.microsecond)


def _next_weekly_trigger(current: datetime, repeat_interval: int, weekdays: Optional[Iterable[int]]) -> datetime:
    """计算周重复任务的下一次触发时间。"""
    if not weekdays:
        return current + timedelta(weeks=repeat_interval)

    normalized = sorted({int(day) % 7 for day in weekdays if isinstance(day, (int, str)) and str(day).lstrip('-').isdigit()})
    if not normalized:
        return current + timedelta(weeks=repeat_interval)

    current_week_start = _week_start(current)
    max_iterations = max(7 * repeat_interval * max(len(normalized), 1), 14)
    for offset in range(1, max_iterations + 1):
        candidate = current + timedelta(days=offset)
        if candidate.weekday() not in normalized:
            continue

        candidate_week_start = _week_start(candidate)
        weeks_elapsed = int((candidate_week_start - current_week_start).days / 7)

        if weeks_elapsed == 0:
            if candidate > current:
                return candidate
            continue

        if weeks_elapsed % repeat_interval == 0:
            return candidate

    # 理论上不会走到这里，兜底返回周期跳转结果
    return current + timedelta(weeks=repeat_interval)


def _add_months(current: datetime, repeat_interval: int) -> datetime:
    """安全地增加月份，避免 28/29/30/31 边界问题。"""
    month_index = (current.month - 1) + repeat_interval
    target_year = current.year + month_index // 12
    target_month = (month_index % 12) + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    target_day = min(current.day, last_day)
    return current.replace(year=target_year, month=target_month, day=target_day)


def _add_years(current: datetime, repeat_interval: int) -> datetime:
    """安全地增加年份，处理闰年的日期回退。"""
    target_year = current.year + repeat_interval
    try:
        return current.replace(year=target_year)
    except ValueError:
        last_day = calendar.monthrange(target_year, current.month)[1]
        return current.replace(year=target_year, day=last_day)


def calculate_next_trigger_time(task: dict) -> Optional[datetime]:
    """
    计算重复性任务的下次触发时间（上海时区）

    Args:
        task: 任务数据，包含重复模式信息

    Returns:
        datetime: 下一次触发时间（上海时区），如果无法计算则返回 None
    """
    if task.get('is_one_time', True):
        return None

    try:
        current_trigger = _to_shanghai_datetime(task['trigger_time'])
        repeat_pattern = task.get('repeat_pattern')
        if repeat_pattern and hasattr(repeat_pattern, "value"):
            repeat_pattern = repeat_pattern.value
        repeat_pattern = (repeat_pattern or '').lower()
        repeat_interval = _safe_repeat_interval(task.get('repeat_interval', 1))

        if repeat_pattern == 'daily':
            next_trigger = current_trigger + timedelta(days=repeat_interval)
        elif repeat_pattern == 'weekly':
            next_trigger = _next_weekly_trigger(current_trigger, repeat_interval, task.get('weekdays'))
        elif repeat_pattern == 'monthly':
            next_trigger = _add_months(current_trigger, repeat_interval)
        elif repeat_pattern == 'yearly':
            next_trigger = _add_years(current_trigger, repeat_interval)
        elif repeat_pattern == 'custom':
            cron_expression = task.get('cron_expression')
            if not cron_expression:
                return None

            try:
                from croniter import croniter
                cron = croniter(cron_expression, current_trigger)
                next_trigger_dt = cron.get_next(datetime)
                next_trigger = _to_shanghai_datetime(next_trigger_dt)
            except Exception as e:
                print(f"[ERROR] croniter 计算失败: {str(e)}")
                return None
        else:
            return None

        end_date = task.get('end_date')
        if end_date:
            end_datetime = _to_shanghai_datetime(end_date)
            if next_trigger > end_datetime:
                return None

        return next_trigger

    except Exception as e:
        print(f"[ERROR] 计算下次触发时间失败: {str(e)}")
        return None


def is_overdue(triggered_at: datetime, threshold_hours: int = None, need_confirmation: bool = True) -> bool:
    """
    判断任务是否逾期

    Args:
        triggered_at: 触发时间
        threshold_hours: 逾期阈值（小时），默认使用配置
        need_confirmation: 是否需要手动确认，默认为True

    Returns:
        bool: 是否逾期
    """
    if not triggered_at:
        return False

    # 如果任务不需要手动确认，则不算逾期
    if not need_confirmation:
        return False

    threshold = threshold_hours or settings.OVERDUE_THRESHOLD_HOURS
    now = datetime.now(SHANGHAI_TZ)

    if isinstance(triggered_at, str):
        triggered_at = datetime.fromisoformat(triggered_at.replace('Z', '+00:00'))

    if triggered_at.tzinfo is None:
        triggered_at = SHANGHAI_TZ.localize(triggered_at)
    else:
        triggered_at = triggered_at.astimezone(SHANGHAI_TZ)

    elapsed_hours = (now - triggered_at).total_seconds() / 3600
    return elapsed_hours > threshold


def get_shanghai_now() -> datetime:
    """获取上海时区当前时间"""
    return datetime.now(SHANGHAI_TZ)


def parse_datetime_with_tz(datetime_str: str) -> datetime:
    """
    解析日期时间字符串并添加上海时区信息

    Args:
        datetime_str: 日期时间字符串（ISO格式）

    Returns:
        datetime: 带有上海时区信息的datetime对象
    """
    if isinstance(datetime_str, datetime):
        if datetime_str.tzinfo is None:
            return SHANGHAI_TZ.localize(datetime_str)
        return datetime_str.astimezone(SHANGHAI_TZ)

    # 解析字符串
    dt = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))

    # 添加时区信息
    if dt.tzinfo is None:
        return SHANGHAI_TZ.localize(dt)
    return dt.astimezone(SHANGHAI_TZ)
