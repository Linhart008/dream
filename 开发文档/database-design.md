# 数据库设计

- 对应规范：需求文档/PRD.md
- 数据库：SQLite
- SQLAlchemy：2.0 映射风格
- 文件路径：backend/star_dream.db
- 迁移：Alembic

## 1. 数据原则

1. 账号、会话、历史记录均由服务端关联；任何查询都从已验证 session 得到当前 user_id。
2. 默认业务表为 users、constellation_records、dream_records。采用服务端可撤销会话，因此增加 sessions。
3. 历史只保存类型、创建时间、用户归属和已验证展示结果，不保存原始表单、梦境文本、测算关注点或提示词。
4. 所有数据库时间按 UTC 写入。SQLite 不保留 Python 时区信息，因此存储统一使用“无 tzinfo 的 UTC 值”；API 序列化为带 Z 的 ISO 8601 时间。
5. 所有主键由应用生成 UUID v4 文本，不依赖 SQLite 自增序列。UUID 在两张记录表间全局唯一，使合并列表能够按 created_at DESC、id DESC 稳定排序。

## 2. 表结构

### users

| 列 | SQLite/SQLAlchemy 类型 | 约束 | 说明 |
|---|---|---|---|
| id | CHAR(36) | 主键、非空 | 应用生成 UUID v4 |
| username | VARCHAR(20) | 非空、唯一、COLLATE NOCASE | 只允许 ASCII 字母、数字、下划线；3–20 字符。SQLite NOCASE 对允许的 ASCII 用户名实现大小写不敏感唯一性 |
| email | VARCHAR(254) | 非空、唯一 | 先去首尾空白并转小写，再验证和保存；不另存原始大小写邮箱 |
| password_hash | TEXT | 非空 | Argon2id 输出；不保存原密码或确认密码 |
| created_at | DATETIME | 非空 | UTC 创建时间 |

唯一约束必须落在数据库中，不能只依赖注册前查询；同时处理唯一索引冲突以覆盖并发注册竞态。

### constellation_records

| 列 | SQLite/SQLAlchemy 类型 | 约束 | 说明 |
|---|---|---|---|
| id | CHAR(36) | 主键、非空 | 全局 UUID v4 |
| user_id | CHAR(36) | 非空、外键 | 引用 users.id，ON DELETE CASCADE |
| created_at | DATETIME | 非空 | UTC；只在结果校验通过后生成 |
| result_json | TEXT | 非空 | 已通过 ConstellationResult 校验的 JSON 序列化结果，含确定性免责声明 |

索引：(user_id, created_at, id)，查询时按创建时间倒序、ID 倒序反向扫描。不得在此表添加出生日期、出生时间、城市、性别、情感状态、职业或关注点。

### dream_records

| 列 | SQLite/SQLAlchemy 类型 | 约束 | 说明 |
|---|---|---|---|
| id | CHAR(36) | 主键、非空 | 全局 UUID v4 |
| user_id | CHAR(36) | 非空、外键 | 引用 users.id，ON DELETE CASCADE |
| created_at | DATETIME | 非空 | UTC；只在结果校验通过后生成 |
| result_json | TEXT | 非空 | 已通过 DreamResult 校验的 JSON 序列化结果，含确定性免责声明 |

索引：(user_id, created_at, id)。不得在此表添加梦境原文、做梦时间、性别、年龄、职业、近期状态或关注点。

### sessions

| 列 | SQLite/SQLAlchemy 类型 | 约束 | 说明 |
|---|---|---|---|
| id | CHAR(36) | 主键、非空 | 应用生成 UUID v4 |
| user_id | CHAR(36) | 非空、外键 | 引用 users.id，ON DELETE CASCADE |
| token_hash | CHAR(64) | 非空、唯一 | 对 Cookie 中高熵随机 token 计算 SHA-256；不存 Cookie 原值 |
| created_at | DATETIME | 非空 | UTC |
| expires_at | DATETIME | 非空 | UTC；建议绝对有效期默认 7 天，配置可调整 |

索引：(user_id, expires_at) 用于按用户撤销或清理；token_hash 唯一索引用于会话查找。会话读取同时检查 expires_at；登出删除当前 token_hash 对应记录并清除 Cookie。过期记录可在登录或会话校验路径惰性删除，不引入定时任务。

## 3. SQLite 连接约束

- 每个 SQLAlchemy async engine 建立连接时执行 PRAGMA foreign_keys=ON，不能只在单个连接或迁移命令中开启。
- 将 backend/star_dream.db 解析为基于项目目录的绝对路径，避免启动目录改变后意外创建第二个数据库。
- 配置有限的 SQLite busy timeout；繁忙/锁冲突对外返回通用服务错误，日志不含 SQL 参数和业务正文。
- 测试通过临时目录创建独立 SQLite 文件，不能复用或删除 backend/star_dream.db。
- 不依赖运行环境默认的外键状态。数据库约束与服务端校验同时保留。

## 4. 历史列表、归属和排序

- 每张记录表都以 user_id = 当前 session.user_id 为强制过滤条件，不能接收客户端 user_id。
- 全部类型列表使用两表 UNION ALL 投影为 {id,type,created_at,result_json}，之后统一 count、分页和排序；筛选星座或解梦时仅查询对应表。
- 详情路由按全局 UUID 查找两表，并要求 user_id 等于当前 session 用户。记录不存在和记录属于他人都返回同一 404。
- 统一排序键为 created_at DESC、id DESC；UUID 使跨表记录 ID 不冲突，且时间并列时有确定结果。
- 每页 20 条，page 从 1 开始。结果记录不存用户输入；详情回看只反序列化已校验展示结果。

## 5. 迁移策略

1. 以 Alembic 初始 revision 创建四张表、外键、唯一约束和索引；应用启动不调用 metadata.create_all()。
2. 开发和部署统一执行 alembic upgrade head；模型变更须生成、审查迁移后再升级。
3. SQLite 不支持的约束变更使用 Alembic batch migration，迁移必须保留已有业务数据。
4. 迁移以向前兼容、小步增量为原则。不得在迁移中隐式清空记录、重建数据库或删除仍被代码读取的字段。
5. 生产或含用户数据的数据库执行迁移前必须做可恢复备份。迁移失败先保全数据库并分析，不通过删除数据库恢复。
6. backend/star_dream.db 和任何含用户数据的 SQLite 文件不得提交版本控制。

## 6. 关联 PRD

- users、sessions：REQ-AUTH-01、REQ-AUTH-02、REQ-AUTH-03、REQ-NFR-02。
- constellation_records：REQ-STAR-02、REQ-HIST-01、REQ-HIST-02、REQ-NFR-01、REQ-NFR-02。
- dream_records：REQ-DREAM-02、REQ-HIST-01、REQ-HIST-02、REQ-NFR-01、REQ-NFR-02。
- 时间、归属、原始输入不留存规则：AC-HIST-01–05、AC-NFR-05。

保留期限和用户删除历史尚未由 PRD 确认，本设计不增加自动过期删除或删除 API。
