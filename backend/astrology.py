"""星座分析接口：省市列表 + 星座计算 + 分析报告。"""
import json
import math
from datetime import datetime, timedelta

import ephem
from fastapi import APIRouter, Request
from pydantic import BaseModel

from ai_client import chat_json
from database import get_conn

router = APIRouter(prefix="/api/astrology", tags=["astrology"])

SIGNS = ["白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座",
         "天秤座", "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座"]

CHINA_OFFSET = timedelta(hours=8)  # 中国时区 UTC+8（cities 表统一 Asia/Shanghai）


def _zodiac_from_longitude(lon_deg: float) -> str:
    """黄道经度（0-360°）转星座，每 30° 一个星座，从白羊座起。"""
    return SIGNS[int(lon_deg // 30) % 12]


def _ecliptic_longitude(body, dt_utc: datetime) -> float:
    """计算天体黄道经度（度）。"""
    body.compute(dt_utc.strftime("%Y/%m/%d %H:%M:%S"))
    return math.degrees(ephem.Ecliptic(body).lon)


def _sun_sign(dt_utc: datetime) -> str:
    return _zodiac_from_longitude(_ecliptic_longitude(ephem.Sun(), dt_utc))


def _moon_sign(dt_utc: datetime) -> str:
    return _zodiac_from_longitude(_ecliptic_longitude(ephem.Moon(), dt_utc))


def _julian_day(dt_utc: datetime) -> float:
    y, m = dt_utc.year, dt_utc.month
    d = dt_utc.day + dt_utc.hour / 24 + dt_utc.minute / 1440 + dt_utc.second / 86400
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _rising_sign(dt_utc: datetime, latitude: float, longitude: float) -> str:
    """上升星座：地方恒星时 → 上升点黄道经度 → 星座。"""
    jd = _julian_day(dt_utc)
    lst = (280.46061837 + 360.98564736629 * (jd - 2451545.0) + longitude) % 360
    lst_rad = math.radians(lst)
    lat_rad = math.radians(latitude)
    eps = math.radians(23.4367)  # 黄赤交角
    num = math.cos(lst_rad)
    den = -(math.sin(lst_rad) * math.cos(eps) + math.tan(lat_rad) * math.sin(eps))
    lon = math.degrees(math.atan2(num, den)) % 360
    return _zodiac_from_longitude(lon)


@router.get("/cities")
def get_cities():
    """获取省市列表（省→市二级联动，供前端下拉使用）。"""
    conn = get_conn()
    try:
        rows = conn.execute("SELECT province, city FROM cities ORDER BY id").fetchall()
        grouped: dict = {}
        for row in rows:
            grouped.setdefault(row["province"], []).append(row["city"])
        data = [{"province": p, "cities": c} for p, c in grouped.items()]
        return {"code": 0, "message": "success", "data": data}
    finally:
        conn.close()


class AnalyzeBody(BaseModel):
    birth_date: str
    birth_time: str
    birth_province: str
    birth_city: str
    gender: str
    emotion_status: str
    occupation: str
    focus_points: list[str]


def _generate_report(body: AnalyzeBody, sun: str, rising: str, moon: str) -> dict:
    """调用 DeepSeek 生成报告文字；未配置/失败时返回示例报告。"""
    system = "你是专业的星盘分析师，只输出严格 JSON，不要 markdown 代码块和多余文字。"
    user_prompt = (
        "根据以下信息生成星盘分析报告，严格输出 JSON：\n"
        '{"personality":"性格特点分析","fortune":{"career":"事业","love":"感情","health":"健康"},'
        '"lucky_color":"幸运颜色","lucky_number":数字,"advice":["建议1","建议2","建议3"]}\n\n'
        f"太阳星座：{sun}\n上升星座：{rising}\n月亮星座：{moon}\n"
        f"性别：{body.gender}\n情感状态：{body.emotion_status}\n职业：{body.occupation}\n"
        f"关注点：{'、'.join(body.focus_points)}\n\n"
        "要求：温暖、有趣、专业。性格约 200 字，运势三方面各约 80 字，建议 3-5 条。"
    )
    result = chat_json(system, user_prompt)
    if result:
        return {
            "personality": result.get("personality", ""),
            "fortune": result.get("fortune", {}),
            "lucky_color": result.get("lucky_color", ""),
            "lucky_number": result.get("lucky_number"),
            "advice": result.get("advice", []),
        }
    # 示例报告（未配置 AI Key 时用于跑通流程）
    return {
        "personality": f"{sun}的核心性格与{rising}的外在表现共同塑造了你：看起来平和好相处，"
                       f"内里却有{ moon }般细腻敏感的一面，习惯把真正的在意藏在平静之下。",
        "fortune": {
            "career": "近期适合收尾旧事项、沉淀成果，而不是贸然开启新项目。",
            "love": "多表达真实想法，关系会更顺畅；先开口的人不丢分。",
            "health": "注意规律作息，睡眠是精力的基础，别用熬夜换进度。",
        },
        "lucky_color": "深海蓝",
        "lucky_number": 7,
        "advice": ["把模糊的想法写成具体的小目标", "本周留出独处时间整理思绪", "重要决定放在状态好的时候做"],
    }


@router.post("/analyze")
def analyze(body: AnalyzeBody, request: Request):
    """提交出生信息，计算三大星座并生成报告。"""
    uid = request.session.get("user_id")
    if not uid:
        return {"code": 401, "message": "未登录", "data": {}}

    conn = get_conn()
    try:
        city_row = conn.execute(
            "SELECT longitude, latitude FROM cities WHERE province = ? AND city = ?",
            (body.birth_province, body.birth_city),
        ).fetchone()
        if not city_row:
            return {"code": 400, "message": "出生地点无效", "data": {}}

        # 本地时间 → UTC
        local_dt = datetime.strptime(f"{body.birth_date} {body.birth_time}", "%Y-%m-%d %H:%M")
        utc_dt = local_dt - CHINA_OFFSET

        sun = _sun_sign(utc_dt)
        rising = _rising_sign(utc_dt, city_row["latitude"], city_row["longitude"])
        moon = _moon_sign(utc_dt)

        ai = _generate_report(body, sun, rising, moon)

        report_json = json.dumps({
            "personality": ai["personality"],
            "fortune": ai["fortune"],
            "lucky_color": ai["lucky_color"],
            "lucky_number": ai["lucky_number"],
            "advice": ai["advice"],
        }, ensure_ascii=False)
        focus_json = json.dumps(body.focus_points, ensure_ascii=False)

        cur = conn.execute(
            "INSERT INTO constellation_records "
            "(user_id, birth_date, birth_time, birth_province, birth_city, gender, "
            "emotion_status, occupation, focus_points, sun_sign, rising_sign, moon_sign, report) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid, body.birth_date, body.birth_time, body.birth_province, body.birth_city,
             body.gender, body.emotion_status, body.occupation, focus_json,
             sun, rising, moon, report_json),
        )
        conn.commit()
        record_id = cur.lastrowid
        created_at = conn.execute(
            "SELECT created_at FROM constellation_records WHERE id = ?", (record_id,)
        ).fetchone()["created_at"]
    finally:
        conn.close()

    return {
        "code": 0, "message": "success",
        "data": {
            "id": record_id,
            "sun_sign": sun, "rising_sign": rising, "moon_sign": moon,
            "personality": ai["personality"],
            "fortune": ai["fortune"],
            "lucky_color": ai["lucky_color"],
            "lucky_number": ai["lucky_number"],
            "advice": ai["advice"],
            "disclaimer": "本内容仅供娱乐参考，不构成任何专业建议",
            "created_at": created_at,
        },
    }
