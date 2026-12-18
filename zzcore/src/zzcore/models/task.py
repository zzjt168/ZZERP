"""ZZCore models - 任务、资源、模型等数据模型。"""

from __future__ import annotations

import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """任务状态枚举。"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ResourceType(str, Enum):
    """资源类型枚举。"""
    CPU = "cpu"
    MEMORY = "memory"
    GPU = "gpu"
    MODEL = "model"
    TASK = "task"


class Task(BaseModel):
    """任务数据模型。"""
    task_id: str = Field(..., description="任务ID")
    task_type: str = Field(..., description="任务类型")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="任务状态")
    priority: int = Field(default=0, description="任务优先级")
    submitted_at: datetime.datetime = Field(default_factory=datetime.datetime.now, description="提交时间")
    started_at: Optional[datetime.datetime] = Field(default=None, description="开始时间")
    completed_at: Optional[datetime.datetime] = Field(default=None, description="完成时间")
    resource_usage: Optional[Dict[str, Any]] = Field(default=None, description="资源使用情况")
    result: Optional[Dict[str, Any]] = Field(default=None, description="任务结果")
    error: Optional[str] = Field(default=None, description="错误信息")


class Resource(BaseModel):
    """资源数据模型。"""
    resource_id: str = Field(..., description="资源ID")
    resource_type: ResourceType = Field(..., description="资源类型")
    name: str = Field(..., description="资源名称")
    total: float = Field(..., description="资源总量")
    available: float = Field(..., description="可用资源量")
    used: float = Field(..., description="已使用资源量")
    percent: float = Field(..., description="使用百分比")
    status: str = Field(default="available", description="资源状态")


class Model(BaseModel):
    """模型数据模型。"""
    model_id: str = Field(..., description="模型ID")
    model_name: str = Field(..., description="模型名称")
    model_path: str = Field(..., description="模型路径")
    memory_usage: int = Field(default=0, description="内存占用（字节）")
    status: str = Field(default="loaded", description="模型状态")
    inference_speed: Optional[float] = Field(default=None, description="推理速度（token/s）")
    cost_per_request: Optional[float] = Field(default=None, description="单次请求成本")


class TaskSubmission(BaseModel):
    """任务提交请求。"""
    task_type: str = Field(..., description="任务类型")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="任务参数")
    priority: int = Field(default=0, description="任务优先级")


class TaskResult(BaseModel):
    """任务结果响应。"""
    task_id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(..., description="任务状态")
    result: Optional[Dict[str, Any]] = Field(default=None, description="任务结果")
    error: Optional[str] = Field(default=None, description="错误信息")
    resource_usage: Optional[Dict[str, Any]] = Field(default=None, description="资源使用情况")
