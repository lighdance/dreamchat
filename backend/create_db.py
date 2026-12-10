"""根据《开发文档/数据库设计.md》创建 SQLite 数据库（幂等，可重复执行）。

用法：python create_db.py
数据库文件：backend/star_dream.db
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "star_dream.db")

SCHEMA = """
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


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.commit()

    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    indexes = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%' ORDER BY name"
    ).fetchall()

    print(f"数据库已就绪：{DB_PATH}")
    print(f"共 {len(tables)} 张表：")
    for (name,) in tables:
        print(f"  - {name}")
    print(f"索引：")
    for (name,) in indexes:
        print(f"  - {name}")
    conn.close()


if __name__ == "__main__":
    main()
