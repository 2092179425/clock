"""
APScheduler 调度器初始化
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger
from config import settings
import logging

logger = logging.getLogger(__name__)


scheduler_instance: BackgroundScheduler | None = None

def init_scheduler() -> BackgroundScheduler:
    """初始化调度器"""
    from services.scheduler_service import seek_clock_task

    scheduler = BackgroundScheduler(timezone=settings.TIMEZONE)

    # 添加定时任务 - 每4分钟扫描一次即将触发的任务
    scheduler.add_job(
        func=seek_clock_task,
        trigger=IntervalTrigger(minutes=settings.SCHEDULER_INTERVAL_MINUTES),
        id='seek_clock_task',
        name='扫描即将触发的任务',
        replace_existing=True,
        max_instances=1,  # 防止并发执行
        coalesce=True,  # 合并错过的执行
        misfire_grace_time=60  # 容错时间60秒
    )

    logger.info(f"调度器初始化完成，扫描间隔: {settings.SCHEDULER_INTERVAL_MINUTES} 分钟")

    global scheduler_instance
    scheduler_instance = scheduler
    return scheduler

def get_scheduler() -> BackgroundScheduler | None:
    return scheduler_instance
