"""
用户 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from schemas.user_schema import UserCreate, UserUpdate
from schemas.common_schema import ResponseModel
from services.user_service import UserService


router = APIRouter(prefix="/users")
user_service = UserService()


@router.post("", response_model=ResponseModel)
async def create_user(user_data: UserCreate):
    """创建用户"""
    try:
        result = user_service.create_user(user_data)
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建用户失败: {str(e)}")


@router.get("", response_model=ResponseModel)
async def get_users(
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=1000),
    is_active: bool = Query(None)
):
    """获取用户列表（支持 page/limit）"""
    try:
        skip = (page - 1) * limit
        result = user_service.get_all_users(skip, limit, is_active)
        result["page"] = page
        result["limit"] = limit
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取用户列表失败: {str(e)}")


@router.get("/search", response_model=ResponseModel)
async def search_users(
    keyword: str = Query(..., min_length=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000)
):
    """搜索用户"""
    try:
        result = user_service.search_users(keyword, skip, limit)
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索用户失败: {str(e)}")


@router.get("/{user_id}", response_model=ResponseModel)
async def get_user(user_id: str):
    """获取用户详情"""
    try:
        user = user_service.get_user(user_id)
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
        result = user_service.update_user(user_id, update_data)
        return ResponseModel(data=result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新用户失败: {str(e)}")


@router.delete("/{user_id}", response_model=ResponseModel)
async def delete_user(user_id: str):
    """删除用户"""
    try:
        result = user_service.delete_user(user_id)
        return ResponseModel(data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除用户失败: {str(e)}")
