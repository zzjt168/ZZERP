#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZMarketing Models
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

# 发布模型
class PostModel(BaseModel):
    post_id: str
    content_id: str
    platforms: List[str]
    schedule_time: datetime
    status: str
    created_at: datetime
    updated_at: datetime
