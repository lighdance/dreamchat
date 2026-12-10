"""Vercel Python Function 入口。

Vercel 会把本文件作为单个 ASGI 函数，所有请求（含 /api/*）都交给 FastAPI 路由匹配。
后端模块位于 backend/ 且使用扁平导入（如 ``import astrology``），
因此这里先把 backend/ 加入 sys.path，再导出 ``app``。
"""

import os
import sys

_BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")
)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from main import app  # noqa: E402

__all__ = ["app"]
