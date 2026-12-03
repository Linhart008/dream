# 星梦智能助手综合验收报告

- 验收日期：2026-12-03（Asia/Singapore）
- 对照基线：`需求文档/PRD.md`、`需求文档/user-stories.md`、`开发文档/api-design.md`、`开发文档/database-design.md`、`开发文档/tasks.md`
- 测试策略：常规自动化用例使用隔离临时 SQLite、随机用户和 Mock DeepSeek；随后按用户授权，对当前本地配置额外做一次真实 DeepSeek 元数据/JSON 验证及一次合成数据星座接口走查。未使用真实用户输入。
- 结果摘要：全量 pytest **74 passed, 1 warning**；本地 HTTP 冒烟 **1 passed**；Python 编译与 6 个 JS 模块语法检查通过；未发现本次验收失败的 PRD 功能。

## 1. 验收编号逐项结果

| 编号 / 需求 | 用例与预期 | 实际与证据 | 结果 | 未验证事项 |
|---|---|---|---|---|
| AC-AUTH-01 / REQ-AUTH-01 | 合法唯一注册成功，提示后切到登录 | API 注册返回 201；临时账号在 Edge 本地页面完成注册并切回登录。`test/api/test_auth.py`、HTTP 冒烟 | 通过 | 无 |
| AC-AUTH-02 / REQ-AUTH-01 | 用户名 3–20 位、仅字母数字下划线；边界外阻止 | 覆盖 3/20 与 2/21 长度、非法字符及大小写不敏感重复 | 通过 | 无 |
| AC-AUTH-03 / REQ-AUTH-01 | 密码 6–20 位、确认一致；错误原因明确 | 覆盖 5/6/20/21 位与不一致；库内为 Argon2id 哈希而非明文 | 通过 | 无 |
| AC-AUTH-04 / REQ-AUTH-01 | 邮箱格式错误、用户名/邮箱重复分别提示 | API 覆盖非法邮箱、规范化邮箱重复及并发唯一约束；冲突码分别验证 | 通过 | 无 |
| AC-AUTH-05 / REQ-AUTH-02 | 登录必填；无效凭据使用相同错误提示 | 空/缺字段被拒；不存在用户与错误密码的状态和响应一致 | 通过 | 无 |
| AC-AUTH-06 / REQ-AUTH-02 | 登录成功进主页，登录/注册入口可切换 | Edge 实测页签切换、真实本地注册及登录进入主页 | 通过 | 无 |
| AC-AUTH-07 / REQ-AUTH-03 | 访客、无效/过期会话及退出后不能访问受保护功能 | API 覆盖 401、无效 Cookie、过期会话惰性删除、logout 撤销；浏览器退出回登录 | 通过 | 无 |
| AC-HOME-01 / REQ-HOME-01 | 主页中心标题及星座、解梦、历史、退出入口可用 | Edge 登录后检查标题、导航和退出；窄屏检查无横向溢出 | 通过 | 无 |
| AC-STAR-01 / REQ-STAR-01 | 所有字段必填，文本裁剪后非空才提交 | API 对每个缺失/空字段逐一拒绝；浏览器空表单阻止请求并定位错误 | 通过 | 无 |
| AC-STAR-02 / REQ-STAR-01 | 日期端点可用，越界/无效日期和非法时间拒绝 | 单元/API 覆盖 1970-01-01、2010-12-31、日期越界/非法及 00:00/23:59；共覆盖全部太阳星座区间 | 通过 | 无 |
| AC-STAR-03 / REQ-STAR-01 | 性别和情感状态仅接受枚举值 | API 对非法性别、情感状态拒绝并返回字段错误 | 通过 | 无 |
| AC-STAR-04 / REQ-STAR-02 | 结果包含太阳星座、性格、三类运势、幸运信息和建议 | Mock 测试通过；另一次真实 DeepSeek 星座 API 返回 201/OK，结构通过 schema，写入一条临时记录后清理 | 通过（Mock + 单次真实调用） | 未做多样本内容质量抽检 |
| AC-STAR-05 / REQ-STAR-02、REQ-NFR-03 | 温暖有趣，健康/运势明确为娱乐而非诊断或预测 | 固定免责声明和提示词约束通过；真实结果结构已通过，但未人工审阅生成文案语气/医疗边界 | 部分验证 | 真实文案语义质量未完整验收，见第 3、7 节 |
| AC-STAR-06 / REQ-STAR-02 | 仅太阳星座，不输出完整星盘结论 | 服务端 schema 校验通过真实结果；太阳星座由服务端计算 | 通过（结构） | 未对真实模型自由文本逐句作越界语义审查 |
| AC-STAR-07 / REQ-NFR-01、REQ-HIST-01 | 展示加载、完整结果或错误；失败不落历史 | UI loading/错误/重试仍由 Edge Mock 验证；真实 API 端到端成功并写入临时记录，失败路径由 Mock API 覆盖 | 部分验证 | 浏览器 UI 到真实 DeepSeek 的整链及真实失败路径未执行 |
| AC-DREAM-01 / REQ-DREAM-01 | 去首尾空白后少于 10 字拒绝，恰好 10 字通过 | 单元/API 覆盖裁剪与 10 字边界；实现的输入上限 5000 字及 5001 拒绝也已验证 | 通过 | 无 |
| AC-DREAM-02 / REQ-DREAM-01 | 梦境时间、性别、年龄、职业、状态、关注点均必填 | API 对各必填字段逐项测试缺失和空白输入 | 通过 | 无 |
| AC-DREAM-03 / REQ-DREAM-01 | 性别/年龄枚举合法，做梦时间不晚于当前 | 单元/API 覆盖所有年龄段、非法枚举、缺时区/未来时间拒绝；浏览器复测动态时间上限 | 通过 | 无 |
| AC-DREAM-04 / REQ-DREAM-02 | 结果含核心寓意及事业、感情、健康角度和建议 | Mock 成功结构校验覆盖必需字段，API 成功响应结构完整 | 通过（Mock） | 真实模型文案未执行 |
| AC-DREAM-05 / REQ-DREAM-02 | 建议 3–5 条；评价为三种规定值之一 | 单元/API 覆盖 3–5 边界、越界数量及非法评价；非法输出不落库 | 通过 | 无 |
| AC-DREAM-06 / REQ-DREAM-02、REQ-NFR-03 | 文案共情，不诊断、不治疗、不作确定性预言 | 固定娱乐免责声明和 prompt 边界存在；结构测试通过 | 部分验证 | 真实模型文案语气/边界未执行，见第 3 节 |
| AC-DREAM-07 / REQ-NFR-01、REQ-HIST-01 | 加载、结果、失败和手动重试正确；失败不建历史 | 浏览器 Mock 验证错误/重试与状态；API 覆盖超时、上游错误、结构错误均不写历史 | 通过（Mock） | 浏览器到真实 DeepSeek 整链未执行 |
| AC-HIST-01 / REQ-HIST-01 | 完整成功结果持久化，包含类型/时间/结果；不保存输入 | 两种分析成功写库；失败不写；本地 HTTP 测试关闭并重启 FastAPI app 后，临时库记录和同一会话仍可读 | 通过 | 无 |
| AC-HIST-02 / REQ-HIST-01、REQ-NFR-02 | 用户只能读本人列表和详情，越权不泄漏记录存在性 | 两个独立测试用户覆盖列表/详情隔离；外部记录 ID 返回与不存在记录相同的 404 行为 | 通过 | 无 |
| AC-HIST-03 / REQ-HIST-02 | 全部、星座、解梦筛选返回正确类型 | API 测试覆盖三种筛选；浏览器 Mock 历史筛选可操作 | 通过 | 无 |
| AC-HIST-04 / REQ-HIST-02 | 每页不超过 20，稳定倒序且分页无遗漏 | 25 条记录跨页验证无重复/遗漏、`created_at DESC, id DESC` 并列排序和页大小 | 通过 | 无 |
| AC-HIST-05 / REQ-HIST-01、REQ-HIST-02 | 可打开已保存结果；不保存或展示原始输入 | API 详情回看成功结果；数据库断言不含原始输入；浏览器详情按文本渲染 | 通过 | 无 |
| AC-NFR-01 / REQ-NFR-01 | 上游预算 8 秒、总截止 10 秒；标准请求目标 ≤10 秒 | Mock 超时/总截止测试通过；真实星座 API 请求成功，注册/登录/分析/清理整个本地冒烟约 2.9 秒 | 部分验证 | 只测一条合成请求，未做真实模型 P95/负载验收 |
| AC-NFR-02 / REQ-NFR-01 | 超时、网络/上游错误给安全提示，不落历史 | Mock 覆盖 timeout、网络错误、429/非成功状态；响应不含上游正文，记录数不变 | 通过 | 无 |
| AC-NFR-03 / REQ-NFR-01 | JSON/字段/类型/枚举/建议数错误视为结构失败 | 星座和解梦 API 覆盖空、截断、非法 JSON、缺字段、错类型、非法枚举/数量；均无历史 | 通过 | 无 |
| AC-NFR-04 / REQ-NFR-01 | 每次提交一次调用；无自动重试，手动重试才再调用 | API 断言错误只调用一次；浏览器延迟提交重复点击仅产生一个请求，用户重试才新增调用 | 通过（Mock） | 无 |
| AC-NFR-05 / REQ-NFR-02 | 密码/密钥/原始提示词不入日志或记录；授权服务端执行 | Argon2id、session token 摘要、日志敏感串断言、分析原始输入不落库；CSRF/Origin、本人归属测试通过；生产源码未发现不安全 HTML sink | 通过 | 未进行第三方渗透测试；本报告不是完整安全认证 |
| AC-NFR-06 / REQ-NFR-03 | 健康/运势/解梦结果带娱乐边界，不伪装诊疗或预言 | 星座/解梦成功结果含服务端固定免责声明；无真实模型文本可供语义审查 | 通过（边界实现） | 真实模型语义/文案抽检未执行 |

