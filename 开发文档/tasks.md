# 星梦智能助手实施任务与需求追溯

- 依据：需求文档/PRD.md、需求文档/user-stories.md、原型图/星梦智能助手-页面原型.html。
- 本文件记录实施拆解与实际执行结果；状态和测试结果只按已执行证据更新。
- 任务顺序：基础设施/数据库 → 认证纵向功能 → 星座纵向功能 → 解梦纵向功能 → 历史记录 → 综合测试。

## 1. 全量需求追溯矩阵

| 需求 | 原型对应 | 前端交付 | API 交付 | 数据库交付 | 任务/验收编号 |
|---|---|---|---|---|---|
| REQ-AUTH-01 注册 | 登录/注册页签、用户名/密码/确认/邮箱 | 注册校验、提示、成功切回登录 | POST auth/register；422 字段错误、409 唯一冲突 | users，用户名/邮箱唯一，password_hash | Task 2；AC-AUTH-01–04 |
| REQ-AUTH-02 登录与切换 | 登录表单和页签 | 必填、统一失败消息、登录后主页 | POST auth/login、GET auth/me | users、sessions | Task 2；AC-AUTH-05–06 |
| REQ-AUTH-03 退出和保护 | 导航退出、受保护页面 | 清会话后回登录 | POST auth/logout；受保护接口鉴权 | sessions 撤销 | Task 2；AC-AUTH-07 |
| REQ-HOME-01 主页 | 标题和星座/解梦/历史/退出入口 | 同源主页导航 | GET auth/me 提供当前用户；无额外主页业务 API | 无新增业务表 | Task 2；AC-HOME-01 |
| REQ-STAR-01 输入与校验 | 日期、时间、城市、性别、情感状态、职业、关注点 | 对原型表单实施同规则校验 | POST analysis/constellation；Pydantic 再校验 | 原始输入不保存 | Task 3；AC-STAR-01–03 |
| REQ-STAR-02 结果 | 太阳星座、运势、幸运信息和建议 | 完整结果与固定娱乐说明 | 返回 ConstellationResult | 成功结果存 constellation_records | Task 3；AC-STAR-04–06 |
| REQ-DREAM-01 输入与校验 | 梦境、时间、性别、年龄、职业、近期状态、关注点 | 保持原型字段，时间转换 RFC 3339 | POST analysis/dream；Pydantic 再校验 | 原始输入不保存 | Task 4；AC-DREAM-01–03 |
| REQ-DREAM-02 结果 | 寓意、角度、建议、整体评价 | 完整结果与固定娱乐说明 | 返回 DreamResult | 成功结果存 dream_records | Task 4；AC-DREAM-04–06 |
| REQ-HIST-01 个人记录与持久化 | 个人列表和详情 | 成功分析后刷新列表，打开对应结果 | GET history、GET history/{recordId} | 两记录表均 user_id 外键；仅保留 result_json | Task 3/4/5；AC-HIST-01/02/05 |
| REQ-HIST-02 筛选分页排序 | 全部/星座/解梦、分页、倒序 | 同步 URL 查询或当前页状态 | GET history 的 type/page/pageSize | user_id、created_at、id 复合索引 | Task 5；AC-HIST-03/04 |
| REQ-NFR-01 时延与模型错误 | 加载、超时/上游/结构错误、手动重试 | 不伪造结果，不自动重复请求 | AI 8 秒、服务总截止 10 秒；统一错误码 | 仅完整验证成功结果入库 | Task 3/4/6；AC-NFR-01–04 |
| REQ-NFR-02 隐私与凭据 | 不显示秘密；只呈现个人结果 | 不将 user_id 当权限依据 | session、CSRF、归属校验、无敏感错误正文 | 哈希与最小化记录 | Task 1/2/5/6；AC-NFR-05 |
| REQ-NFR-03 内容边界 | 免责声明、温暖/共情语气 | 固定免责声明常显 | Prompt 约束 + schema 校验 + 服务端免责声明 | 保存带免责声明的校验结果 | Task 3/4/6；AC-STAR-05/06、AC-DREAM-06、AC-NFR-06 |

