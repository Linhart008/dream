# API 设计

- 前端：原生 HTML/CSS/JS，由 FastAPI 同源托管。
- API 前缀：/api
- 内容类型：application/json; charset=utf-8
- 统一成功和错误 envelope：{code, message, data}
- 不启用跨域；静态文件路由放在 /api 路由之后。

## 1. 通用契约

成功响应示例：

    {
      "code": "OK",
      "message": "ok",
      "data": {}
    }

错误响应示例（HTTP 状态码不是 200）：

    {
      "code": "VALIDATION_ERROR",
      "message": "请求参数不符合要求",
      "data": {
        "fields": {
          "birthDate": "日期须在 1970-01-01 至 2010-12-31 之间"
        }
      }
    }

- code 是稳定机器码；message 是可直接展示的安全提示；data 成功时是资源对象，失败时是字段错误或 null。
- API JSON 字段采用 camelCase；Python/Pydantic 内部字段采用 snake_case 并显式配置 alias。
- 登录失败不区分用户名不存在与密码错误。历史详情对不存在与无权访问使用相同 404。
- API 不接受用于授权的 user_id；响应也不返回不必要的邮箱、用户输入或提示词。
- 输入超出明确上限时返回 422，指出字段和限制，不静默截断。
- 当前 PRD 年龄区间与关系状态的 UI 标签均保留原文，包括 en dash；模块/记录类型 API 值为 constellation 和 dream。

## 2. 会话、Cookie 与 CSRF

- GET /api/auth/csrf 发放随机 CSRF token：设置可由同源 JS 读取的 star_dream_csrf Cookie（SameSite=Lax、Path=/、生产 HTTPS 设置 Secure，不设置 HttpOnly），并在 data.csrfToken 返回相同 token。响应设置 Cache-Control: no-store。
- 所有 POST 请求携带 X-CSRF-Token；服务端使用常量时间比较请求头和 CSRF Cookie，并验证 Origin 为当前站点。SameSite=Lax 是额外防线，不替代 CSRF 校验。
- 登录成功发放 star_dream_session Cookie：HttpOnly、SameSite=Lax、Path=/、Max-Age=604800；生产 HTTPS 设置 Secure。本机 HTTP 开发不设置 Secure。
- Cookie 中是 secrets.token_urlsafe(32) 生成的随机令牌；数据库只保存其 SHA-256 摘要。服务端从摘要查 session，再得到用户身份。
- GET /api/auth/me 返回当前用户，不接受 user_id。登出撤销服务端 session，并清除 session 与 CSRF Cookie。
- 默认绝对会话有效期 7 天；过期或撤销的 session 返回 401。

## 3. 字段与校验

### 注册与登录

注册请求字段：

| 字段 | 规则 |
|---|---|
| username | 必填，3–20 ASCII 字母/数字/下划线；大小写不敏感唯一 |
| password | 必填，6–20 字符；按原样比较，不裁剪 |
| confirmPassword | 必填，6–20 字符；须与 password 完全一致 |
| email | 必填，常见邮箱语法；校验和保存前 trim 并转小写，最多 254 字符，唯一。不做邮箱验证/投递探测 |

登录字段 username、password 均必填；凭据错误统一为“用户名或密码错误”。

### 星座分析请求

| 字段 | 规则 |
|---|---|
| birthDate | 必填，YYYY-MM-DD，有效日期；含端点范围 1970-01-01 至 2010-12-31 |
| birthTime | 必填，HH:MM，24 小时制 |
| city | 必填，trim 后非空；最多 100 字符 |
| gender | 必填，男 或 女 |
| relationshipStatus | 必填，单身、恋爱 或 已婚；原型字段 relationship 映射至此 |
| occupation | 必填，trim 后非空；最多 100 字符 |
| focus | 必填，trim 后非空；最多 500 字符；只用于本次测算上下文 |

### 解梦请求

