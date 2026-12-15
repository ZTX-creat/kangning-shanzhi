# -*- coding: utf-8 -*-
"""膳知账号和供餐配置。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent.parent
VAR_DIR = PROJECT_DIR / "data"
VAR_DIR.mkdir(exist_ok=True)

# 运行时数据库：SQLite（本机没有 PostgreSQL 服务，见方案 0.2 节）
DB_PATH = VAR_DIR / "kangning.sqlite3"
DATABASE_URL = os.getenv("SHANZHI_DATABASE_URL", "sqlite:///%s" % DB_PATH.as_posix())

# 认证
JWT_SECRET = os.getenv("YISHAN_JWT_SECRET", "yishan-dev-secret-change-me")
TOKEN_TTL_HOURS = int(os.getenv("YISHAN_TOKEN_TTL_HOURS", "12"))
PBKDF2_ITER = 120_000

# 业务默认值（对应 sys_config 表，可在后台改）
DEFAULT_DEADLINE_HOUR = int(os.getenv("YISHAN_DEADLINE_HOUR", "20"))   # 选餐截止 20:00
API_PORT = int(os.getenv("YISHAN_PORT", "8000"))