## 2. 用户故事追溯

| 用户故事 | 需求/验收 | 负责任务 |
|---|---|---|
| US-VIS-01 注册新账号 | REQ-AUTH-01；AC-AUTH-01–04 | Task 2 |
| US-VIS-02 登录并切换注册入口 | REQ-AUTH-02；AC-AUTH-05–06 | Task 2 |
| US-VIS-03 受保护页面访问控制 | REQ-AUTH-03、REQ-NFR-02；AC-AUTH-07、AC-HIST-02 | Task 2、5、6 |
| US-USER-01 使用主页和结束会话 | REQ-HOME-01、REQ-AUTH-03；AC-HOME-01、AC-AUTH-07 | Task 2 |
| US-USER-02 获取太阳星座娱乐解读 | REQ-STAR-01/02、REQ-NFR-01/03；AC-STAR-01–07、AC-NFR-01–04/06 | Task 3、6 |
| US-USER-03 获取共情式解梦 | REQ-DREAM-01/02、REQ-NFR-01/03；AC-DREAM-01–07、AC-NFR-01–04/06 | Task 4、6 |
| US-USER-04 查看个人分析历史 | REQ-HIST-01/02、REQ-NFR-02；AC-HIST-01–05、AC-NFR-05 | Task 5、6 |
| US-USER-05 从任一入口安全退出 | REQ-AUTH-03；AC-AUTH-07 | Task 2、6 |

## 3. 实施任务

### Task 1：基础设施与数据库

**依赖：** 无。

**需求：** REQ-NFR-02、REQ-HIST-01/02 的数据库和隐私基础。

**文件范围：**

- 创建 backend/requirements.in、backend/requirements.txt、backend/requirements-dev.in、backend/requirements-dev.txt。
- 创建 backend/app/main.py、backend/app/core/config.py、backend/app/db/base.py、backend/app/db/session.py。
- 创建 backend/app/models/user.py、session.py、constellation_record.py、dream_record.py。
- 创建 backend/alembic.ini、backend/migrations/。
- 创建 test/conftest.py、test/unit/test_database.py。
- 创建或更新 .gitignore，仅排除密钥文件、数据库文件和缓存；不得修改无关忽略规则。

**验收：**

- Conda + uv 可安装锁定依赖；配置读取 DeepSeek 环境变量且不会回显秘密。
- Alembic 初始迁移创建 users、sessions、constellation_records、dream_records 和约束/索引。
- 每个 SQLite 连接开启外键检查；临时数据库验证外键拒绝孤儿记录。
- 应用不在启动时 create_all；测试不触碰 backend/star_dream.db。

**检查命令：**

    uv pip compile backend/requirements.in --python-version 3.12 -o backend/requirements.txt
    uv pip compile backend/requirements-dev.in --python-version 3.12 -o backend/requirements-dev.txt
    uv pip sync backend/requirements-dev.txt
    python -m alembic -c backend/alembic.ini upgrade head
    python -m pytest -q test/unit/test_database.py

### Task 2：认证纵向功能

**依赖：** Task 1。

**需求：** REQ-AUTH-01/02/03、REQ-HOME-01。

**文件范围：**

- backend/app/api/auth.py、backend/app/core/security.py、backend/app/schemas/auth.py、backend/app/services/auth.py。
- frontend/index.html、frontend/css/app.css、frontend/js/api.js、frontend/js/auth.js、frontend/js/app.js。
- test/api/test_auth.py、test/unit/test_security.py。

**验收：**

- 注册按 PRD 验证字段，邮箱规范化，重复用户名/邮箱分别返回 409，密码使用 Argon2id。
- 登录失败统一返回“用户名或密码错误”；成功发放随机 session Cookie。
- GET me 以服务端 session 返回身份；退出撤销 session；访客请求主页/分析/历史被拒绝。
- 写操作校验 CSRF 和同源 Origin；用户身份从 session 取得。
- 登录/注册/主页导航按原型可操作，主页标题和四个入口齐全。

