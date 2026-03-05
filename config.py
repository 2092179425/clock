"""
应用配置管理
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """应用配置"""

    # 应用配置
    APP_NAME: str = "企业闹钟系统"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True

    # API配置
    API_V1_PREFIX: str = "/api/v1"

    # MongoDB配置（使用 reminder_app.py 中的配置）
    MONGODB_HOST: str = "192.168.1.185"
    MONGODB_PORT: int = 27017
    MONGODB_USER: Optional[str] = None
    MONGODB_PASSWORD: Optional[str] = None
    MONGODB_DB: str = "clock"  # 使用与 reminder_app 相同的数据库名

    # Redis配置（使用 reminder_app.py 中的配置）
    REDIS_HOST: str = "121.43.52.160"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = "z!7l@w5C#s3K^e8M"
    REDIS_DB: int = 5  # 使用 db 5

    # 时区配置
    TIMEZONE: str = "Asia/Shanghai"

    # 调度器配置
    SCHEDULER_INTERVAL_MINUTES: int = 4  # 扫描间隔
    OVERDUE_THRESHOLD_HOURS: float = 0.02  # 逾期阈值（小时）- 约1分钟，用于测试

    # CORS配置
    CORS_ORIGINS: list = ["http://localhost:5173", "http://localhost:3000"]

    # WebSocket配置
    WS_HEARTBEAT_INTERVAL: int = 30  # 心跳间隔（秒）

    DINGTALK_WEBHOOK: Optional[str] = None
    DINGTALK_SECRET: Optional[str] = None

    NOTIFY_QUEUE_NAME: str = "clock_tasks"
    NOTIFY_REDIS_DB: int = 5

    class Config:
        env_file = ".env"
        case_sensitive = True


# 创建全局配置实例
settings = Settings()
