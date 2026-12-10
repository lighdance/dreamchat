"""Vercel catch-all 动态路由：api/[...path].py

Vercel 文件式路由会把 ``/api/auth/captcha``、``/api/history/...`` 等所有
``/api/*`` 子路径交给本函数，并在 ASGI scope 中保留完整原始路径，
FastAPI 即可按 ``/api/auth/...`` 正常匹配。

若平台仍通过重写把路径改写为函数路径，下面的 ``x-vercel-original-path``
还原逻辑会兜底。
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
