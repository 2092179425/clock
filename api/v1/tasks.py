"""
任务 API 路由
"""
from fastapi import APIRouter, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
from pathlib import Path

from schemas.task_schema import (
    TaskCreate, TaskUpdate, TaskPriorityUpdate, TaskConfirm,
    TaskListQuery, TaskListResponse
)
from schemas.common_schema import ResponseModel
from models.models import TaskPriority, TaskStatus, TaskType, WorkflowStatus
from services.task_service import TaskService
from services.task_import_service import TaskImportService
from repositories.task_repository import TaskRepository
from services.workflow_scheduler import workflow_scheduler
from api.v1.websocket import notify_task_confirmed

router = APIRouter(prefix="/tasks")

# Services
task_service = TaskService()
import_service = TaskImportService()


# ==== 数据模型 ====
class WorkflowUpdateRequest(BaseModel):
    """工作流状态更新请求"""
    workflow_status: WorkflowStatus
    workflow_task_id: Optional[str] = None
    workflow_result: Optional[str] = None
    workflow_error: Optional[str] = None


class WorkflowNotifyTimeUpdate(BaseModel):
    """更新工作流结果提醒时间"""
    result_notify_time: str


# ==== 任务基础 CRUD ====
@router.post("", response_model=ResponseModel)
async def create_task(task_data: TaskCreate):
    """创建任务"""
    try:
        result = task_service.create_task(task_data)
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


