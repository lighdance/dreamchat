"""认证接口：验证码、注册、登录、退出、当前用户。"""
import os
import re
from datetime import datetime

import bcrypt
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

import captcha
from config import (
    CAPTCHA_TTL_SECONDS,
    LOGIN_FAIL_WINDOW_SECONDS,
    LOGIN_MAX_FAILURES,
)
from database import get_conn

router = APIRouter(prefix="/api/auth", tags=["auth"])

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
PASSWORD_RE = re.compile(r"^[A-Za-z0-9]{6,20}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def _ok(data=None, message="success"):
    return {"code": 0, "message": message, "data": data or {}}


def _err(code, message):
    return {"code": code, "message": message, "data": {}}


def _user_info(row) -> dict:
    return {"id": row["id"], "username": row["username"], "email": row["email"]}


# ---------- 请求体 ----------

class RegisterBody(BaseModel):
    username: str
    password: str
    email: str
    captcha_id: str
    captcha: str


class LoginBody(BaseModel):
    account: str
    password: str
    captcha_id: str = ""
    captcha: str = ""


# ---------- 接口 ----------

@router.get("/captcha")
def get_captcha():
    captcha_id, image = captcha.generate()
    data = {"captcha_id": captcha_id, "captcha_image": image}
    # 仅本地开发环境返回答案，方便测试；Vercel（VERCEL 环境变量）不返回。
    if not os.environ.get("VERCEL"):
        answer = captcha.code_from_token(captcha_id)
        if answer:
            data["answer"] = answer
    return _ok(data)


@router.get("/captcha/image")
def captcha_image(cid: str):
    """以 PNG 字节返回验证码图片，前端用 <img src> 直接加载。"""
    code = captcha.code_from_token(cid)
    if not code:
        return Response(status_code=400)
    return Response(content=captcha.draw_png(code), media_type="image/png")


@router.post("/register")
def register(body: RegisterBody):
    username = body.username.strip()
    password = body.password
    email = body.email.strip().lower()

    # 后端复验格式
    if not USERNAME_RE.match(username):
        return _err(400, "用户名需为 3-20 个字符，仅含字母、数字、下划线")
    if not PASSWORD_RE.match(password) or not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        return _err(400, "密码需为 6-20 个字符，且同时包含字母和数字")
    if not EMAIL_RE.match(email):
        return _err(400, "请输入正确的邮箱地址")

    # 校验验证码
    if not captcha.verify(body.captcha_id, body.captcha):
        return _err(400, "验证码错误")

    conn = get_conn()
    try:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            return _err(409, "用户名已存在")
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            return _err(409, "邮箱已被注册")

        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        cur = conn.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash),
        )
        conn.commit()
        return _ok({"id": cur.lastrowid, "username": username}, "注册成功")
    finally:
        conn.close()


def _record_failure(conn, user_id: int) -> int:
    """记录一次登录失败，返回当前失败次数。"""
    row = conn.execute(
        "SELECT failed_attempts, last_failed_at FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    now = datetime.now()
    failed = row["failed_attempts"]
    last = row["last_failed_at"]
    if last:
        try:
            if (now - datetime.fromisoformat(last)).total_seconds() > LOGIN_FAIL_WINDOW_SECONDS:
                failed = 1
            else:
                failed += 1
        except ValueError:
            failed = 1
    else:
        failed = 1
    conn.execute(
        "UPDATE users SET failed_attempts = ?, last_failed_at = ? WHERE id = ?",
        (failed, now.isoformat(), user_id),
    )
    conn.commit()
    return failed


@router.post("/login")
def login(body: LoginBody, request: Request):
    account = body.account.strip()
    password = body.password

    if not account:
        return _err(400, "请输入账号")
    if not password:
        return _err(400, "请输入密码")

    conn = get_conn()
    try:
        # 先按用户名精确匹配，再按邮箱（存储已转小写）忽略大小写匹配
        user = conn.execute("SELECT * FROM users WHERE username = ?", (account,)).fetchone()
        if not user:
            user = conn.execute("SELECT * FROM users WHERE email = ?", (account.lower(),)).fetchone()

        # 账号不存在：统一提示，不计数
        if not user:
            return _err(400, "用户名或密码错误")

        need_captcha = user["failed_attempts"] >= LOGIN_MAX_FAILURES

        # 需要验证码但未提供
        if need_captcha and not body.captcha_id:
            return _err(429, "连续失败 5 次，请输入图形验证码")

        # 校验验证码（错误不计入失败次数）
        if need_captcha and not captcha.verify(body.captcha_id, body.captcha):
            return _err(400, "验证码错误")

        # 比对密码
        if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
            _record_failure(conn, user["id"])
            return _err(400, "用户名或密码错误")

        # 登录成功：清零失败计数，写入 session
        conn.execute(
            "UPDATE users SET failed_attempts = 0, last_failed_at = NULL WHERE id = ?",
            (user["id"],),
        )
        conn.commit()
        request.session["user_id"] = user["id"]
        return _ok(_user_info(user), "登录成功")
    finally:
        conn.close()


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return _ok({}, "已退出登录")


@router.get("/me")
def me(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return _err(401, "未登录")
    conn = get_conn()
    try:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            request.session.clear()
            return _err(401, "未登录")
        return _ok(_user_info(user))
    finally:
        conn.close()