## 2. 页面、接口与安全走查

| 检查项 | 预期 | 实际 | 结果 / 证据 |
|---|---|---|---|
| 同源静态页面与 HTTP | FastAPI 可提供页面和静态资源，API 使用统一 envelope | Edge/本地 HTTP 请求 `/`、JS、CSS 成功；本地 HTTP 注册 201、登录/me/分析/历史成功响应和退出后 401；错误测试检查 `{code,message,data}` 与 HTTP 状态 | 通过；`test/integration/test_local_http_smoke.py` |
| 表单与导航 | 页签、保护页面、字段校验和跳转有效 | Edge 158 无头浏览器检查注册/登录、主页、分析入口、历史、退出；窄屏 390×844 的主要页面 `scrollWidth=390` | 通过（手工浏览器走查） |
| 加载/错误/重试/防重复提交 | 加载时按钮禁用；失败可读；手动重试；快速重复操作不重复调用 | 浏览器注入明确标记的临时 Mock fetch 响应，检查星座 loading/双提交一次请求、503 错误与重试；解梦错误/成功结果渲染 | 通过（UI 模拟） |
| 历史空态、筛选和 XSS | 空状态明确；筛选生效；用户内容按文本显示 | 浏览器检查空状态与筛选；`<img ... onerror=...>` 载荷显示为普通文本，未创建 img 元素或执行脚本；生产前端源码无 `innerHTML`/`outerHTML`/HTML 插入 sink 命中 | 通过（UI 模拟 + 静态审查） |
| CSRF、Origin、未登录访问 | 写请求需要 CSRF 和同源来源；保护接口拒绝访客 | API 测试分别拒绝缺失/错误 CSRF、错误 Origin、未登录和无效身份参数；会话身份取服务端 | 通过 |
| 敏感信息 | 响应、日志和版本文件不泄露秘密/密码/原始输入 | 测试确认密码 Argon2id、会话只存摘要、错误正文与日志不含测试密钥/密码/令牌；本轮没有读取或调用聊天中粘贴的凭据 | 通过（本地范围） |
| 浏览器 UI 到分析 API 的整链 | 浏览器表单应通过真实同源 API 使用模型结果 | 浏览器中的分析成功/错误用 fetch 拦截 Mock；真实本地 HTTP 冒烟单独验证 API 与 Mock 模型，不是同一次浏览器端到端 | **未执行**；需在有 Mock 注入/测试模式的浏览器环境补充自动化整链 |

