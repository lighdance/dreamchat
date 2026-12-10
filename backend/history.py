"""历史记录接口：列表、详情、删除、清空。"""
import json

from fastapi import APIRouter, Request

from database import get_conn

router = APIRouter(prefix="/api/history", tags=["history"])

_TABLES = {"constellation": "constellation_records", "dream": "dream_records"}


def _current_user_id(request: Request):
    return request.session.get("user_id")


def _require_user(request: Request):
    uid = _current_user_id(request)
    if not uid:
        return None, {"code": 401, "message": "未登录", "data": {}}
    return uid, None


def _parse_report(report_str):
    if not report_str:
        return {}
    try:
        return json.loads(report_str)
    except (json.JSONDecodeError, TypeError):
        return {}


@router.get("")
def list_history(request: Request, page: int = 1, page_size: int = 20):
    """历史记录列表（两类记录合并、倒序、分页）。"""
    uid, err = _require_user(request)
    if err:
        return err
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    offset = (page - 1) * page_size

    conn = get_conn()
    try:
        total = 0
        for table in _TABLES.values():
            row = conn.execute(f"SELECT COUNT(*) AS c FROM {table} WHERE user_id = ?", (uid,)).fetchone()
            total += row["c"]

        sql = (
            "SELECT 'constellation' AS type, id, created_at, "
            "COALESCE(sun_sign || ' / ' || rising_sign || ' / ' || moon_sign, '') AS summary "
            "FROM constellation_records WHERE user_id = ? "
            "UNION ALL "
            "SELECT 'dream' AS type, id, created_at, COALESCE(core_meaning, '') AS summary "
            "FROM dream_records WHERE user_id = ? "
            "ORDER BY created_at DESC LIMIT ? OFFSET ?"
        )
        rows = conn.execute(sql, (uid, uid, page_size, offset)).fetchall()
        items = [
            {"type": r["type"], "id": r["id"], "summary": r["summary"], "created_at": r["created_at"]}
            for r in rows
        ]
        return {"code": 0, "message": "success", "data": {"total": total, "items": items}}
    finally:
        conn.close()


@router.get("/{record_type}/{record_id}")
def get_detail(record_type: str, record_id: int, request: Request):
    """单条记录详情（展开完整报告）。"""
    uid, err = _require_user(request)
    if err:
        return err
    table = _TABLES.get(record_type)
    if not table:
        return {"code": 404, "message": "记录不存在", "data": {}}

    conn = get_conn()
    try:
        row = conn.execute(
            f"SELECT * FROM {table} WHERE id = ? AND user_id = ?", (record_id, uid)
        ).fetchone()
        if not row:
            exists = conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (record_id,)).fetchone()
            if exists:
                return {"code": 403, "message": "无权限访问该记录", "data": {}}
            return {"code": 404, "message": "记录不存在", "data": {}}

        report = _parse_report(row["report"])
        if record_type == "constellation":
            data = {
                "id": row["id"],
                "sun_sign": row["sun_sign"],
                "rising_sign": row["rising_sign"],
                "moon_sign": row["moon_sign"],
                "personality": report.get("personality", ""),
                "fortune": report.get("fortune", {}),
                "lucky_color": report.get("lucky_color", ""),
                "lucky_number": report.get("lucky_number"),
                "advice": report.get("advice", []),
                "disclaimer": "本内容仅供娱乐参考，不构成任何专业建议",
                "created_at": row["created_at"],
            }
        else:
            data = {
                "id": row["id"],
                "core_meaning": row["core_meaning"],
                "angles": report.get("angles", {}),
                "advice": report.get("advice", []),
                "overall_rating": row["overall_rating"],
                "disclaimer": "本内容仅供娱乐参考，不构成任何专业建议",
                "created_at": row["created_at"],
            }
        return {"code": 0, "message": "success", "data": data}
    finally:
        conn.close()


@router.delete("/{record_type}/{record_id}")
def delete_one(record_type: str, record_id: int, request: Request):
    """删除单条记录（仅限自己的）。"""
    uid, err = _require_user(request)
    if err:
        return err
    table = _TABLES.get(record_type)
    if not table:
        return {"code": 404, "message": "记录不存在", "data": {}}

    conn = get_conn()
    try:
        row = conn.execute(
            f"SELECT 1 FROM {table} WHERE id = ? AND user_id = ?", (record_id, uid)
        ).fetchone()
        if not row:
            exists = conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (record_id,)).fetchone()
            if exists:
                return {"code": 403, "message": "无权限操作该记录", "data": {}}
            return {"code": 404, "message": "记录不存在", "data": {}}
        conn.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,))
        conn.commit()
        return {"code": 0, "message": "删除成功", "data": {}}
    finally:
        conn.close()


@router.delete("")
def clear_all(request: Request):
    """清空当前用户全部历史记录。"""
    uid, err = _require_user(request)
    if err:
        return err
    conn = get_conn()
    try:
        conn.execute("DELETE FROM constellation_records WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM dream_records WHERE user_id = ?", (uid,))
        conn.commit()
        return {"code": 0, "message": "清空成功", "data": {}}
    finally:
        conn.close()
