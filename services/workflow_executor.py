# Workflow executor service.
# 负责执行 workflow 类型任务：
# 1. 将任务消息推送到 Redis 队列（Celery 兼容格式）
# 2. 监听执行结果
# 3. 返回格式化后的执行结果

import json
import base64
import asyncio
import logging
from uuid import uuid4
from typing import Optional, Dict, Any
from datetime import datetime
from redis import Redis

from config import settings

logger = logging.getLogger(__name__)


class WorkflowExecutor:
    """Execute workflow tasks by interacting with Redis broker/result backends."""

    def __init__(self) -> None:
        # Redis broker (db 0) 用于推送 Celery 消息，需保持 bytes 响应
        self.redis_broker = Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD,
            db=0,
            decode_responses=False
        )

        # Redis result backend (db 1) 保存任务执行结果，直接读取字符串
        self.redis_result = Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD,
            db=1,
            decode_responses=True
        )

        logger.info("WorkflowExecutor initialized")

    @staticmethod
    def _normalize_queue_name(queue_name: str) -> str:
        """移除 Redis 前缀，得到 Celery 队列名称。"""
        if not queue_name:
            return "celery"
        return queue_name.split(":", 1)[1] if queue_name.startswith("celery_broker:") else queue_name

    @staticmethod
    def _normalize_broker_queue(queue_name: str) -> str:
        """确保 Redis 队列名称带上 celery_broker 前缀。"""
        if not queue_name:
            return "celery_broker:celery"
        return queue_name if queue_name.startswith("celery_broker:") else f"celery_broker:{queue_name}"

    def create_celery_task(
        self,
        task_id: str,
        message: str,
        celery_app: str,
        celery_task: str,
        queue_name: str,
        user_id: Optional[str] = None
    ) -> str:
        """Build a Celery-compatible task payload encoded for Redis."""
        task_args = [message, user_id] if user_id else [message]

        task_path = celery_task if not celery_app else f"{celery_app}.{celery_task}"
        routing_key = self._normalize_queue_name(queue_name)

        body_bytes = json.dumps([
            task_args,
            {},
            {
                "callbacks": None,
                "errbacks": None,
                "chain": None,
                "chord": None
            }
        ]).encode("utf-8")

        task_message = {
            "body": base64.b64encode(body_bytes).decode("utf-8"),
            "content-encoding": "utf-8",
            "content-type": "application/json",
            "headers": {
                "lang": "py",
                "task": task_path,
                "id": task_id,
                "shadow": None,
                "eta": None,
                "expires": None,
                "group": None,
                "group_index": None,
                "retries": 0,
                "timelimit": [None, None],
                "root_id": task_id,
                "parent_id": None,
                "argsrepr": json.dumps(task_args),
                "kwargsrepr": "{}",
                "origin": "workflow-executor",
                "ignore_result": False,
                "replaced_task_nesting": 0,
                "stamped_headers": None,
                "stamps": {}
            },
            "properties": {
                "correlation_id": task_id,
                "reply_to": str(uuid4()),
                "delivery_mode": 2,
                "delivery_info": {
                    "exchange": "",
                    "routing_key": routing_key
                },
                "priority": 0,
                "body_encoding": "base64",
                "delivery_tag": str(uuid4())
            }
        }

        return json.dumps(task_message)

    async def send_task_to_queue(
        self,
        task_id: str,
        message: str,
        broker_queue: str,
        celery_queue: str,
        celery_app: str,
        celery_task: str,
        user_id: Optional[str] = None
    ) -> bool:
        """Push the serialized task into the Redis broker queue."""
        try:
            normalized_queue = self._normalize_queue_name(celery_queue or broker_queue)
            broker_queue_name = self._normalize_broker_queue(broker_queue or celery_queue)

            task_message = self.create_celery_task(
                task_id=task_id,
                message=message,
                celery_app=celery_app,
                celery_task=celery_task,
                queue_name=normalized_queue,
                user_id=user_id,
            )

            self.redis_broker.lpush(broker_queue_name, task_message)
            logger.info("Task %s sent to queue %s", task_id, broker_queue_name)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to send task %s to queue: %s", task_id, exc)
            return False

    async def listen_for_result(
        self,
        task_id: str,
        timeout: int = 3600
    ) -> Optional[Dict[str, Any]]:
        """Poll Redis result backend until the task result is available or timed out."""
        result_key = f"celery_backend:celery-task-meta-{task_id}"
        start_time = datetime.now()
        logger.info("Listening for result of task %s...", task_id)

        while True:
            elapsed = (datetime.now() - start_time).total_seconds()
            if elapsed > timeout:
                logger.warning("Task %s result listening timeout", task_id)
                return None

            try:
                result_str = self.redis_result.get(result_key)
                if result_str:
                    logger.info("Task %s result received", task_id)
                    return json.loads(result_str)
            except Exception as exc:  # noqa: BLE001
                logger.error("Error listening for task %s result: %s", task_id, exc)
                return None

            await asyncio.sleep(1)

    def format_result_message(self, result: Dict[str, Any]) -> str:
        try:
            status = result.get('status', 'UNKNOWN')
            payload = result.get('result', {}) or {}
            if status == 'SUCCESS':
                if isinstance(payload, dict):
                    err = payload.get('error')
                    ok = payload.get('ok')
                    msg = payload.get('message', '')
                    if err or (isinstance(ok, bool) and not ok):
                        emsg = err or msg or '未知错误'
                        return f"[执行失败]\n\n错误信息: {emsg}"
                    formatted = f"[执行成功]\n\n{msg}"
                    ts = payload.get('timestamp')
                    if ts:
                        try:
                            from datetime import datetime as _dt
                            timestamp = _dt.fromtimestamp(ts)
                            formatted += f"\n\n执行时间: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
                        except Exception:
                            pass
                    return formatted
                return f"[执行成功]\n\n{payload}"
            if status == 'FAILURE':
                return f"[执行失败]\n\n错误信息: {json.dumps(payload, ensure_ascii=False)}"
            return f"[未知状态: {status}]\n\n{json.dumps(result, ensure_ascii=False, indent=2)}"
        except Exception as exc:
            logger.error("Error formatting result: %s", exc)
            return f"[结果格式化失败]\n\n原始数据:\n{json.dumps(result, ensure_ascii=False, indent=2)}"

    async def execute_workflow_task(
        self,
        task_id: str,
        task_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Send the task to the queue and wait for completion."""
        try:
            message = task_data.get('message')
            broker_queue = task_data.get('broker_queue') or task_data.get('target_queue')
            celery_queue = task_data.get('celery_queue') or broker_queue
            celery_app = task_data.get('celery_app') or "celery_app_linux"
            celery_task = task_data.get('celery_task') or "claude_code_agent_1"
            user_id = task_data.get('user_id')

            if not message or not broker_queue:
                return {
                    'success': False,
                    'error': 'Missing required fields: message or target_queue'
                }

            celery_task_id = str(uuid4())
            send_success = await self.send_task_to_queue(
                task_id=celery_task_id,
                message=message,
                broker_queue=broker_queue,
                celery_queue=celery_queue,
                celery_app=celery_app,
                celery_task=celery_task,
                user_id=user_id
            )

            if not send_success:
                return {
                    'success': False,
                    'error': 'Failed to send task to queue'
                }

            result = await self.listen_for_result(celery_task_id)
            if not result:
                return {
                    'success': False,
                    'celery_task_id': celery_task_id,
                    'error': 'Task execution timeout or failed'
                }

            formatted_result = self.format_result_message(result)
            status = (result or {}).get('status')
            payload = (result or {}).get('result')
            is_failure = False
            if status == 'FAILURE':
                is_failure = True
            elif status == 'SUCCESS':
                if isinstance(payload, dict):
                    if payload.get('error') or (isinstance(payload.get('ok'), bool) and not payload.get('ok')):
                        is_failure = True
            return {
                'success': not is_failure,
                'celery_task_id': celery_task_id,
                'result': formatted_result,
                'raw_result': result
            }
        except Exception as exc:  # noqa: BLE001
            logger.error("Error executing workflow task %s: %s", task_id, exc)
            return {
                'success': False,
                'error': str(exc)
            }

    def close(self) -> None:
        """Close Redis connections."""
        try:
            self.redis_broker.close()
            self.redis_result.close()
            logger.info("WorkflowExecutor connections closed")
        except Exception as exc:  # noqa: BLE001
            logger.error("Error closing connections: %s", exc)


workflow_executor = WorkflowExecutor()
