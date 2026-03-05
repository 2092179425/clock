# 企业闹钟系统 2.0 - 后端部署指南

## 📋 系统概述

企业闹钟系统 2.0 是一个基于 FastAPI + APScheduler + MongoDB + Redis 的任务提醒系统。

### 核心功能

1. ✅ 多人任务分配 - 支持一个任务分配给多个用户
2. ✅ 四级优先级 - urgent/high/normal/low
3. ✅ 任务状态流 - pending → triggered → confirmed
4. ✅ 手动确认机制 - 触发后需人工确认才算完成
5. ✅ 逾期检测 - 自动判断触发后超时未确认的任务
6. ✅ WebSocket 实时推送 - 前端实时收到任务更新
7. ✅ 重复任务支持 - 日/周/月/年/自定义 Cron

## 🏗️ 架构设计

```
backend/
├── main.py                    # FastAPI 入口
├── config.py                  # 配置管理
├── requirements.txt           # 依赖清单
│
├── models/                    # 数据模型
│   ├── __init__.py
│   └── models.py
│
├── schemas/                   # Pydantic Schemas
│   ├── user_schema.py
│   ├── task_schema.py
│   └── common_schema.py
│
├── repositories/              # 数据访问层
│   ├── user_repository.py
│   ├── task_repository.py
│   └── notification_repository.py
│
├── services/                  # 业务逻辑层
│   ├── user_service.py
│   ├── task_service.py
│   └── scheduler_service.py    # 调度器核心逻辑
│
├── api/v1/                    # API 路由
│   ├── users.py
│   ├── tasks.py
│   ├── notifications.py
│   └── websocket.py
│
└── utils/                     # 工具函数
    ├── database.py            # MongoDB 连接
    ├── scheduler.py           # APScheduler 初始化
    └── time_utils.py          # 时间计算（保留原逻辑）
```

## 🚀 快速开始

### 1. 环境要求

- Python 3.10+
- MongoDB 4.4+
- Redis 6.0+ (可选，用于消息队列)

### 2. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 3. 配置环境变量

复制 `.env.example` 为 `.env` 并修改配置：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
# MongoDB配置
MONGODB_HOST=localhost
MONGODB_PORT=27017
MONGODB_DB=enterprise_clock

# Redis配置（可选）
REDIS_HOST=localhost
REDIS_PORT=6379

# 调度器配置
SCHEDULER_INTERVAL_MINUTES=4      # 扫描间隔（分钟）
OVERDUE_THRESHOLD_HOURS=2         # 逾期阈值（小时）
```

### 4. 启动服务

```bash
cd backend
python main.py
```

或使用 uvicorn：

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. 访问 API 文档

打开浏览器访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 📡 API 接口说明

### 用户管理

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/users` | 创建用户 |
| GET | `/api/v1/users` | 获取用户列表 |
| GET | `/api/v1/users/{user_id}` | 获取用户详情 |
| PUT | `/api/v1/users/{user_id}` | 更新用户 |
| DELETE | `/api/v1/users/{user_id}` | 删除用户 |
| GET | `/api/v1/users/search?keyword=xxx` | 搜索用户 |

### 任务管理

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/tasks` | 创建任务 |
| GET | `/api/v1/tasks` | 获取任务列表（支持筛选） |
| GET | `/api/v1/tasks/{task_id}` | 获取任务详情 |
| PUT | `/api/v1/tasks/{task_id}` | 更新任务 |
| DELETE | `/api/v1/tasks/{task_id}` | 删除任务 |
| PATCH | `/api/v1/tasks/{task_id}/priority` | 更新优先级 |
| POST | `/api/v1/tasks/{task_id}/confirm` | **手动确认任务**（核心功能） |
| DELETE | `/api/v1/tasks/completed/batch` | 批量删除已完成任务 |
| GET | `/api/v1/tasks/statistics` | 获取统计数据 |

### 通知历史

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/notifications` | 获取通知历史 |
| GET | `/api/v1/notifications/{task_id}` | 获取某任务的通知记录 |

### WebSocket

| 协议 | 路径 | 说明 |
|------|------|------|
| WS | `/api/v1/ws/tasks` | 实时任务推送 |

## 🔧 核心业务流程

### 任务生命周期

```
1. 创建任务（POST /tasks）
   ↓
2. 状态：pending（等待触发）
   ↓
3. 调度器扫描（每4分钟）
   ↓
4. 时间到达 → 状态：triggered（已触发，发送通知）
   ↓
5. 用户手动确认（POST /tasks/{id}/confirm）
   ↓
6. 一次性任务 → 状态：confirmed（完成）
   重复任务 → 计算下次时间 → 状态：pending
```

### 逾期判断逻辑

- 任务触发后（triggered），如果超过 2 小时（可配置）未确认
- 前端显示红色加粗 + 特殊图标
- 统计接口返回逾期数量

## 🎯 关键改进点

### 1. 状态管理重构

**原有逻辑**：
```
pending -> completed  (时间到自动完成)
```

**新逻辑**：
```
pending -> triggered -> confirmed  (必须手动确认)
```

### 2. 多人分配

```json
{
  "assigned_users": [
    {
      "user_id": "user1_id",
      "name": "张三",
      "ding_id": "ding_id_1"
    },
    {
      "user_id": "user2_id",
      "name": "李四",
      "ding_id": "ding_id_2"
    }
  ]
}
```

### 3. 调度器改造

- ✅ 从 Celery 改为 APScheduler（简化部署）
- ✅ 保留线程倒计时机制（精确触发）
- ✅ 保留 Redis 分布式锁（防重复）
- ✅ 任务触发后改为 triggered 状态

## 🐳 Docker 部署

### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### docker-compose.yml

```yaml
version: '3.8'

services:
  app:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - MONGODB_HOST=mongo
      - MONGODB_PORT=27017
      - REDIS_HOST=redis
      - REDIS_PORT=6379
    depends_on:
      - mongo
      - redis

  mongo:
    image: mongo:7
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

volumes:
  mongo_data:
  redis_data:
```

## 📊 监控与日志

### 健康检查

```bash
curl http://localhost:8000/health
```

返回：
```json
{
  "status": "healthy",
  "scheduler_running": true
}
```

### 查看日志

应用日志会输出到控制台，包括：
- 调度器执行记录
- 任务触发记录
- API 请求日志

## ⚠️ 注意事项

1. **时区问题**：所有时间统一使用 Asia/Shanghai 时区
2. **MongoDB 索引**：首次启动会自动创建索引
3. **Redis 可选**：如果没有 Redis，跳过消息队列功能，不影响核心调度
4. **单实例部署**：调度器只在一个实例运行，多实例需配置环境变量控制

## 🔗 与原有系统兼容

保留了原有的 `Redis` 和 `mongodb` 目录，可直接复用现有配置：

```python
# 保留原有导入方式
from Redis.redis_client import get_redis_client
from Redis.redis_config import get_redis_config
from mongodb.mongodb_client import get_mongo_client
from mongodb.mongo_config import get_mongo_config
```

## 📝 下一步：前端开发

后端已完成，接下来创建 Vue 3 前端应用，实现：
- 任务列表页面（颜色分级、筛选、排序）
- 任务创建/编辑表单
- 用户管理页面
- WebSocket 实时通知

---

**开发完成时间**：2025年10月（当前日期根据系统环境）
**技术栈**：FastAPI + APScheduler + MongoDB + Redis + WebSocket
