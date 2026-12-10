"""图形验证码生成与校验（内存存储，一次性、忽略大小写、带有效期）。"""
import base64
import io
import random
import secrets
import threading
import time

from PIL import Image, ImageDraw, ImageFont

from config import CAPTCHA_TTL_SECONDS

# captcha_id -> {"code": str, "expires": float}
_store: dict = {}
_lock = threading.Lock()

_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _load_font(size: int = 22):
    for path in (
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _draw_image(code: str) -> str:
    """生成验证码图片，返回 base64 data URI。"""
    w, h = 104, 42
    img = Image.new("RGB", (w, h), (16, 22, 36))
    draw = ImageDraw.Draw(img)

    # 干扰线
    for _ in range(4):
        x1, y1 = random.randint(0, w), random.randint(0, h)
        x2, y2 = random.randint(0, w), random.randint(0, h)
        draw.line((x1, y1, x2, y2), fill=(124, 147, 255))

    # 字符
    font = _load_font()
    for i, ch in enumerate(code):
        draw.text((14 + i * 22, 8), ch, fill=(207, 218, 255), font=font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def generate() -> tuple[str, str]:
    """生成验证码，返回 (captcha_id, captcha_image)。"""
    code = "".join(random.choices(_CHARS, k=4))
    captcha_id = secrets.token_hex(16)
    with _lock:
        _store[captcha_id] = {"code": code, "expires": time.time() + CAPTCHA_TTL_SECONDS}
    return captcha_id, _draw_image(code)


def verify(captcha_id: str, code: str) -> bool:
    """校验验证码，忽略大小写，一次性（校验后即失效）。"""
    if not captcha_id or not code:
        return False
    with _lock:
        item = _store.pop(captcha_id, None)
    if not item or item["expires"] < time.time():
        return False
    return item["code"].upper() == code.strip().upper()
