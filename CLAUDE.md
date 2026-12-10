# CLAUDE.md

本文件为 Claude Code（claude.ai/code）在本仓库工作时的项目指南。

## 一、项目概述

「星梦智能助手」是一款基于 AI 的占卜娱乐类应用，包含两大核心功能：

- **星座分析**：用户填写出生信息，后端计算太阳/上升/月亮星座，AI 生成个性化星盘报告。
- **周公解梦**：用户填写梦境内容与个人状态，AI 生成温暖、共情的解梦报告。

产品仅面向 18 岁及以上用户，报告属娱乐参考内容，需在报告末尾固定标注免责声明。

## 二、技术栈

| 层 | 技术 |
|----|------|
| 前端 | 原生 HTML + CSS + JavaScript（ES6），基于 `原型图/` 中的原型开发 |
| 后端 | Python + FastAPI |
| 数据库 | SQLite |
| AI 模型 | DeepSeek API |
| 依赖管理 | uv |

## 三、目录结构

```
/backend/    - 后端代码（FastAPI 应用）
/frontend/   - 前端代码（从原型图中复制并完善）
/需求文档/   - 需求文档、用户故事（user-stories.md）
/开发文档/   - 开发用文档（接口文档、技术架构文档等）
/原型图/     - 原型 HTML（页面设计稿）
/test/       - 测试代码
```

## 四、关键架构决策

- **前后端分离**：前端 SPA 通过 REST API 与后端交互；后端负责业务逻辑、调用 DeepSeek、读写 SQLite。
- **接口统一响应**：所有接口返回 `{code, message, data}`（见「接口规范」）。
- **AI 集成**：星座分析先由后端天文算法计算三大星座，再调用 DeepSeek 生成文字报告；周公解梦直接组装梦境信息调用 DeepSeek。
- **会话认证**：登录态为会话级（session cookie），接口校验登录态。

## 五、接口规范

### 统一响应结构

```json
{
  "code": 0,
  "message": "success",
  "data": {}
}
```

- `code = 0` 成功；非 0 为错误码；`data` 为业务数据。
- 前端依据 `code` 展示 `message` 对应提示。

### 错误码规范

| code | 含义 |
|------|------|
| 0 | 成功 |
| 400 | 参数错误 / 格式错误 |
| 401 | 未登录 / 登录态失效 |
| 403 | 无权限（访问他人数据） |
| 404 | 资源不存在 |
| 409 | 冲突（用户名/邮箱已存在） |
| 429 | 触发验证码（连续失败 5 次） |
| 500 | 服务器内部错误 / AI 调用失败 |

### 路由清单

| 模块 | 路由 | 方法 | 说明 |
|------|------|------|------|
| 认证 | /api/auth/captcha | GET | 获取图形验证码 |
| 认证 | /api/auth/register | POST | 注册 |
| 认证 | /api/auth/login | POST | 登录 |
| 认证 | /api/auth/logout | POST | 退出登录 |
| 星座 | /api/astrology/analyze | POST | 提交出生信息，生成星盘报告 |
| 解梦 | /api/dream/analyze | POST | 提交梦境信息，生成解梦报告 |
| 历史 | /api/history | GET | 查询自己的历史记录（倒序、分页） |
| 历史 | /api/history/{id} | DELETE | 删除单条记录 |
| 历史 | /api/history | DELETE | 清空全部记录 |

## 六、数据库设计（SQLite）

三张核心表，字段与《开发文档/技术架构与接口规范.md》保持一致（注意数据库为 SQLite，类型映射为 INTEGER/TEXT 等）：

- **users**：id, username（唯一，区分大小写）, email（唯一，存小写）, password_hash（bcrypt）, created_at。
- **astrology_records**：id, user_id（外键）, birth_date, birth_time, birth_province, birth_city, gender, emotion_status, occupation, focus_points（JSON）, sun_sign, moon_sign, rising_sign, report, created_at。
- **dream_records**：id, user_id（外键）, dream_content, dream_time, gender, age_range, occupation, recent_status（JSON）, focus_points（JSON）, core_meaning, overall_rating, report, created_at。

