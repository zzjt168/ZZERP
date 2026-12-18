#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZMarketing Utils
"""

import jwt
from datetime import datetime, timedelta
from typing import Optional

# JWT 密钥（从 ERP 配置读取）
JWT_SECRET = "your-secret-key-here"
JWT_ALGORITHM = "HS256"

def verify_token(token: str) -> bool:
    """验证 JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return True
    except Exception:
        return False

def generate_token(user_id: str, expires_in: int = 3600) -> str:
    """生成 JWT token"""
    payload = {
        "user_id": user_id,
        "exp": datetime.now() + timedelta(seconds=expires_in),
        "iat": datetime.now()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
