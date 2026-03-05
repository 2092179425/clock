#!/usr/bin/env python3
"""
测试队列API是否正常工作
"""
import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """测试模块导入"""
    try:
        print("测试导入队列模型...")
        from models.models import QueueModel, QueueStatus
        print("✓ 队列模型导入成功")

        print("测试导入队列Schema...")
        from schemas.queue_schema import QueueCreate, QueueResponse
        print("✓ 队列Schema导入成功")

        print("测试导入队列Repository...")
        from repositories.queue_repository import queue_repository
        print("✓ 队列Repository导入成功")

        print("测试导入队列Service...")
        from services.queue_service import queue_service
        print("✓ 队列Service导入成功")

        print("测试导入队列API...")
        from api.v1.queues import router
        print("✓ 队列API导入成功")

        return True
    except Exception as e:
        print(f"✗ 导入失败: {e}")
        return False

def test_basic_functionality():
    """测试基本功能"""
    try:
        from schemas.queue_schema import QueueCreate
        from services.queue_service import queue_service

        print("测试创建队列Schema...")
        queue_data = QueueCreate(
            name="test_queue",
            label="测试队列",
            description="这是一个测试队列",
            priority=5
        )
        print(f"✓ 队列Schema创建成功: {queue_data.label}")

        return True
    except Exception as e:
        print(f"✗ 基本功能测试失败: {e}")
        return False

if __name__ == "__main__":
    print("开始测试队列模块...")
    print("=" * 50)

    if test_imports():
        print("\n导入测试通过!")
        if test_basic_functionality():
            print("基本功能测试通过!")
            print("\n✅ 所有测试通过，队列模块应该可以正常工作。")
        else:
            print("\n❌ 基本功能测试失败。")
    else:
        print("\n❌ 导入测试失败，请检查模块依赖。")