## 3. 未执行、阻塞与限制

- **已执行一次真实 DeepSeek 验证：** 官方 `/models` 返回 200 且包含 `deepseek-flash`；一条最小 JSON completion 返回 200、有效 JSON；随后真实星座 API 返回 201/OK 且 schema 有效。模型响应正文未打印或写日志。解梦真实模型请求、批量性能/质量评估仍未执行。
- 用户把凭据粘贴到了对话中。报告、命令和项目文件均未复制该值；建议在 DeepSeek 控制台撤销并轮换该凭据，再只通过受控本地环境变量配置。不要把它写入文档或日志。
- **部分验证：** AC-STAR-05、AC-DREAM-06、AC-NFR-03/06 的结构、免责声明和错误边界通过；真实星座文本仅验证结构，未人工审阅语气/语义。解梦真实生成文本未执行。
- **执行环境阻塞（已绕过）：** 默认 Windows 沙箱内全量 pytest 因 asyncio 本机 socketpair 限制无输出挂起，已中断本次沙箱进程，并在获准的本机测试执行环境用同一命令成功完成全量回归；不是产品测试失败。该次验收结束时没有留下服务或监听端口；后续本地交付已按第 7 节重新启动服务。
- 有 1 条依赖弃用 warning：Starlette `TestClient` 对 HTTPX 的当前集成将来需要迁移至 `httpx2`；本次 warning 不影响测试通过。
- 未发现 `.git` 仓库，`git status --short` 返回 `fatal: not a git repository`；因此无法提供 Git diff 或工作区改动归属证明。检查期间未覆盖现有文件。
- 未执行第三方渗透测试、真实线上 HTTPS/Secure Cookie 验证，也未验证部署环境的 IP/反向代理/密钥轮换配置。