**检查命令：**

    python -m pytest -q test/unit/test_security.py test/api/test_auth.py

### Task 3：星座纵向功能

**依赖：** Task 1、Task 2。

**需求：** REQ-STAR-01/02、REQ-NFR-01/03。

**文件范围：**

- backend/app/api/analysis.py、backend/app/schemas/constellation.py、backend/app/services/deepseek.py、backend/app/services/constellation.py。
- backend/app/models/constellation_record.py。
- frontend/js/constellation.js、frontend/index.html、frontend/css/app.css。
- test/unit/test_constellation.py、test/api/test_constellation.py。

**验收：**

- 日期含端点范围、时间、文本、性别和情感状态服务端校验均符合 PRD。
- DeepSeek JSON 经完整解析和 Pydantic 校验；结果包含全部太阳星座字段，固定免责声明不依赖模型输出。
- 失败显示对应友好错误，无自动重试、无历史记录；手动重提才发起下一次请求。
- 只在验证后成功提交 constellation_records；user_id 来自 session，输入字段不入库。

**检查命令：**

    python -m pytest -q test/unit/test_constellation.py test/api/test_constellation.py

### Task 4：解梦纵向功能

**依赖：** Task 1、Task 2、Task 3 的共享 DeepSeek client。

**需求：** REQ-DREAM-01/02、REQ-NFR-01/03。

**文件范围：**

- backend/app/schemas/dream.py、backend/app/services/dream.py、backend/app/models/dream_record.py。
- backend/app/api/analysis.py。
- frontend/js/dream.js、frontend/index.html、frontend/css/app.css。
- test/api/test_dream.py。

**验收：**

- 去首尾空白后恰好 10 字通过，不足 10 字失败；所有其他必填字段和规定枚举均服务端校验。
- 接口只接受带时区 RFC 3339 dreamTime；拒绝未来值并与 UTC 当前时刻比较。
- DreamResult 包含核心寓意、三个角度、3–5 条建议和三种允许评价之一；免责声明由服务端固定加入。
- 超时、上游和结构错误不保存；只有完整校验成功后写 dream_records。

**检查命令：**

    python -m pytest -q test/api/test_dream.py

### Task 5：历史记录

**依赖：** Task 1、Task 2、Task 3、Task 4。

**需求：** REQ-HIST-01/02、REQ-NFR-02。

**文件范围：**

- backend/app/api/history.py、backend/app/schemas/history.py、backend/app/services/history.py。
- frontend/js/history.js、frontend/index.html、frontend/css/app.css。
- test/api/test_history.py。

**验收：**

- 全部、constellation、dream 筛选正确；每页不超过 20 条。
- 两表合并查询按 created_at DESC、id DESC 稳定排序，无分页重复或遗漏。
- 列表和详情均强制当前 session user_id；用户 A 无法读取 B 的记录，外部不区分不存在与越权。
- 历史详情可重新打开同一校验结果；空状态有明确定义；不保存原始输入。

**检查命令：**

    python -m pytest -q test/api/test_history.py

### Task 6：综合测试与验收

**依赖：** Task 1–5。

**需求：** 全部 REQ 和 AC；重点 REQ-NFR-01/02/03。

**文件范围：**

- test/unit/、test/api/、test/integration/ 中的跨模块测试与固定模拟响应。
- 开发文档中对应行为或配置错误时，更新本项目规范；不顺带扩大产品范围。

**验收：**

- 按 AC-AUTH-01–07、AC-HOME-01、AC-STAR-01–07、AC-DREAM-01–07、AC-HIST-01–05、AC-NFR-01–06 逐项记录通过/不适用/阻塞及证据。
- 模型测试覆盖成功、空 content、截断、非法 JSON、缺字段、错类型、错误枚举、建议数越界、超时、网络错误和上游非成功状态；全部测试不调用真实 DeepSeek。
- 验证失败无历史、成功仅新增一条记录、跨用户列表/详情隔离、退出后原 Cookie 失效。
- 默认 CI 运行全量模拟测试；真实模型 10 秒目标仅在显式配置、受控且不记录输入输出的验收环境测量，不在默认 CI 暴露密钥。
- 浏览器手工验证同源静态页面、窄屏、注册/登录、两类分析、历史、退出及错误提示。