| 字段 | 规则 |
|---|---|
| dream | 必填，trim 后至少 10 字符，最多 5,000 字符 |
| dreamTime | 必填 RFC 3339 带时区时间；前端将 datetime-local 的设备本地值转换为 UTC ISO 8601；服务端拒绝晚于当前 UTC 时间的值 |
| gender | 必填，男 或 女 |
| ageGroup | 必填，18–25、26–35、36–45、46–55 或 56+ |
| occupation | 必填，trim 后非空；最多 100 字符 |
| recentState | 必填，trim 后非空；最多 1,000 字符 |
| focus | 必填，trim 后非空；最多 500 字符；只用于本次解梦上下文 |

以上文本上限是 PRD 允许的请求容量安全默认值，不增加新表单字段或用户必填规则。单次 JSON 请求体最多 32 KiB；拒绝超限输入，不截断。

## 4. 路由

### GET /api/auth/csrf

公开；发放 CSRF Cookie。

HTTP 200：

    {
      "code": "OK",
      "message": "ok",
      "data": { "csrfToken": "随机值" }
    }

### POST /api/auth/register

公开，但要求 CSRF header。注册成功不自动登录，符合 PRD 跳转登录页的要求。

请求：

    {
      "username": "star_user",
      "password": "仅本次请求内存使用",
      "confirmPassword": "仅本次请求内存使用",
      "email": "user@example.test"
    }

HTTP 201：

    {
      "code": "OK",
      "message": "注册成功，请登录",
      "data": { "user": { "id": "UUID", "username": "star_user" } }
    }

密码字段不进入响应、日志、模型调用或任何历史表。重复用户名/邮箱分别返回 409。

### POST /api/auth/login

公开，但要求 CSRF header。凭据错误统一返回 HTTP 401 和相同消息。

请求：

    { "username": "star_user", "password": "本次输入" }

成功响应设置 session Cookie，HTTP 200：

    {
      "code": "OK",
      "message": "登录成功",
      "data": { "user": { "id": "UUID", "username": "star_user" } }
    }

无效凭据：

    {
      "code": "AUTH_INVALID_CREDENTIALS",
      "message": "用户名或密码错误",
      "data": null
    }

HTTP 401；不得透露账号是否存在。

### GET /api/auth/me

需有效 session。无请求体，无 user_id 查询参数。

HTTP 200：

    {
      "code": "OK",
      "message": "ok",
      "data": { "user": { "id": "UUID", "username": "star_user" } }
    }

无有效 session 返回 HTTP 401 AUTH_REQUIRED。

### POST /api/auth/logout

需 CSRF header。若存在有效 session，服务端撤销该 session；无 session、过期 session 或重复请求也清除 Cookie 并返回成功，HTTP 200：

请求体为空。

    { "code": "OK", "message": "已退出", "data": null }

登出后旧 Cookie 再请求任何受保护接口均返回 401。

### POST /api/analysis/constellation

需有效 session 和 CSRF header。请求字段见星座分析表，不含 user_id。服务端重复校验，不调用完整星盘能力。

请求体：

    {
      "birthDate": "2000-08-05",
      "birthTime": "09:30",
      "city": "上海",
      "gender": "女",
      "relationshipStatus": "单身",
      "occupation": "设计师",
      "focus": "事业发展"
    }

HTTP 201：

    {
      "code": "OK",
      "message": "分析完成",
      "data": {
        "id": "UUID",
        "type": "constellation",
        "createdAt": "2026-12-03T08:00:00Z",
        "result": {
          "sunSign": "狮子座",
          "personality": "温暖的性格描述",
          "careerOutlook": "温和的事业建议",
          "loveOutlook": "温和的感情建议",
          "healthNote": "轻松的健康提醒",
          "luckyColor": "海盐青",
          "luckyNumber": "6",
          "advice": "可执行的小建议",
          "disclaimer": "仅供娱乐，不构成诊断或确定性预测。"
        }
      }
    }

