"""周公解梦接口。"""
import json

from fastapi import APIRouter, Request
from pydantic import BaseModel

from ai_client import chat_json
from database import get_conn

router = APIRouter(prefix="/api/dream", tags=["dream"])


class DreamBody(BaseModel):
    dream_content: str
    dream_time: str
    gender: str
    age_range: str
    occupation: str
    recent_status: list[str]
    focus_points: list[str]


def _generate_report(body: DreamBody) -> dict:
    """调用 DeepSeek 生成解梦报告；未配置/失败时返回示例报告。"""
    system = "你是专业、温暖、共情的解梦师，只输出严格 JSON，不要 markdown 代码块和多余文字。"
    user_prompt = (
        "根据以下梦境信息生成解梦报告，严格输出 JSON：\n"
        '{"core_meaning":"梦境核心寓意","angles":{"career":"事业","love":"感情","health":"健康"},'
        '"advice":["建议1","建议2","建议3"],"overall_rating":"好梦/普通/需要注意"}\n\n'
        f"梦境内容：{body.dream_content}\n"
        f"做梦时间：{body.dream_time}\n性别：{body.gender}\n年龄：{body.age_range}\n"
        f"职业：{body.occupation}\n近期状态：{'、'.join(body.recent_status)}\n"
        f"关注点：{'、'.join(body.focus_points)}\n\n"
        "要求：核心寓意约 200 字，三角度各约 80 字，建议 3-5 条，整体评价三选一。"
    )
    result = chat_json(system, user_prompt)
    if result:
        return {
            "core_meaning": result.get("core_meaning", ""),
            "angles": result.get("angles", {}),
            "advice": result.get("advice", []),
            "overall_rating": result.get("overall_rating", "普通"),
        }
    # 示例报告
    return {
        "core_meaning": "这个梦像是潜意识在提醒你：方向并不缺，缺的是一次真正落脚的确认。"
                        "梦里那些「走不到」的感觉，往往对应现实中还没落定的阶段。",
        "angles": {
            "career": "你可能正处在一个结果未出的阶段，把大目标拆成今天就能完成的小动作。",
            "love": "你心里有想靠近又不敢确认的对象或关系，与其猜，不如明确表达一次。",
            "health": "持续紧绷的疲惫感需要被看见，给身体留一点「到岸」的休息时间。",
        },
        "advice": ["把梦里最在意的场景写下来，命名它对应的现实事件", "本周主动发出一次明确的邀请或确认", "每天留 30 分钟不做有产出的事"],
        "overall_rating": "普通",
    }


@router.post("/analyze")
def analyze(body: DreamBody, request: Request):
    """提交梦境信息，生成解梦报告并保存。"""
    uid = request.session.get("user_id")
    if not uid:
        return {"code": 401, "message": "未登录", "data": {}}

    content = body.dream_content.strip()
    if not (10 <= len(content) <= 500):
        return {"code": 400, "message": "梦境内容需为 10-500 个字符", "data": {}}

    ai = _generate_report(body)

    report_json = json.dumps({"angles": ai["angles"], "advice": ai["advice"]}, ensure_ascii=False)

    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO dream_records "
            "(user_id, dream_content, dream_time, gender, age_range, occupation, "
            "recent_status, focus_points, core_meaning, overall_rating, report) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid, content, body.dream_time, body.gender, body.age_range, body.occupation,
             json.dumps(body.recent_status, ensure_ascii=False),
             json.dumps(body.focus_points, ensure_ascii=False),
             ai["core_meaning"], ai["overall_rating"], report_json),
        )
        conn.commit()
        record_id = cur.lastrowid
        created_at = conn.execute(
            "SELECT created_at FROM dream_records WHERE id = ?", (record_id,)
        ).fetchone()["created_at"]
    finally:
        conn.close()

    return {
        "code": 0, "message": "success",
        "data": {
            "id": record_id,
            "core_meaning": ai["core_meaning"],
            "angles": ai["angles"],
            "advice": ai["advice"],
            "overall_rating": ai["overall_rating"],
            "disclaimer": "本内容仅供娱乐参考，不构成任何专业建议",
            "created_at": created_at,
        },
    }
