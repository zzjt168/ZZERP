#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZMarketing Models
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

# 内容模型
class ContentModel(BaseModel):
    content_id: str
    product_id: str
    platform: str
    content_type: str
    text: str
    images: List[str]
    videos: List[str]
    created_at: datetime
    status: str

# 发布模型
class PostModel(BaseModel):
    post_id: str
    content_id: str
    platforms: List[str]
    schedule_time: datetime
    status: str
    created_at: datetime
    updated_at: datetime

# 询盘模型
class InquiryModel(BaseModel):
    inquiry_id: str
    post_id: str
    platform: str
    user_id: str
    user_name: str
    message: str
    customer_id: Optional[str]
    converted: bool
    created_at: datetime
