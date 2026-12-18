#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZMarketing Models
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime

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