## 七、安全与数据隔离（强制）

- **数据隔离**：所有涉及个人数据的查询必须带 `WHERE user_id = 当前登录用户ID` 过滤，禁止不带过滤的全表查询；越权访问返回 403。
- **密码**：bcrypt 加密存储，不存明文；日志不记录密码。
- **敏感信息**：出生信息、梦境内容属敏感个人信息，应加密存储；日志不记录明文。
- **认证**：未登录接口返回 401；登录态失效跳转登录页。
- **图形验证码**：注册必填；登录连续失败 5 次（按账号、10 分钟窗口）后必填，忽略大小写；验证码错误不计入失败次数，验证码正确但密码错误继续计入，登录成功清零。
- **输入校验**：前后端双重校验；防注入；提交按钮防重复点击。

## 八、业务关键规则速查

- **用户名**：3–20 字符，仅含字母/数字/下划线，区分大小写，全局唯一。
- **邮箱**：格式合法，查重时忽略大小写，全局唯一；本期不验证、不提供找回密码。
- **密码**：6–20 字符，须同时含字母和数字。
- **登录**：账号支持用户名或邮箱；用户名登录区分大小写精确匹配，邮箱登录忽略大小写；失败统一提示「用户名或密码错误」。
- **星座分析**：出生日期年份范围 1970–2008；出生时间精确到分钟（不提供「记不清」）；星座由后端确定性计算，AI 文字内容不要求确定性。
- **周公解梦**：梦境内容 10–500 字符；报告包含核心寓意、三角度解读（事业/感情/健康）、现实生活建议（3–5 条）、整体评价（好梦/普通/需要注意）。
- **免责声明**：星座、解梦报告末尾固定标注「本内容仅供娱乐参考，不构成任何专业建议」。
- **性能**：端到端响应 < 10 秒（含 AI 生成耗时）；AI 调用超时阈值 8 秒，超时降级提示「分析失败/解梦失败，请稍后重试」。
- **历史记录**：仅返回当前用户自己的记录，按分析时间倒序，分页加载（默认每页 20 条）。

## 九、代码风格

### Python（后端）
- 变量名、函数名：`snake_case`；类名：`PascalCase`。
- 遵循 PEP 8；使用类型注解（Type Hints）；关键函数写 docstring。
- 使用 `uv` 管理依赖与运行。

### JavaScript（前端，ES6）
- 变量名、函数名：`camelCase`；常量：`UPPER_SNAKE_CASE`。
- 使用 `const` / `let`（不用 `var`）、箭头函数、模板字符串、解构赋值。
- 保持原型 HTML 的 DOM 结构与 class 命名，仅按需完善逻辑。

### CSS
- 采用 **BEM** 命名规范（`.block__element--modifier`）。
- 复用原型中的主题 CSS 变量（`:root` 内 `--bg`、`--panel`、`--accent`、`--gold`、`--text` 等），保持深色星空主题风格统一。

## 十、开发工作流

### 环境变量（后端需配置）
- `DEEPSEEK_API_KEY`：DeepSeek API 密钥。
- `SECRET_KEY`：session 签名密钥。

### 常用命令
```bash
# 安装依赖
uv sync

# 启动后端（开发模式）
uv run uvicorn backend.main:app --reload

# 前端：直接在浏览器打开 /frontend 入口，或用静态服务器托管
```

### 约定
- 新增接口时，先在 `/开发文档/` 补充或更新接口文档，保持文档与代码同步。
- 后端接口改动需同步更新前端调用（`code/message/data` 契约）。
- 需求变更先更新 `/需求文档/` 对应文档，再改代码。

## 十一、注意事项

- 《开发文档/技术架构与接口规范.md》中技术栈仍标注为「React + MySQL」，与当前实际技术栈「原生 JS + SQLite」不一致，开发前请以本文件为准，并尽快同步更新该文档。
- 所有生成类内容（星座报告、解梦报告）均需遵守免责声明与「仅供娱乐参考」定位。
