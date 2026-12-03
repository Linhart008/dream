# 术语与命名表

本表是产品文案、前端、API、Python 和数据库间的命名基准。API JSON 使用 camelCase；Python/Pydantic 使用 snake_case；数据库列使用 snake_case。

| 中文产品术语 | 英文术语 | API/代码标识 | 定义与边界 |
|---|---|---|---|
| 访客 | Visitor | visitor | 没有有效服务端 session 的用户，可注册、登录和切换入口 |
| 用户 | User | user | 已注册账号记录；数据库 users 表 |
| 登录用户 | Authenticated user | authenticated_user | 当前 session 已验证且未过期的用户；身份仅来自服务端 session |
| 会话 | Session | session | 服务端可撤销的登录状态；Cookie token 原值不存库 |
| 星座分析 | Constellation analysis | constellation | 产品入口文案可为“星座星盘分析”，实际功能严格限于太阳星座娱乐解读 |
| 太阳星座 | Sun sign | sun_sign / sunSign | 根据出生日期常见区间确定的单一太阳星座；不代表完整星盘 |
| 星座记录 | Constellation record | constellation_record | 一次通过结构校验的星座结果；存于 constellation_records |
| 周公解梦 | Dream interpretation | dream | 对梦境进行温暖、共情的娱乐性解释；不是诊断或预言 |
| 解梦记录 | Dream record | dream_record | 一次通过结构校验的解梦结果；存于 dream_records |
| 历史记录 | History record | history_record | 当前用户成功分析结果的可分页回看项；统一 API 类型为 constellation 或 dream |
| 测算关注点 | Constellation focus | focus（星座请求上下文） | 用户本次星座分析关心的主题；只用于本次模型请求，不持久化 |
| 解梦关注点 | Dream focus | focus（解梦请求上下文） | 用户本次梦境解读关心的主题；只用于本次模型请求，不持久化 |
| 情感状态 | Relationship status | relationship_status / relationshipStatus | 星座表单上下文，只允许单身、恋爱、已婚；不等同于输出的感情运势 |
| 感情运势/感情角度 | Love outlook/angle | love_outlook / loveOutlook；love_angle / loveAngle | 分别是星座结果和解梦结果中的一段展示内容 |
| 近期状态 | Recent state | recent_state / recentState | 解梦请求上下文，仅本次使用，不持久化 |
| 整体评价 | Overall rating | overall_rating / overallRating | 解梦结果枚举：好梦、普通、需要注意 |
| 建议 | Advice/suggestions | advice；suggestions | 星座为一段建议；解梦为 3–5 条建议列表 |
| 记录创建时间 | Record creation time | created_at / createdAt | 数据库以 UTC 存储，API 以带 Z 的 ISO 8601 返回，浏览器按本地时区展示 |
| 记录 ID | Record ID | id / recordId | 应用生成的全局 UUID v4；查询详情仍须校验当前用户归属 |
| 模拟数据 | Mock data | mock_data | 原型或自动化测试所用的可控数据，不是线上分析结果 |

## 名称映射

- PRD 模块代号 STAR 在 API 统一命名为 constellation；原型中的星座历史筛选值 star 由前端适配为 constellation。
- 原型星座表单字段 relationship 在 API 命名为 relationshipStatus，以免与结果 loveOutlook 混淆；含义和值不变。
- API/数据库不保存两个表单中的 focus；术语按 endpoint 语境区分星座关注点和解梦关注点。
- 用户可见年龄标签保留 PRD 中的 en dash，例如 18–25；不把该标签与 DOB 或计算年龄混用。
- “星座星盘分析”是入口标签，不表示提供上升、月亮、宫位、相位或完整星盘。
