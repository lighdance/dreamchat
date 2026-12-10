"""Vercel Python Function 入口（/api 精确路径）。

Vercel 会把本文件作为单个 ASGI 函数。后端模块位于 backend/ 且使用扁平导入
（如 ``import astrology``），因此这里先把 backend/ 加入 sys.path，再导出 ``app``。

注意：Vercel 的 ``/api/(.*) -> /api/index.py`` 重写在某些情况下会让 ASGI
收到的 path 变成函数文件路径而非原始的 ``/api/auth/...``，导致 FastAPI 404。
这里通过 ``x-vercel-original-path`` 还原原始路径；同时项目还提供
``api/[...path].py`` 作为原生 catch-all 动态路由，双保险。
"""

import os
import sys

_BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")
)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from main import app as _fastapi_app  # noqa: E402


async def app(scope, receive, send):
    if scope.get("type") == "http":
        cur_path = scope.get("path", "")
        orig_path = None
        for key, value in scope.get("headers") or []:
            if key == b"x-vercel-original-path":
                orig_path = value.decode("latin-1")
                break
        # 仅当当前路径丢失了 /api 前缀、且原始路径是 /api/* 时才还原，
        # 避免影响本来就正确的请求。
        if (
            orig_path
            and orig_path.startswith("/api/")
            and not cur_path.startswith("/api/")
        ):
            path, _, query = orig_path.partition("?")
            scope["path"] = path
            if query:
                scope["query_string"] = query.encode("latin-1")
    await _fastapi_app(scope, receive, send)


__all__ = ["app"]
