"""
Holds global application state shared across threads.
"""
import asyncio
from typing import Optional

# FastAPI 主事件循环（用于线程内投递协程）
event_loop: Optional[asyncio.AbstractEventLoop] = None
