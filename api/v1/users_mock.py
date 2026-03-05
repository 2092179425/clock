"""
用户 API 路由 - Mock 版本（不依赖 MongoDB）
"""
from fastapi import APIRouter, HTTPException, Query
from schemas.common_schema import ResponseModel
from mock_data import mock_user_repo
from typing import Optional
from pydantic import BaseModel

router = APIRouter(prefix="/users")


class UserCreate(BaseModel):
    name: str
    ding_id: str
    telephone: str


class UserUpdate(BaseModel):
    name: Optional[str] = None
    ding_id: Optional[str] = None
    telephone: Optional[str] = None


@router.post("", response_model=ResponseModel)
async def create_user(user_data: UserCreate):
    """创建用户"""
    try:
        result = mock_user_repo.create(user_data.model_dump())
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建用户失败: {str(e)}")


@router.get("", response_model=ResponseModel)
async def get_users(
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=1000)
):
    """获取用户列表"""
    try:
        skip = (page - 1) * limit
        users = mock_user_repo.find_all(skip, limit)
        total = mock_user_repo.count()
        return ResponseModel(data={"users": users, "total": total})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取用户列表失败: {str(e)}")


@router.get("/search", response_model=ResponseModel)
async def search_users(keyword: str = Query(..., min_length=1)):
    """搜索用户"""
    try:
        users = mock_user_repo.search(keyword)
        return ResponseModel(data={"users": users, "total": len(users)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索用户失败: {str(e)}")


@router.get("/{user_id}", response_model=ResponseModel)
async def get_user(user_id: str):
    """获取用户详情"""
    try:
        user = mock_user_repo.find_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="用户不存在")
        return ResponseModel(data=user)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取用户详情失败: {str(e)}")


@router.put("/{user_id}", response_model=ResponseModel)
async def update_user(user_id: str, update_data: UserUpdate):
    """更新用户"""
    try:
        result = mock_user_repo.update(user_id, update_data.model_dump(exclude_none=True))
        if not result:
            raise HTTPException(status_code=404, detail="用户不存在")
        return ResponseModel(data=result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新用户失败: {str(e)}")


@router.delete("/{user_id}", response_model=ResponseModel)
async def delete_user(user_id: str):
    """删除用户"""
    try:
        success = mock_user_repo.delete(user_id)
        if not success:
            raise HTTPException(status_code=404, detail="用户不存在")
        return ResponseModel(data={"message": "用户已删除", "user_id": user_id})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除用户失败: {str(e)}")
