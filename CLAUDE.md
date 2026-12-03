# 星梦智能助手项目约束

本文档是项目长期约束的唯一来源。Codex 指令入口 AGENTS.md 只负责指向本文件，不复制规则。

## 产品与规范

- 产品范围和验收以 需求文档/PRD.md 为准，故事以 需求文档/user-stories.md 为准；交互参考 原型图/星梦智能助手-页面原型.html。
- 改动前先阅读相关规范和现有文件。发现需求冲突、缺少权限判断或将改变产品范围时，先提出并等待确认。
- 太阳星座仅作娱乐解读，不得声称提供专业完整星盘。星座、健康和梦境内容不能作为诊断、治疗意见或确定性预测。
- 只有完整且通过结构校验的分析结果可写入历史；不得伪造成功结果。
- 原型中的模拟数据不代表生产数据持久化行为。

## 技术基线

- 前端：原生 HTML、CSS、JavaScript，不引入 React、Vue、构建框架或不必要的前端依赖。
- 后端：Python 3.12、FastAPI、SQLAlchemy 2.0、SQLite；依赖由 uv 锁定，Python 环境由本机 Conda 管理。
- 最小运行时依赖：FastAPI、Uvicorn、SQLAlchemy、aiosqlite、Alembic、HTTPX、email-validator、pwdlib[argon2]。开发测试依赖 pytest、pytest-asyncio；不增加 DeepSeek SDK 或 dotenv 加载器。
- 模型：服务端独立 DeepSeek 客户端，通过 DEEPSEEK_API_KEY、DEEPSEEK_BASE_URL、DEEPSEEK_MODEL 环境变量配置。不得向浏览器暴露密钥或把密钥写入版本控制、日志、测试夹具。
- 数据库文件固定为 backend/star_dream.db；迁移使用 Alembic。测试必须使用独立临时数据库。
- FastAPI 同源托管 frontend；API 统一使用 /api 前缀。不配置无必要的 CORS、Redis、队列、容器或外部存储。
- 业务请求中的用户身份只来自已验证的服务端会话。客户端传来的 user_id 不能用于鉴权或记录归属。
- 数据库外键检查必须在每个 SQLite 连接上启用。密码只存 Argon2id 单向哈希；会话 Cookie 使用安全随机令牌，数据库只存令牌摘要。
- 分析调用遵守每次提交一次上游请求、8 秒上游预算和 10 秒总截止时间；关闭自动重试。错误或结构无效时不保存历史。
- 默认不持久化原始星座/解梦表单、梦境原文或提示词。日志不得包含密码、令牌、密钥、请求正文、梦境、关注点或模型原文。

## 目录基线

- 需求文档/：PRD 和用户故事。
- 原型图/：可交互 HTML 原型；不作为生产前端代码直接挂载。
- 开发文档/：数据库、API、术语和实施任务规范。
- frontend/：生产原生 HTML、CSS、JavaScript。
- backend/app/：FastAPI 应用、路由、配置、数据库、模型、schema 和服务。
- backend/migrations/：Alembic 迁移。
- backend/star_dream.db：本地 SQLite 文件，不提交数据库数据。
- test/：pytest 单元、API 和集成测试。

## 命名与代码风格

- Python 变量、函数、模块和数据库列使用 snake_case；类使用 PascalCase；常量使用 UPPER_SNAKE_CASE。使用类型标注和 SQLAlchemy 2.0 的 Mapped、mapped_column、select 风格，不使用旧版 Query API。
- JavaScript 变量和函数使用 camelCase；类使用 PascalCase。原生模块按功能拆分，统一经 api.js 处理同源 API、凭据、CSRF 和响应 envelope。
- JSON API 字段使用 camelCase；Pydantic 内部字段使用 snake_case，通过显式 alias 映射。API 及错误字段不得依赖前端猜测。
- CSS 采用 BEM：block、block__element、block--modifier；避免无范围的全局样式覆盖。
- 对模型或用户提供的文本使用 textContent 或安全模板，不将其未经转义拼入 innerHTML。
- 文案、字段和枚举以 PRD 为准；新增校验上限必须明确记录，不能静默截断输入。

## 本地环境、运行与测试

在项目根目录的 PowerShell 中操作：

    conda create -n star-dream python=3.12
    conda activate star-dream
    uv pip sync backend/requirements-dev.txt

依赖声明变更后，先更新编译锁定文件，再同步活动 Conda 环境：

    uv pip compile backend/requirements.in --python-version 3.12 -o backend/requirements.txt
    uv pip compile backend/requirements-dev.in --python-version 3.12 -o backend/requirements-dev.txt
    uv pip sync backend/requirements-dev.txt

设置 DeepSeek 变量后运行；密钥值只能在本机安全环境中填写，不要复制到文档或命令历史：

    $env:DEEPSEEK_API_KEY = "<本机设置>"
    $env:DEEPSEEK_BASE_URL = "https://api.deepseek.com"
    $env:DEEPSEEK_MODEL = "<项目明确选择且账户可用的官方模型名>"
    python -m alembic -c backend/alembic.ini upgrade head
    python -m uvicorn app.main:app --app-dir backend --reload

运行全部测试：

    python -m pytest -q

运行单项测试时，使用 test/ 下的具体测试文件或节点。CI 和默认测试不得要求真实 DeepSeek 密钥或调用真实上游；用可控模拟响应覆盖成功、超时、上游异常和结构错误。真实模型时延验收须在明确配置的验收环境单独执行。

## 权限、隐私与安全

- 每个受保护接口都依赖服务端 session；列表、详情、分析写入均从该 session 获取 user_id。
- Cookie 会话使用 HttpOnly、SameSite=Lax、Path=/；生产 HTTPS 设置 Secure。所有写操作校验同源 Origin 和 CSRF token。
- 历史详情对不存在和不属于当前用户的 ID 使用相同的 404 行为，避免泄露记录存在性。
- 密码不记录、不回显、不进入模型输入或分析记录；DeepSeek API 密钥只在后端读取。
- 使用参数化查询和 Pydantic 服务端验证。模型 JSON 必须完整解析并符合对应 schema；不能解析、缺字段、错类型、枚举非法、建议数错误或响应截断时按失败处理。
- 只记录请求 ID、路由模板、HTTP 状态、耗时和经过审查的错误类别；不得记录请求/响应正文、Cookie、Authorization、提示词或模型输出。
- Alembic 是生产 schema 变更的唯一入口。应用启动不得调用 create_all 覆盖迁移；每次非兼容迁移前备份本地或部署数据库。

## 文件与数据安全

- 先检查目标文件、调用方和现有差异；仅修改本任务范围内的文件，保留无关文件和用户数据。
- 未经明确批准，不执行删除、覆盖、重建或清空现有数据库/迁移/用户文件的操作。
- 禁止使用 git reset --hard、git clean -fd、DROP TABLE、删除 SQLite 文件或以 create_all 代替迁移来“修复”状态。
- 需要破坏性数据变更时先说明影响、备份与回滚方案，等待批准；不能因测试失败自行清理真实数据。
- 提交前检查本次修改范围；不得提交密钥、用户数据库、缓存或临时输出。
