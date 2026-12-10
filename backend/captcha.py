"""图形验证码生成与校验。

采用无状态签名令牌：验证码答案经 SECRET_KEY 签名后作为 captcha_id 返回，
任意函数实例（含 Vercel Serverless 冷启动/多实例）都能独立校验，不依赖进程内存。
有效期 CAPTCHA_TTL_SECONDS，忽略大小写。

图片通过独立的 /api/auth/captcha/image 接口以 PNG 字节返回，
避免部分内置浏览器对 data: URI 图片渲染异常。

注意：无状态方案无法在服务端记录“已使用”，同一令牌在有效期内可重复提交；
对本娱乐演示应用可接受。若后续需要严格一次性，应改为共享存储（如 Redis/数据库）。
"""
import base64
import io
import random

from PIL import Image, ImageDraw, ImageFont
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config import CAPTCHA_TTL_SECONDS, SECRET_KEY

_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

_serializer = URLSafeTimedSerializer(SECRET_KEY, salt="captcha")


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


def _render(code: str) -> Image.Image:
    """根据验证码字符绘制 PIL 图像。"""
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

    return img


def draw_png(code: str) -> bytes:
    """返回验证码 PNG 字节。"""
    buf = io.BytesIO()
    _render(code).save(buf, format="PNG")
    return buf.getvalue()


def _draw_image(code: str) -> str:
    """生成验证码图片的 data URI（保留兼容）。"""
    return "data:image/png;base64," + base64.b64encode(draw_png(code)).decode()


def generate() -> tuple[str, str]:
    """生成验证码，返回 (签名令牌 captcha_id, 图片 data URI)。"""
    code = "".join(random.choices(_CHARS, k=4))
    captcha_id = _serializer.dumps({"c": code})
    return captcha_id, _draw_image(code)


def code_from_token(captcha_id: str) -> str | None:
    """从签名令牌中解析验证码答案；无效或过期返回 None。"""
    if not captcha_id:
        return None
    try:
        data = _serializer.loads(captcha_id, max_age=CAPTCHA_TTL_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    if isinstance(data, dict):
        code = data.get("c")
        return str(code) if code else None
    return None


def verify(captcha_id: str, code: str) -> bool:
    """校验验证码：签名有效、未过期、忽略大小写。"""
    expected = code_from_token(captcha_id)
    if not expected or not code:
        return False
    return expected.upper() == code.strip().upper()
