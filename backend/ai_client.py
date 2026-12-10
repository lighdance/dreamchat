"""DeepSeek AI 调用封装（未配置或失败时返回 None，由调用方降级处理）。"""
import json

import httpx

from config import DEEPSEEK_API_KEY

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
TIMEOUT_SECONDS = 8  # 需求：AI 调用超时 8 秒


def chat_json(system_prompt: str, user_prompt: str) -> dict | None:
    """调用 DeepSeek，返回解析后的 JSON dict；未配置 Key 或调用失败返回 None。"""
    if not DEEPSEEK_API_KEY:
        return None
    try:
        resp = httpx.post(
            DEEPSEEK_URL,
            headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"},
            json={
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.7,
            },
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return _extract_json(content)
    except Exception:
        return None


def _extract_json(text: str) -> dict:
    """从 AI 返回文本中提取 JSON 对象（容错处理 markdown 代码块等）。"""
    if not text:
        return {}
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return {}
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return {}