## 4. 本次发现与修复

| 发现 | 处理 | 回归证据 |
|---|---|---|
| 解梦 `datetime-local` 的最晚时间曾只在页面初始化时设置，页面长时间打开后上限会过期 | 提交前刷新允许的最晚时间，再做表单校验；避免用户输入合法当前时间被旧上限拒绝 | Edge 手工把上限设为前一分钟后提交当前分钟，字段通过；`test/api/test_dream.py` 与全量 pytest |
| 未预期异常存在被测试客户端向外传播、或包含内部细节的风险 | 请求审计中返回统一安全 500 envelope，只记录 request id、路由和错误类别，不记录异常正文 | `test/api/test_auth.py::test_unexpected_error_returns_safe_response_without_logging_exception_text`；全量 pytest |
| Task 3 的测试文件清单引用不存在的 `test/unit/test_deepseek.py` | 更正为实际的 `test/unit/test_constellation.py` 与 `test/api/test_constellation.py`；共享 DeepSeek 失败路径由星座/解梦 API Mock 测试覆盖 | 文件清单与 pytest 测试集合核对 |

## 5. 执行命令与结果

| 命令/操作 | 结果 |
|---|---|
| `& '.conda-env/python.exe' -m pytest -q`（获准本机测试执行环境） | **74 passed, 1 warning**；11.81s |
| `& '.conda-env/python.exe' -m pytest -q test/integration/test_local_http_smoke.py` | **1 passed**；1.57s。真实 loopback HTTP，临时 SQLite、随机用户和 Mock 模型；同一 Python 进程内停止旧 Uvicorn app 后重建 app/server，验证持久化记录和 session，非生产 DB |
| `& '.conda-env/python.exe' -m compileall -q backend test` | exit 0 |
| 对 `frontend/js/*.js` 逐文件执行 `node --check --input-type=module` | 6 个模块全部通过：api、app、auth、constellation、dream、history |
| `rg -n 'innerHTML|outerHTML|insertAdjacentHTML|sqlite3\.|dangerouslySetInnerHTML|console\.(log\|error).*password|logger\..*password|logger\..*token' backend/app frontend` | 0 命中（rg exit 1 表示无匹配）；生产实现使用 SQLAlchemy 和安全文本渲染 |
| `git status --short` | 未执行成功：当前目录不是 Git 仓库 |

## 6. 未决问题与后续最小操作

1. 当前模型已配置为 `deepseek-flash` 且真实星座接口成功。因凭据曾出现在对话中，仍建议轮换后在同一 PowerShell 进程更新环境变量；之后复测并做真实时延/文案质量验收。
2. 浏览器到 FastAPI 的分析端到端当前以两段证据（浏览器 Mock UI + 本机 HTTP Mock API）验收；如需更强覆盖，增加仅测试环境启用的浏览器网络 Mock/本地模型替身，不改变线上业务契约。
3. 依照 PRD 待确认项，在上线前决定未成年人告知、历史保留/删除政策及 DeepSeek 模型版本。

## 7. 用户授权后的真实模型复验（2026-12-03）

- 官方文档当前列出 `deepseek-flash` 和 `deepseek-v4-pro` 等型号；没有不带模型 ID 的通用 API 默认值。本地按用户“用默认”要求选 `deepseek-flash`，仅设在本次服务进程及 README 的本地启动命令中，未把密钥写入文件。[官方模型与价格](https://api-docs.deepseek.com/quick_start/pricing/)、[官方模型列表 API](https://api-docs.deepseek.com/api/list-models/)
- `GET https://api.deepseek.com/models`：HTTP 200；当前凭据可鉴权，列表包含 `deepseek-flash`。只输出状态和可用性布尔值，不输出凭据或完整响应。
- 最小 JSON completion：HTTP 200，`finish_reason=stop`，JSON 校验通过；不含个人信息，不写应用历史。
- 新服务进程已重启并绑定 `127.0.0.1:8000`，PID 17220；API key 从本机环境读取，模型/Base URL 仅在该进程环境设置。
- 真实星座路由：随机临时用户注册 201、登录 200、分析 201/OK、结果 schema 合格并生成一条历史；只清理本次随机用户的 session、用户和记录，确认全部清理。既有用户数据未纳入删除条件。
- 真实解梦路由和真实模型文案质量人工审查仍未执行；后续仍需轮换对话中暴露的凭据。