免责声明由服务端固定注入，不依赖模型自行记得添加。只有模型 JSON 完整解析、输出 schema 校验和数据库提交均成功后，才返回成功。

### POST /api/analysis/dream

需有效 session 和 CSRF header。请求字段见解梦输入表。dreamTime 由浏览器本地时间转为 UTC RFC 3339 后发送；服务端转 UTC 与当前时刻比较。原始梦境与其他输入只驻留本次请求处理内存。

请求体：

    {
      "dream": "我在海边看见一轮明亮的月亮",
      "dreamTime": "2026-12-02T16:00:00Z",
      "gender": "男",
      "ageGroup": "26–35",
      "occupation": "教师",
      "recentState": "最近工作节奏较快",
      "focus": "工作与休息"
    }

HTTP 201：

    {
      "code": "OK",
      "message": "分析完成",
      "data": {
        "id": "UUID",
        "type": "dream",
        "createdAt": "2026-12-03T08:00:00Z",
        "result": {
          "coreMeaning": "温暖共情的核心寓意",
          "careerAngle": "事业角度解读",
          "loveAngle": "感情角度解读",
          "healthAngle": "健康角度提醒",
          "suggestions": ["建议一", "建议二", "建议三"],
          "overallRating": "普通",
          "overallComment": "不把梦境视为预言的整体评价",
          "disclaimer": "仅供娱乐，不构成诊断或确定性预测。"
        }
      }
    }

overallRating 仅接受 好梦、普通、需要注意；suggestions 必须为 3–5 个非空字符串。

### GET /api/history

需有效 session。

请求示例：GET /api/history?type=constellation&page=1&pageSize=20。GET 无请求体。

| 参数 | 默认 | 规则 |
|---|---|---|
| type | all | all、constellation、dream |
| page | 1 | 整数且 ≥1 |
| pageSize | 20 | 整数 1–20 |

HTTP 200：

    {
      "code": "OK",
      "message": "ok",
      "data": {
        "items": [
          {
            "id": "UUID",
            "type": "dream",
            "createdAt": "2026-12-03T08:00:00Z",
            "result": {}
          }
        ],
        "page": 1,
        "pageSize": 20,
        "totalItems": 1,
        "totalPages": 1,
        "sort": "createdAt:desc,id:desc"
      }
    }

items 只含当前用户记录；空结果使用 items:[]、totalItems:0、totalPages:0。时间戳以 UTC 返回，浏览器本地化显示。

### GET /api/history/{recordId}

需有效 session。UUID 必须属于当前用户；GET 无请求体，成功返回与列表项相同的 envelope：

    {
      "code": "OK",
      "message": "ok",
      "data": {
        "id": "UUID",
        "type": "constellation",
        "createdAt": "2026-12-03T08:00:00Z",
        "result": {}
      }
    }

不存在与他人记录都返回 HTTP 404 HISTORY_NOT_FOUND。

## 5. 错误码和 HTTP 状态

| HTTP | code | 使用条件 | message |
|---|---|---|---|
| 401 | AUTH_REQUIRED | 无效、过期或已撤销 session | 请先登录 |
| 401 | AUTH_INVALID_CREDENTIALS | 登录凭据无效 | 用户名或密码错误 |
| 403 | CSRF_FAILED | CSRF token 或 Origin 校验失败 | 请求无法验证，请刷新页面后重试 |
| 404 | HISTORY_NOT_FOUND | 记录不存在或不属于当前用户 | 未找到该历史记录 |
| 409 | USERNAME_TAKEN | 用户名大小写不敏感重复 | 用户名已存在 |
| 409 | EMAIL_TAKEN | 规范化邮箱重复 | 邮箱已注册 |
| 422 | VALIDATION_ERROR | 请求字段、格式、范围或长度错误 | 请求参数不符合要求 |
| 502 | AI_INVALID_RESPONSE | 空/非法 JSON、schema 不符、截断或输出不完整 | 暂时无法读取分析结果，请稍后重试 |
| 503 | AI_UNAVAILABLE | 网络错误、限流、上游非成功响应或服务未配置 | 分析服务暂不可用，请稍后重试 |
| 504 | AI_TIMEOUT | 上游或整个分析处理超过截止时间 | 分析超时，请稍后重试 |
| 500 | INTERNAL_ERROR | 未预期服务端错误 | 服务暂时不可用，请稍后重试 |