**检查命令：**

    python -m pytest -q
    python -m alembic -c backend/alembic.ini upgrade head
    python -m uvicorn app.main:app --app-dir backend --reload

## 4. 实施完成定义

- PRD 与用户故事中每个 REQ、AC 和 US 均在本文件有对应的前端/API/数据库（适用时）和任务。
- 错误状态使用约定 HTTP 状态及 {code,message,data}，没有前端猜测。
- 所有上游成功、超时、异常、结构错误和历史写入行为均由可控测试覆盖。
- 原型所用 mock 结果不混入正式运行逻辑；不以固定模拟结果代替模型失败响应。
- 数据库迁移前后保留数据；没有未经批准的产品范围变化。

## 5. 保留的上线前产品决策

按 PRD 原样保留、不在技术设计中替用户决策：

- 1970–2010 出生日期范围覆盖未成年人，是否增加额外告知或访问规则。
- 历史结果保留期限、用户删除能力和数据删除流程。
- 实际部署时选择哪个当前可用的 DeepSeek 模型，以及账户/区域可用性。

## 6. 执行记录

| 任务 | 状态 | 实际执行与验证结果 |
|---|---|---|
| Task 1：基础设施与数据库 | 已完成 | 通过本机 Conda 脚本离线创建工作区 `.conda-env`（Python 3.12.13），uv 生成 runtime/dev 锁文件并同步开发依赖；完成配置读取、统一响应/错误 envelope、FastAPI 静态托管入口、SQLAlchemy 2.0 模型、SQLite 外键与 busy timeout、Alembic 初始迁移、密钥/数据库忽略规则和 README。执行 `& '.conda-env/python.exe' -m pytest -q test/unit/test_database.py test/unit/test_security.py test/api/test_auth.py` 共 **9 passed**，其中数据库/安全基础模块 4 项；迁移检查使用 pytest 临时库，未创建或触碰正式数据库。 |
| Task 2：认证纵向功能 | 已完成 | 完成同源登录/注册/主页骨架、前后端字段校验、大小写不敏感用户名与规范化邮箱唯一性、Argon2id、随机会话令牌摘要、CSRF/Origin 校验、会话鉴权/撤销和安全 Cookie。执行 `python -m pytest -q test/unit/test_database.py test/unit/test_security.py test/api/test_auth.py`（通过 `.conda-env/python.exe`）结果 **9 passed**；覆盖注册、冲突、统一登录失败、访客 401、CSRF、退出、身份不信任客户端 user_id 和原生页面入口。 |
| Task 3：星座纵向功能 | 已完成 | 完成日期/时间/城市/性别/情感状态/职业/关注点校验，服务端太阳星座边界计算，独立 DeepSeek HTTPX 服务、8 秒上游/10 秒总截止、结构校验、失败分类和仅成功写库；补齐前端表单、校验、加载/结果/错误/手动重试。API 输出不变，更新 API 文档说明 `sunSign` 与免责声明由服务端注入。执行 `python -m pytest -q test/unit/test_constellation.py test/api/test_constellation.py`（`.conda-env/python.exe`）**10 passed**；另执行 Task 1–3 回归命令 **19 passed**。所有模型交互均为 MockTransport。 |
| Task 4：解梦纵向功能 | 已完成 | 完成 dream 去首尾空白/10–5000 字符、RFC 3339 带时区与未来时间校验、性别/年龄区间及其他必填字段；复用 DeepSeek 结构校验、错误分类、一次请求/无自动重试、10 秒总截止及认证后成功写库；前端实现本地时间转 UTC、字段校验、加载/结果/失败/人工重试和安全渲染。执行 `& '.conda-env/python.exe' -m pytest -q test/unit/test_dream.py test/api/test_dream.py` **8 passed**；覆盖 10 字符边界、超短/未来/无时区/枚举、模型建议数/类型错误、截止时间及失败不落库。 |
| Task 5：历史记录 | 已完成 | 完成仅按当前 session 查询的两表合并、类型筛选、1–20 条分页、createdAt/id 双倒序、详情同 404 归属保护、Z 时间戳及本人空状态；前端按进入页面时拉取数据、筛选翻页、查看详情并安全渲染，不触发模型调用。执行 `python -m pytest -q test/api/test_history.py`（`.conda-env/python.exe`）**3 passed**；覆盖空状态、25 条跨页无重复、类型筛选、排序、详情隔离、退出 401 及不调用模型。 |
| Task 6：综合测试与验收 | 已完成（模拟模型与本机浏览器；历史结果） | 原实施检查全量 `pytest -q` 为 **36 passed, 1 warning**。本次扩展验收结果、未执行项及最新 74 项回归见 §7 与 [test-report.md](test-report.md)；两次记录各自保留，不把历史结果当作本次结果。 |

