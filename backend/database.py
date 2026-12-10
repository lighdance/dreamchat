"""SQLite 数据库连接与建表。"""
import sqlite3

import bcrypt

from config import DB_PATH, DEMO_EMAIL, DEMO_PASSWORD, DEMO_USERNAME, SEED_DEMO_USER

# 建表 SQL（字段与《数据库设计.md》一致）
_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    last_failed_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS cities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    province TEXT NOT NULL,
    city TEXT NOT NULL,
    longitude REAL NOT NULL,
    latitude REAL NOT NULL,
    timezone TEXT NOT NULL,
    UNIQUE(province, city)
);

CREATE TABLE IF NOT EXISTS constellation_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    birth_date TEXT NOT NULL,
    birth_time TEXT NOT NULL,
    birth_province TEXT NOT NULL,
    birth_city TEXT NOT NULL,
    gender TEXT NOT NULL,
    emotion_status TEXT NOT NULL,
    occupation TEXT NOT NULL,
    focus_points TEXT NOT NULL,
    sun_sign TEXT,
    rising_sign TEXT,
    moon_sign TEXT,
    report TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dream_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    dream_content TEXT NOT NULL,
    dream_time TEXT NOT NULL,
    gender TEXT NOT NULL,
    age_range TEXT NOT NULL,
    occupation TEXT NOT NULL,
    recent_status TEXT NOT NULL,
    focus_points TEXT NOT NULL,
    core_meaning TEXT,
    overall_rating TEXT,
    report TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_constellation_user_time
    ON constellation_records(user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_dream_user_time
    ON dream_records(user_id, created_at DESC);
"""


def get_conn() -> sqlite3.Connection:
    """每次操作新建连接（SQLite 连接轻量，简单可靠）。"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """初始化数据库（建表）。应用启动时调用。"""
    conn = get_conn()
    try:
        conn.executescript(_SCHEMA)
        conn.commit()
    finally:
        conn.close()


# 省市数据（province, city, longitude, latitude, timezone）
_CITIES = [
    # 直辖市
    ("北京", "北京", 116.40, 39.90, "Asia/Shanghai"),
    ("上海", "上海", 121.47, 31.23, "Asia/Shanghai"),
    ("天津", "天津", 117.20, 39.13, "Asia/Shanghai"),
    ("重庆", "重庆", 106.55, 29.56, "Asia/Shanghai"),
    # 河南
    ("河南", "郑州", 113.65, 34.76, "Asia/Shanghai"),
    ("河南", "洛阳", 112.45, 34.62, "Asia/Shanghai"),
    ("河南", "新乡", 113.93, 35.30, "Asia/Shanghai"),
    ("河南", "开封", 114.31, 34.80, "Asia/Shanghai"),
    ("河南", "南阳", 112.53, 32.99, "Asia/Shanghai"),
    # 广东
    ("广东", "广州", 113.26, 23.13, "Asia/Shanghai"),
    ("广东", "深圳", 114.06, 22.55, "Asia/Shanghai"),
    ("广东", "珠海", 113.57, 22.27, "Asia/Shanghai"),
    ("广东", "佛山", 113.12, 23.02, "Asia/Shanghai"),
    # 浙江
    ("浙江", "杭州", 120.15, 30.28, "Asia/Shanghai"),
    ("浙江", "宁波", 121.55, 29.87, "Asia/Shanghai"),
    ("浙江", "温州", 120.70, 28.00, "Asia/Shanghai"),
    # 江苏
    ("江苏", "南京", 118.80, 32.06, "Asia/Shanghai"),
    ("江苏", "苏州", 120.62, 31.30, "Asia/Shanghai"),
    ("江苏", "无锡", 120.30, 31.57, "Asia/Shanghai"),
    # 四川
    ("四川", "成都", 104.07, 30.57, "Asia/Shanghai"),
    ("四川", "绵阳", 104.68, 31.47, "Asia/Shanghai"),
    # 陕西
    ("陕西", "西安", 108.94, 34.34, "Asia/Shanghai"),
    ("陕西", "咸阳", 108.71, 34.33, "Asia/Shanghai"),
    # 湖北
    ("湖北", "武汉", 114.30, 30.59, "Asia/Shanghai"),
    ("湖北", "宜昌", 111.29, 30.69, "Asia/Shanghai"),
    # 山东
    ("山东", "济南", 117.12, 36.65, "Asia/Shanghai"),
    ("山东", "青岛", 120.38, 36.07, "Asia/Shanghai"),
    ("山东", "烟台", 121.45, 37.46, "Asia/Shanghai"),
    # 福建
    ("福建", "福州", 119.30, 26.08, "Asia/Shanghai"),
    ("福建", "厦门", 118.09, 24.48, "Asia/Shanghai"),
    ("福建", "泉州", 118.68, 24.87, "Asia/Shanghai"),
    # 湖南
    ("湖南", "长沙", 112.94, 28.23, "Asia/Shanghai"),
    ("湖南", "株洲", 113.13, 27.83, "Asia/Shanghai"),
]


def seed_cities() -> None:
    """导入省市数据（幂等，已存在则忽略）。"""
    conn = get_conn()
    try:
        conn.executemany(
            "INSERT OR IGNORE INTO cities (province, city, longitude, latitude, timezone) "
            "VALUES (?, ?, ?, ?, ?)",
            _CITIES,
        )
        conn.commit()
    finally:
        conn.close()


def seed_demo_user() -> None:
    """幂等创建演示账号（仅当 SEED_DEMO_USER 开启）。

    Vercel 等 Serverless 环境的 SQLite 位于临时目录、冷启动后数据会重置，
    启动时重建演示账号可保证始终能登录。已存在同名/同邮箱用户则跳过。
    """
    if not SEED_DEMO_USER:
        return

    username = DEMO_USERNAME.strip()
    email = DEMO_EMAIL.strip().lower()
    conn = get_conn()
    try:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE username = ? OR email = ?",
            (username, email),
        ).fetchone()
        if exists:
            return
        password_hash = bcrypt.hashpw(
            DEMO_PASSWORD.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        conn.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash),
        )
        conn.commit()
    finally:
        conn.close()
