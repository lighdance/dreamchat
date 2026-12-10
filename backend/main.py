"""FastAPI 应用入口。"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

import astrology
import auth
import dream
import history
from config import SECRET_KEY
from database import init_db, seed_cities, seed_demo_user

app = FastAPI(title="星梦智能助手", version="0.1.0")

# 数据库初始化
init_db()
seed_cities()
seed_demo_user()

# Session（会话级登录态）
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, same_site="lax")

# CORS：允许前端跨域访问（开发环境常见来源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "null",  # 直接以 file:// 打开前端时的 origin
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(astrology.router)
app.include_router(dream.router)
app.include_router(history.router)


@app.middleware("http")
async def no_cache_html(request, call_next):
    """HTML 页面禁止缓存，避免更新后浏览器仍使用旧版前端。"""
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith(".html"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.exception_handler(404)
async def _debug_not_found(request, exc):
    vh = {
        k.decode("latin-1"): v.decode("latin-1")
        for k, v in request.headers.items()
        if k.startswith(b"x-vercel")
    }
    return JSONResponse(
        status_code=404,
        content={
            "detail": "Not Found",
            "debug_path": request.url.path,
            "debug_raw_path": request.scope.get("raw_path", b"").decode("latin-1"),
            "debug_query": request.url.query,
            "vercel_headers": vh,
        },
    )


@app.get("/api/health")
def health():
    return {"code": 0, "message": "ok", "data": {}}


# 本地开发：由后端直接托管 frontend/ 静态页面，访问 http://localhost:8000 即进入首页。
# Vercel 上页面由平台托管 public/，且只有 /api/* 会转发到本函数，因此仅在非 Vercel 环境挂载。
_FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "frontend")
)
if not os.environ.get("VERCEL") and os.path.isdir(_FRONTEND_DIR):

    @app.get("/")
    def _root_redirect():
        return RedirectResponse(url="/home.html")

    app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
