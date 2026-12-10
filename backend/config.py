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

# 演示账号：应用启动时幂等创建（Vercel 临时数据库冷启动后也能登录）。
# 设 SEED_DEMO_USER=0/false 可关闭；账号密码可用环境变量覆盖。
SEED_DEMO_USER = os.environ.get("SEED_DEMO_USER", "1").lower() not in (
    "0", "false", "no", "off"
)
DEMO_USERNAME = os.environ.get("DEMO_USERNAME", "demo")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "Demo1234")
DEMO_EMAIL = os.environ.get("DEMO_EMAIL", "demo@example.com")

# 登录失败计数规则
LOGIN_MAX_FAILURES = 5          # 连续失败 5 次触发验证码
LOGIN_FAIL_WINDOW_SECONDS = 600  # 10 分钟窗口

# 验证码有效期（秒）
CAPTCHA_TTL_SECONDS = 300