@router.get("", response_model=ResponseModel)
async def get_tasks(
    days: Optional[int] = Query(None, description="显示几天内的任务"),
    priority: Optional[TaskPriority] = Query(None, description="优先级筛选"),
    status: Optional[TaskStatus] = Query(None, description="状态筛选"),
    task_type: Optional[TaskType] = Query(None, description="任务类型筛选"),
    assigned_user: Optional[str] = Query(None, description="按人员筛选"),
    creator_id: Optional[str] = Query(None, description="创建者筛选"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量")
):
    """获取任务列表"""
    try:
        query = TaskListQuery(
            days=days,
            priority=priority,
            status=status,
            task_type=task_type,
            assigned_user=assigned_user,
            creator_id=creator_id,
            search=search,
            page=page,
            limit=limit
        )
        tasks, total, has_more = task_service.get_tasks(query)
        return ResponseModel(data={
            "tasks": tasks,
            "total": total,
            "page": page,
            "limit": limit,
            "has_more": has_more
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取任务列表失败: {str(e)}")


@router.get("/statistics", response_model=ResponseModel)
async def get_statistics():
    """获取统计数据"""
    try:
        stats = task_service.get_statistics()
        return ResponseModel(data=stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")


@router.get("/{task_id}", response_model=ResponseModel)
async def get_task(task_id: str):
    """获取任务详情"""
    try:
        task = task_service.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        return ResponseModel(data=task)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取任务详情失败: {str(e)}")


@router.put("/{task_id}", response_model=ResponseModel)
async def update_task(task_id: str, update_data: TaskUpdate):
    """更新任务"""
    try:
        result = task_service.update_task(task_id, update_data)
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新任务失败: {str(e)}")


@router.patch("/{task_id}/priority", response_model=ResponseModel)
async def update_priority(task_id: str, priority_data: TaskPriorityUpdate):
    """更新任务优先级"""
    try:
        result = task_service.update_priority(task_id, priority_data.priority)
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新优先级失败: {str(e)}")


@router.post("/{task_id}/confirm", response_model=ResponseModel)
async def confirm_task(task_id: str, confirm_data: TaskConfirm):
    """手动确认任务完成"""
    try:
        result = task_service.confirm_task(task_id, confirm_data.confirmed_by)
        # 广播 WebSocket 通知
        repo = TaskRepository()
        task = repo.find_by_id(task_id)
        if task:
            await notify_task_confirmed(task)
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"确认任务失败: {str(e)}")


@router.delete("/{task_id}", response_model=ResponseModel)
async def delete_task(task_id: str):
    """删除任务"""
    try:
        result = task_service.delete_task(task_id)
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除任务失败: {str(e)}")


@router.delete("/completed/batch", response_model=ResponseModel)
async def delete_completed_tasks(creator_id: Optional[str] = Query(None)):
    """批量删除已完成任务"""
    try:
        result = task_service.delete_completed_tasks(creator_id)
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量删除失败: {str(e)}")


# ==== 导入/导出 ====
@router.post("/import", response_model=ResponseModel)
async def import_tasks(
    file: UploadFile = File(...),
    creator_id: str = Query("system_import", description="创建者ID")
):
    """批量导入任务（支持 CSV 和 Excel 文件）"""
    try:
        filename = file.filename.lower()
        if not (filename.endswith('.csv') or filename.endswith('.xlsx') or filename.endswith('.xls')):
            raise HTTPException(status_code=400, detail="只支持 CSV 或 Excel 文件")

        content = await file.read()
        result = import_service.import_tasks_from_file(content, file.filename, creator_id)
        return ResponseModel(data=result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导入任务失败: {str(e)}")


@router.get("/template/download")
async def download_template():
    """下载任务导入模板"""
    try:
        template_path = Path(__file__).resolve().parents[1] / 'templates' / 'task_import_template.csv'
        if not template_path.exists():
            raise HTTPException(status_code=404, detail='模板文件不存在')
        return FileResponse(
            path=str(template_path),
            filename='任务导入模板.csv',
            media_type='text/csv',
            headers={
                'Content-Disposition': "attachment; filename*=UTF-8''%E4%BB%BB%E5%8A%A1%E5%AF%BC%E5%85%A5%E6%A8%A1%E6%9D%BF.csv"
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'下载模板失败: {str(e)}')


# ==== 执行流相关 ====
@router.patch("/{task_id}/workflow", response_model=ResponseModel)
async def update_workflow_status(task_id: str, update_data: WorkflowUpdateRequest):
    """更新工作流状态和结果"""
    try:
        result = task_service.update_workflow_result(
            task_id=task_id,
            workflow_status=update_data.workflow_status,
            workflow_task_id=update_data.workflow_task_id,
            workflow_result=update_data.workflow_result,
            workflow_error=update_data.workflow_error
        )
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新工作流状态失败: {str(e)}")


@router.get('/{task_id}/workflow-result', response_model=ResponseModel)
async def get_workflow_result(task_id: str):
    """获取执行流任务结果/状态"""
    try:
        repo = TaskRepository()
        task = repo.find_by_id(task_id)
        if not task:
            raise HTTPException(status_code=404, detail='任务不存在')
        wf = (task.get('workflow_config') or {})
        data = {
            'workflow_status': wf.get('workflow_status'),
            'workflow_task_id': wf.get('workflow_task_id'),
            'workflow_result': wf.get('workflow_result'),
            'workflow_error': wf.get('workflow_error'),
            'executed_at': wf.get('executed_at'),
        }
        return ResponseModel(data=data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'获取执行流结果失败: {str(e)}')


@router.post('/{task_id}/trigger-workflow', response_model=ResponseModel)
async def trigger_workflow(task_id: str):
    """手动触发执行流任务"""
    try:
        repo = TaskRepository()
        task = repo.find_by_id(task_id)
        if not task:
            raise HTTPException(status_code=404, detail='任务不存在')
        if task.get('task_type') != 'workflow':
            raise HTTPException(status_code=400, detail='非执行流任务')
        success = await workflow_scheduler.execute_workflow_task(task)
        return ResponseModel(data={'status': 'success' if success else 'error'})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'触发执行流失败: {str(e)}')


@router.post('/{task_id}/retry-workflow', response_model=ResponseModel)
async def retry_workflow(task_id: str):
    """重试执行失败的工作流任务"""
    try:
        repo = TaskRepository()
        task = repo.find_by_id(task_id)
        if not task:
            raise HTTPException(status_code=404, detail='任务不存在')
        if task.get('task_type') != 'workflow':
            raise HTTPException(status_code=400, detail='非执行流任务')
        success = await workflow_scheduler.execute_workflow_task(task)
        return ResponseModel(data={'status': 'success' if success else 'error'})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'重试执行流失败: {str(e)}')


@router.patch('/{task_id}/workflow-notify-time', response_model=ResponseModel)
async def update_workflow_notify_time(task_id: str, body: WorkflowNotifyTimeUpdate):
    try:
        repo = TaskRepository()
        task = repo.find_by_id(task_id)
        if not task:
            raise HTTPException(status_code=404, detail='任务不存在')
        from utils.time_utils import get_shanghai_now
        from datetime import datetime, timedelta
        tzinfo = get_shanghai_now().tzinfo
        trig_val = task.get('trigger_time')
        trig_dt = trig_val if isinstance(trig_val, datetime) else datetime.fromisoformat(str(trig_val).replace('Z', '+00:00'))
        if trig_dt.tzinfo is None:
            trig_dt = trig_dt.replace(tzinfo=tzinfo)
        notify_dt = datetime.fromisoformat(body.result_notify_time.replace('Z', '+00:00'))
        if notify_dt.tzinfo is None:
            notify_dt = notify_dt.replace(tzinfo=tzinfo)
        delta = notify_dt - trig_dt
        if delta.total_seconds() <= 0:
            delta = timedelta(minutes=1)
        new_notify = trig_dt + delta
        success = repo.update(task_id, {
            'workflow_config.result_notify_time': new_notify.replace(tzinfo=None),
            'workflow_config.notify_offset_minutes': max(1, int(delta.total_seconds() // 60))
        })
        return ResponseModel(data={'status': 'success' if success else 'error'})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'更新提醒时间失败: {str(e)}')
