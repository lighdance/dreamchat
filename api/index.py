"""Vercel Python Function 入口（/api 精确路径）。

Vercel 的 ``/api/(.*) -> /api/index.py`` 重写会把 ASGI 收到的 path 变成
函数文件路径 ``/api/index.py``，原始子路径（如 ``auth/captcha``）丢失，
导致 FastAPI 匹配不到路由而 404。

因此 vercel.json 在重写目标上追加 ``?__path=$1``，本文件从查询参数还原
真实路径；同时兼容 ``x-vercel-original-path`` 头。
"""

import os
import sys
from urllib.parse import parse_qsl, urlencode

_BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")
)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from main import app as _fastapi_app  # noqa: E402


def _restore_original_path(scope):
    if scope.get("type") != "http":
        return

    query = scope.get("query_string", b"").decode("latin-1")
    pairs = parse_qsl(query, keep_blank_values=True)

    path_hint = None
    kept = []
    for key, value in pairs:
        if key == "__path":
            path_hint = value
        else:
            kept.append((key, value))

    # 兜底：部分平台会通过请求头给出原始路径
    if not path_hint:
        for key, value in scope.get("headers") or []:
            if key == b"x-vercel-original-path":
                original = value.decode("latin-1")
                if original.startswith("/api/"):
                    path_hint = original[len("/api/"):]
                break

    if not path_hint:
        return

    if path_hint.startswith("/api/"):
        full_path = path_hint
    else:
        full_path = "/api/" + path_hint.lstrip("/")

    scope["path"] = full_path
    scope["raw_path"] = full_path.encode("latin-1")
    scope["query_string"] = urlencode(kept).encode("latin-1")


async def app(scope, receive, send):
    _restore_original_path(scope)
    await _fastapi_app(scope, receive, send)


__all__ = ["app"]
