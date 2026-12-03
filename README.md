# 星梦智能助手

星梦智能助手是一个原生 HTML/CSS/JavaScript + FastAPI 的同源 Web MVP，提供注册/登录、太阳星座娱乐解读、温暖共情的梦境解读和个人历史记录。

星座、健康与梦境内容仅供娱乐，不提供专业完整星盘、医疗诊断、治疗意见或确定性预测。没有配置 DeepSeek 环境变量时，分析接口会返回明确的服务不可用错误，不会生成伪结果。

源码结构、环境配置和完整本地部署说明见[项目源码与本地部署手册](开发文档/项目源码与本地部署手册.md)。

## 环境与依赖

项目使用 Python 3.12 Conda 环境，运行时和开发依赖分别由 `backend/requirements.txt`、`backend/requirements-dev.txt` 固定。命令从仓库根目录的 PowerShell 执行。

首次初始化时，只有在 `star-dream` Conda 环境不存在时才创建：

```powershell
conda create -n star-dream python=3.12
conda activate star-dream
uv --cache-dir .uv-cache pip sync --python "$env:CONDA_PREFIX\python.exe" backend/requirements-dev.txt
```

已有 Conda 环境时跳过创建步骤。若工作区已有 `.conda-env`，直接复用并同步，不要再创建另一个环境：

```powershell
uv --cache-dir .uv-cache pip sync --python '.conda-env\python.exe' backend/requirements-dev.txt
```

`.conda-env`、`.uv-cache`、SQLite 数据库和真实 `.env` 均已加入忽略规则。uv 默认缓存不可写时，使用上面的项目本地 `.uv-cache` 参数；不要修改全局 uv 配置。

## 数据库与启动

数据库固定为 `backend/star_dream.db`。先查看当前 revision，再执行 Alembic 前向迁移；数据库尚不存在时，迁移会安全创建文件和 schema。不要删除数据库来“重置”。

```powershell
& '.\.conda-env\python.exe' -m alembic -c backend/alembic.ini current
& '.\.conda-env\python.exe' -m alembic -c backend/alembic.ini upgrade head
& '.\.conda-env\python.exe' -m alembic -c backend/alembic.ini current
```

如使用已激活的 `star-dream` 环境，将命令中的 `.conda-env` Python 路径替换为 `python`。已有数据库在非兼容迁移前应先备份。FastAPI 同源托管 `frontend/`，API 前缀为 `/api`，无需 `file://` 或 CORS。生产 HTTPS 部署需设置 `APP_ENV=production`，以启用 Secure Cookie。

## 环境变量

DeepSeek 配置只从服务端进程环境读取；项目不自动加载 `.env`。`.env.example` 仅作变量名参考。以下值都是占位符，必须由部署者在本机安全环境中填写；不要把真实值提交、粘贴到日志或提供给浏览器：

```powershell
$env:DEEPSEEK_API_KEY = '<本机安全设置的密钥>'
$env:DEEPSEEK_BASE_URL = '<按官方文档确认的 API Base URL>'
$env:DEEPSEEK_MODEL = '<官方文档确认且账户可用的模型名>'
$env:APP_ENV = '<development 或 production>'
# 可选；留空时使用 backend/star_dream.db
$env:DATABASE_URL = '<可选的 SQLAlchemy 数据库 URL>'
```

- `DEEPSEEK_API_KEY`：密钥，仅后端读取。
- `DEEPSEEK_BASE_URL`：默认为 `https://api.deepseek.com`。
- `DEEPSEEK_MODEL`：必须明确配置；代码不猜测默认模型。
- `DATABASE_URL`：可选；默认 SQLite 文件为 `backend/star_dream.db`。
- `APP_ENV`：本地为 `development`；仅在 HTTPS 部署配置为 `production` 才启用 Secure Cookie。

未配置有效模型时，分析接口返回明确的服务不可用错误，不生成伪造结果，也不写入历史。启动和以下本地检查不会主动调用 DeepSeek。

## 启动与健康检查

从项目根目录运行单个 FastAPI 服务，明确绑定 loopback 地址，不会公开到局域网或公网：

```powershell
if (-not $env:DEEPSEEK_API_KEY) { throw '请先在本机安全环境设置 DEEPSEEK_API_KEY' }
$env:DEEPSEEK_BASE_URL = 'https://api.deepseek.com'
$env:DEEPSEEK_MODEL = 'deepseek-flash'
& '.\.conda-env\python.exe' -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

当前本机启动选择 `deepseek-flash`；模型 ID 是显式设置在服务进程中的，不是代码内置默认值。若账户不可用，请从 DeepSeek 官方模型列表选择可用 ID。不要把 API key 写入本文件或命令历史。

浏览器访问：<http://127.0.0.1:8000/>。不要双击 HTML 文件。保持启动命令所在窗口运行。另开 PowerShell 检查页面和 API：

```powershell
Invoke-WebRequest 'http://127.0.0.1:8000/' -UseBasicParsing
(Invoke-WebRequest 'http://127.0.0.1:8000/api/auth/csrf' -UseBasicParsing).StatusCode
```

登录 API 的未授权检查预期返回 HTTP 401：

```powershell
try { Invoke-RestMethod 'http://127.0.0.1:8000/api/auth/me' } catch { $_.Exception.Response.StatusCode }
```

Uvicorn 在前台运行时按 `Ctrl+C` 停止。若作为后台进程启动，先核对端口对应的 PID，再仅停止本次服务 PID；不要按进程名批量结束：

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8000 | Select-Object LocalAddress,LocalPort,OwningProcess
$serverPid = [int](Read-Host '输入上一步确认属于本次服务的 PID')
Get-Process -Id $serverPid
Stop-Process -Id $serverPid -Confirm
```

## 测试

```powershell
& '.\.conda-env\python.exe' -m pytest -q
```

测试使用临时 SQLite 数据库和 Mock AI，不访问真实 DeepSeek；不会读取或清理 `backend/star_dream.db`。

## 常见问题

- **`conda` 命令不可用：** 不要重复创建环境；在已配置 Conda 的终端激活 `star-dream`，或直接使用现有 `.conda-env\python.exe`。
- **uv 缓存拒绝访问：** 使用 `uv --cache-dir .uv-cache ...`，不要修改全局缓存设置。首次安装遇到 DNS/网络错误时，保留现有环境，待 PyPI 可访问后重试同步。
- **端口 8000 已占用：** 先检查 `Get-NetTCPConnection -State Listen -LocalPort 8000` 的地址和 PID；不要停止未知服务。确认端口冲突后可换为本机空闲端口，并同步更改访问 URL。
- **迁移报错或 revision 不一致：** 先查看 `alembic current` 和 `alembic history`，备份已有数据库；不要删除数据库或用 `create_all()` 覆盖迁移。
- **页面打不开或静态资源 404：** 确认当前目录为项目根目录，启动参数包含 `--app-dir backend`，并使用 `http://127.0.0.1:8000/`。
- **分析提示服务不可用：** 检查服务进程环境中是否同时配置有效的 API key、Base URL 和官方可用模型名；保存后重启服务。超时/上游错误不会自动重试，也不会保存历史。
- **401 或 CSRF 错误：** 重新打开同源页面并登录；不要用 `file://`、跨域代理或手动伪造 user_id。
