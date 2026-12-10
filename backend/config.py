"""全局配置。"""
import os

# session 签名密钥（生产环境务必通过环境变量覆盖）
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")

# DeepSeek API 密钥（核心功能阶段使用）
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")

# SQLite 数据库文件路径
# 本地默认放在 backend/ 下；Vercel Serverless 仅 /tmp 可写，且实例间不共享，
# 因此在 VERCEL 环境（或显式设置 DB_PATH）时使用 /tmp。
_DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "star_dream.db")
DB_PATH = os.environ.get("DB_PATH") or (
    "/tmp/star_dream.db" if os.environ.get("VERCEL") else _DEFAULT_DB_PATH
)

# 登录失败计数规则
LOGIN_MAX_FAILURES = 5          # 连续失败 5 次触发验证码
LOGIN_FAIL_WINDOW_SECONDS = 600  # 10 分钟窗口

# 验证码有效期（秒）
CAPTCHA_TTL_SECONDS = 300