### Task 6 验收编号核对

| 验收编号 | 结果 | 证据与限制 |
|---|---|---|
| AC-AUTH-01–07 | 通过 | API 测试覆盖格式、确认密码、重复用户名/邮箱、统一登录错误、CSRF、并发唯一约束、会话撤销；Edge 实测页签、注册切回登录、登录、退出。 |
| AC-HOME-01 | 通过 | Edge 登录后检查主页标题、星座/解梦/历史入口和退出操作。 |
| AC-STAR-01–03 | 通过 | Pydantic/API 与浏览器分别检查必填字段、日期/时间/文本及枚举；太阳星座边界由单元测试覆盖。 |
| AC-STAR-04–07 | 通过（Mock AI） | MockTransport 成功结构、后端计算星座、持久化、失败不落库、模型字段/枚举错误、加载/超时/重试路径均有测试；Edge 实测未配置模型时显示友好错误和人工重试入口。措辞风格由系统提示约束，未对真实模型文案作现场验收。 |
| AC-DREAM-01–03 | 通过 | 单元/API 测试覆盖去空白后 10 字符边界、时间/未来值、必填字段及性别/年龄枚举；Edge 实测空表单提示。 |
| AC-DREAM-04–07 | 通过（Mock AI） | API Mock 覆盖完整结构、3–5 条建议、评价枚举、成功持久化和失败不落库；Edge 实测服务错误与重试入口。共情语气由系统提示约束，未对真实模型文案作现场验收。 |
| AC-HIST-01–05 | 通过（Mock AI） | API 测试覆盖两类成功记录、原始输入不保存、本人归属、越权详情同 404、类型筛选、稳定倒序/分页；Edge 实测本人空状态。 |
| AC-NFR-01 | 实现与模拟验收通过；真实时延待测 | 8 秒上游超时及 10 秒总截止有测试；真实 DeepSeek 未配置/未授权网络调用，因此不能报告真实模型完整响应时延。 |
| AC-NFR-02–04 | 通过（Mock AI） | 覆盖超时、网络和上游错误、JSON/结构错误、友好状态、失败无记录、单次上游调用且不自动重试。 |
| AC-NFR-05 | 通过 | Argon2id 与会话令牌仅存摘要；成功历史不包含原始表单；Mock AI 错误测试检查密钥/模型内容不泄漏，新增未处理异常测试确保请求日志不写错误细节、API 只返回安全 500 envelope。 |
| AC-NFR-06 | 通过 | 两类结果由服务端固定加入娱乐边界免责声明；提示词限制健康/运势措辞，PRD 范围外内容没有加入。 |

**执行命令及环境备注：**

- `& '.conda-env/python.exe' -m pytest -q` → **36 passed, 1 warning**（Starlette 提示 HTTPX TestClient 的未来弃用；当前测试通过）。
- `Get-Content frontend/js/*.js -Raw | node --input-type=module --check` 的等价逐文件检查 → 全部 JS 语法通过（Node 24）。
- 本机同源 HTTP / Edge 走查仅使用 `127.0.0.1`、临时账号和临时库；临时浏览器和数据库已清理。
- Windows 默认沙箱会阻塞 asyncio 所需的本地 socketpair，因此 pytest/loopback 验收在授权的本机测试执行环境运行；DeepSeek 真实时延和模型文案未验证。