错误 envelope 一律含 code、message、data；不能把堆栈、DeepSeek 响应正文、密钥或模型原文放入响应。

## 6. DeepSeek 调用与结果校验

- 独立服务从 DEEPSEEK_API_KEY、DEEPSEEK_BASE_URL、DEEPSEEK_MODEL 读取配置。官方 OpenAI 格式 Base URL 为 https://api.deepseek.com；BASE_URL 可用此官方值作缺省值。MODEL 必须由部署配置明确提供，不在代码中猜测默认值。
- 非流式调用 POST {BASE_URL}/chat/completions，使用 Authorization: Bearer 服务端密钥，stream=false；按当前官方 Chat Completions schema 设置 thinking 为 {"type":"disabled"}，关闭默认思考以控制时延。JSON body 设 response_format 为 {"type":"json_object"}，并在 system prompt 中包含 json 一词和完整目标 JSON 示例；以 max_tokens=1800 作为初始输出上限，验收后再依据实测调整。
- 上游预算 8 秒，整次分析从服务端入口起 10 秒。使用异步请求的可取消截止时间；关闭所有 SDK/HTTP 客户端自动重试，每次用户提交最多一次上游请求。
- 必须检查 HTTP 成功状态、响应 JSON、choices[0].message.content 非空、finish_reason 为 stop，再解析模型 content 并用对应 Pydantic 结果模型校验。
- 星座模型 JSON 必须有性格、事业/感情/健康、幸运色/数字和建议；模型 schema 不含 `sunSign` 与 `disclaimer`。服务端仅根据出生日期的常见日历区间确定太阳星座，并将 `sunSign` 注入 API/历史结果；免责声明由服务端固定加入。这样保留公开响应契约，同时避免模型猜测星座。解梦结果必须有核心寓意、事业/感情/健康、3–5 条建议和规定整体评价。
- 模型 JSON 模式只协助生成合法 JSON，不替代应用 schema 校验；空白 content、缺字段、错类型、错误枚举、建议数错误或 length 截断都按 AI_INVALID_RESPONSE 处理，不重试、不入库。
- 先获得并验证模型结果，再创建记录并提交。任何 AI 或数据库失败都不返回伪成功；失败分析不写记录。
- 默认测试注入模拟 transport，不访问真实 API。上游 HTTP 状态仅用于归类；日志不得写响应正文或请求输入。

## 7. 配置与官方参考

- DEEPSEEK_API_KEY：必填秘密，仅在服务端进程环境中读取。
- DEEPSEEK_BASE_URL：可选，默认 https://api.deepseek.com。
- DEEPSEEK_MODEL：必填；部署者应选择当前官方文档列出且账户可用的模型。
- 建议 runtime 直接依赖：FastAPI、Uvicorn、SQLAlchemy、aiosqlite、Alembic、HTTPX、email-validator、pwdlib[argon2]；开发依赖 pytest、pytest-asyncio。模型调用使用 HTTPX，不额外引入 DeepSeek SDK；环境变量通过 Python 标准库读取，不添加 dotenv 加载器。
- 参考：[DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/)、[DeepSeek JSON Output](https://api-docs.deepseek.com/guides/json_mode/)、[DeepSeek Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing/)。

官方文档当前展示 deepseek-flash 与 deepseek-v4-pro；模型名称和可用性会变化，因此只在部署配置中选择，不能把其中任何名称写成代码默认值。JSON Output 文档要求 prompt 包含 JSON 指令和目标示例，并提示空白输出或 max_tokens 截断仍须由客户端处理。
