"""
FastAPI 应用入口 - Mock 版本（不依赖 MongoDB）
用于前端开发和测试
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.v1 import users_mock, tasks_mock, websocket
from schemas.common_schema import ResponseModel

# 创建 FastAPI 应用
app = FastAPI(
    title="企业闹钟系统 2.0 - Mock",
    version="2.0.0",
    description="企业任务提醒系统 - Mock 版本（使用内存数据，不依赖 MongoDB）"
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(users_mock.router, prefix="/api/v1", tags=["用户管理"])
app.include_router(tasks_mock.router, prefix="/api/v1", tags=["任务管理"])
app.include_router(websocket.router, prefix="/api/v1", tags=["WebSocket"])


@app.get("/")
async def root():
    """根路径"""
    return {
        "app": "企业闹钟系统 2.0",
        "version": "2.0.0-mock",
        "status": "running",
        "note": "使用内存数据，不依赖 MongoDB"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    from mock_data import users_db, tasks_db
    return {
        "status": "healthy",
        "mode": "mock",
        "users_count": len(users_db),
        "tasks_count": len(tasks_db)
    }


if __name__ == "__main__":
    import uvicorn
    print("[INFO] 启动 Mock 服务器（不依赖 MongoDB）")
    print("[INFO] 前端地址: http://localhost:5173")
    print("[INFO] 后端地址: http://localhost:8000")
    print("[INFO] API 文档: http://localhost:8000/docs")
    uvicorn.run(
        "main_mock:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