**环境备注：** 本执行环境的 Conda `conda.exe` 因 Windows DLL 重定位错误无法启动；等价的本机 `conda-script.py` 可运行。工作区默认沙箱阻止 Windows asyncio 初始化所需的本地 socketpair，pytest 在授权的本机测试执行环境中运行；不调用公网模型。

## 7. 本次综合验收补充（2026-12-03）

- 最新 `& '.conda-env/python.exe' -m pytest -q`：**74 passed, 1 warning**；唯一 warning 为 Starlette TestClient 与 HTTPX 的未来弃用提示。
- `test/integration/test_local_http_smoke.py`：**1 passed**。使用临时 SQLite、随机用户和 MockTransport，经真实 loopback HTTP 验证同源静态资源、注册/登录/鉴权、分析写入、历史读取、重建 FastAPI app/server 后同一 session 与记录仍在、退出后撤销。没有调用真实 DeepSeek。
- `compileall -q backend test` 通过；6 个 frontend JS 模块逐文件 Node ES module 语法检查通过。Edge 158 手工检查认证页签、登录后导航、两类表单校验/加载/错误/重试、历史空状态/筛选、退出、XSS 文本渲染和 390px 窄屏布局。
- 已补充测试：注册/认证边界与过期会话、所有分析必填字段和枚举、全太阳星座区间、解梦年龄/文本边界、错误/截断/错 schema/超时/上游错误不写历史、外键孤儿拒绝、真实 loopback 持久化重启。
- 本次修复：提交解梦表单前刷新 `datetime-local` 最晚时间，避免长时间打开页面后时限过期；未预期服务端异常统一为不含内部细节的 500 envelope。另将 Task 3 过期的测试文件路径修正为当前实际文件。
- 首轮综合验收时未执行真实 DeepSeek 调用。用户随后授权后，已验证官方 `/models` 认证、`deepseek-flash` 可用、一次最小 JSON completion 成功，以及一次真实星座 API 201/OK 且结果 schema 合格；真实星座合成请求链整体约 2.9 秒。真实解梦、模型文案语义/质量评审、真实模型 P95/负载仍待验收，详见 §8 和 [test-report.md](test-report.md)。
- 浏览器中的分析结果/错误通过临时 fetch Mock 验证，API 则通过本地 HTTP + MockTransport 验证；浏览器页面到真实模型的完整链路未执行。未发现自动化浏览器回归脚本，当前 UI 证据为本次手工 Edge 走查。
- 默认沙箱执行 pytest 受 Windows asyncio socketpair 限制，授权本机测试环境重跑成功；不是产品测试失败。当前目录没有 Git 仓库，无法提供 `git status`/diff。
- 逐条 AC、预期/实际、状态、证据和其余未验证事项见 [test-report.md](test-report.md)。本次发现与功能覆盖缺口均记录在该报告第 3、4、6 节。

## 8. DeepSeek 配置与真实接口复验（2026-12-03）

- 官方模型列表确认当前凭据有效且有 `deepseek-flash`；项目官方模型文档当前列出该 ID。代码仍要求显式 `DEEPSEEK_MODEL`，本机启动命令设置 `deepseek-flash`，未硬编码为应用 fallback。
- 服务只在本机环境进程中读取 API key；没有写入 `.env`、README 或代码。启动进程 PID 17220 绑定 `127.0.0.1:8000`；Base URL 为官方 `https://api.deepseek.com`。
- 一次 metadata 请求、一条最小 JSON completion 和一条真实星座接口请求通过。真实接口测试使用随机合成账号/输入，状态为注册 201、登录 200、分析 201/OK；schema 验证后只写临时历史，随后清理该测试用户、session 和记录，保留验收前已有账号。
- 解梦真实请求、模型文案质量评审和负载/P95 时延未执行。该 key 曾出现在对话中，建议轮换后在本机环境更新；任何测试均不打印 key 或模型正文。
