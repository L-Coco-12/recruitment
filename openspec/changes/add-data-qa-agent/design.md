# Design

## Context

- 现有栈：Flask 3 + PyMySQL + pandas + pyecharts；分析查询集中在 `queries.py`，`_where()` 强制注入 `snapshot_id`，期次隔离与薪资口径已有测试保护
- 页面路由受 `web/__init__.py` 的 `before_request` 登录门卫保护；新增页面无需改门卫即可继承保护
- 现有查询只支持期次/城市/学历/经验；本轮新增岗位名/公司关键词检索
- Agent 必须是可选模块：启用时才需要模型 API 与网络，未启用时保持现有离线运行特性
- 动机见 `proposal.md`；行为契约见 `specs/agent-assistant/spec.md`、`specs/recruitment-analytics/spec.md`、`specs/web-dashboard/spec.md`

## Goals / Non-Goals

**Goals:**

- 工具层复用 `queries.py`，期次隔离、薪资口径、技能边界由既有代码强制执行
- 模型接入可替换：核心循环与厂商无关，首版适配 DeepSeek 的 OpenAI 兼容接口
- 两阶段交付：CLI 先打通工具层与循环，Web 页作为薄适配层后接
- 登录用户可管理自己的模型凭据：加密存储、按用户隔离、优先使用用户 Key
- 无凭据、模型超时或报错时安全降级，不影响现有 5 个页面与测试

**Non-Goals:**

- 不做自由 SQL、数据库写操作、求职匹配、薪资预测、跨期趋势图
- 不做服务端对话持久化；不做首版聊天内图表嵌入
- 不引入向量检索/RAG；数据问答基于结构化查询
- 不做凭据共享、团队配额或用量计费；每个用户只管理自己的凭据

## Decisions

### D1 工具层薄包装 `queries.py`，不暴露 SQL

- **Why**：统计口径与期次隔离已在 `queries.py` 实现并有测试保护；Agent 只负责参数编排与语言组织
- **Alternatives**：给模型 `run_sql` 工具（灵活但无法保证口径/注入安全，否）；让模型生成 pandas 代码（上下文大、不可复现，否）

### D2 厂商无关的 `ask(messages, tools)` 接口

- **Why**：用户选择 DeepSeek；OpenAI-compatible 协议在国内主流厂商中通用，未来换厂商只改 `providers.py`
- **Alternatives**：核心循环直接耦合 `openai` SDK（换厂商要改循环，否）；Anthropic tool runner（与当前厂商选择不符，否）
- **接口形状**：返回 `content` 与 `tool_calls`；`tool_calls` 为 `[{name, arguments(dict)}]`，错误在适配层转成可读异常

### D3 先 CLI 后 Web

- **Why**：工具层与循环可独立验收，前端只做薄适配；首版复杂度最低
- **Alternatives**：直接做 Web（模板、交互、流式、历史同时处理，反馈慢，否）

### D4 `search_jobs` 放在 `queries.py`

- **Why**：与现有查询同层、同筛选语义、可被其他调用方复用；符合 `recruitment-analytics` 的新增要求
- **Alternatives**：在 Agent 工具层内联 SQL（重复 `_where`、容易破坏期次隔离，否）
- **关键约束**：`job_name LIKE %s OR company LIKE %s`，关键词参数化；先 `strip()`，空值报参数错误；`limit` 钳制到 1-20

### D5 工具调用串行处理 + 轮次上限

- **Why**：不同厂商对并行 `tool_calls` 支持不一致；串行最稳，上限防止模型反复调用失控
- **Alternatives**：并行执行（快但兼容性差，否）；无限循环（风险高，否）
- **参数**：单次问答最多 6 轮工具调用；超限返回“未能完成”，不输出未验证数字

### D6 服务端无状态，历史由客户端携带且限长

- **Why**：不引入会话存储与清理；与现有轻量 Flask 风格一致
- **Alternatives**：Flask session 存历史（cookie 体积限制，否）；数据库/内存存储（新增运维面，否）
- **参数**：CLI 内存保留最近 10 轮；Web 由浏览器随请求提交，服务端只校验长度

### D7 首版文字回答 + 深链，不做图表嵌入

- **Why**：图表由 `charts.py` 生成，聊天内嵌 HTML 需要额外前端处理；先保证数字可信与工具闭环
- **Alternatives**：模型生成图表配置（易编造数据，否）；服务端按工具结果自动附图（合理，作为后续增量）

### D8 凭据缺失即禁用；测试不调真实 API

- **Why**：保持离线可运行；测试稳定、零费用
- **Alternatives**：默认启用、运行时失败（影响现有体验，否）
- **行为**：CLI 未配置 key 输出提示并非零退出；Web 入口隐藏/页面提示；模型超时或报错返回可读错误

### D9 System prompt 固化数据口径与能力边界

- **Why**：模型无法从数据库自行得知两期采样差异；固定提示保证回答一致
- **内容**：2018/2020 采样不同不可推断涨跌；2020 期无技能明细；薪资为折算口径；数字必须来自工具；不预测、不编造
- **Alternatives**：把口径写进每次用户消息（重复、易漂移，否）

### D10 工具执行器复用 `parse_filters` / `resolve_snapshot`

- **Why**：与页面筛选语义完全一致，未知期次回退规则一致，避免两套解析
- **Alternatives**：Agent 自己解析参数（容易与页面漂移，否）
- **校验**：`dimension` 仅允许 `city/edu/exp`；`top_n` 1-100；`limit` 1-20；所有工具只读

### D11 模块划分

```
agent/
  tools.py      # 工具 JSON Schema 定义与注册表
  executor.py   # filters 解析、期次解析、参数校验、分发到 queries.py
  core.py       # 循环、system prompt、轮次上限、历史裁剪
  model.py      # 厂商无关 ask() 接口与结果结构
  providers.py  # OpenAI-compatible 适配（DeepSeek）
  credentials.py# 用户级凭据：加密存储、掩码、优先级解析
  __main__.py   # CLI：单次问答 / 交互模式
```

### D12 用户凭据独立表 + 对称加密

- **Why**：用户自填 Key 必须可跨重启使用，又不能明文落库；独立表避免改动认证核心，按 `user_id` 主键天然隔离
- **Alternatives**：明文存 `users` 表（泄露风险，否）；只存 Flask 会话 Cookie（Key 会随 Cookie 暴露，且体积/生命周期受限，否）；只放内存（重启丢失，否）
- **实现**：`user_agent_settings(user_id PK, api_key_encrypted, base_url, model, updated_at)`；`cryptography.fernet.Fernet` 加密，密钥由 `RECRUIT_SECRET_KEY` 经 SHA-256 派生

### D13 凭据优先级：用户 Key → 服务端 Key → 不可用

- **Why**：用户填自己的 Key 时应覆盖服务端默认；没填时保留开箱即用的服务端配置
- **实现**：`resolve_user_agent_config(conn, user_id, server_config)`；Web 每次问答按当前登录用户解析，CLI 只用服务端配置
- **Alternatives**：只允许服务端 Key（无法满足本次需求，否）；只允许用户 Key（首次使用必须先配置，体验差，否）

### D14 设置页与掩码

- **Why**：入口要可见、可操作，但绝不能把完整 Key 回显给页面
- **实现**：`/settings/agent` GET/POST；GET 只显示尾号掩码（如 `****abcd`）与 Base URL/模型；POST 支持保存与清除；保存后重定向（PRG）
- **Alternatives**：在导航里直接弹窗输入（改动前端多、无集中管理页，否）；把 Key 放 URL 参数（会进日志/历史，否）

### D15 加密密钥稳定性

- **Why**：派生密钥变化会导致已存凭据无法解密
- **实现**：使用现有 `RECRUIT_SECRET_KEY`；`.env.example` 提示保存用户 Key 时必须保持该值稳定；解密失败（`InvalidToken`）视为未配置并回退服务端 Key
- **Alternatives**：单独引入 `RECRUIT_AGENT_SECRET`（多一个配置项，收益有限，否）

### D16 新增 `cryptography` 依赖

- **Why**：标准库没有现成的对称加密；`cryptography` 是 Python 生态的常规选择
- **Alternatives**：手写 XOR/Base64（不安全，否）；`itsdangerous`（只能签名，不能加密，否）

### D17 聊天记录使用 sessionStorage

- **Why**：顶部导航是整页跳转，JS 内存中的对话会丢失；`sessionStorage` 在同一标签页内跨导航与刷新保留，关闭标签页即清除，按登录用户名隔离，服务端保持无状态
- **Alternatives**：`localStorage`（关闭浏览器仍长期保留、跨标签页共享，隐私面更大，否）；服务端持久化（可跨设备但改动大且违背当前无状态设计，否）
- **约束**：客户端存储可被用户修改，服务端仍校验历史长度与形状；模型输出仍受工具结果与 system prompt 约束

### D18 显式输出上限与截断标注

- **Why**：未显式限制时不同厂商的默认输出上限不一致，短回答被截断时用户会误以为模型只说了半句
- **实现**：请求固定 `max_tokens=4096`；当响应 `finish_reason == "length"` 时在回答末尾追加明确的截断提示，不静默截断
- **Alternatives**：依赖厂商默认值（不可控，否）；超限直接报错（丢失已有内容，否）

### D19 请求进行中的前端反馈

- **Why**：工具调用与模型生成可能持续数秒，发送后没有任何反馈，用户不知道请求是否被接收
- **实现**：提交后立即显示“Agent 正在思考”气泡（三点动画），禁用输入与发送；回答/错误返回后移除提示并恢复控件；思考气泡不写入对话记录
- **Alternatives**：只禁用按钮（反馈弱，否）；轮询服务端状态（需要额外的任务状态，当前同步请求不需要，否）

### D20 前端 Markdown 渲染与清空反馈

- **Why**：模型输出的是 Markdown，前端用 `textContent` 会显示原始符号；结构化与安全渲染应由前端负责，且不引入新的运行时依赖
- **实现**：`static/assets/chat_markdown.js` 本地渲染器，先转义 HTML 再解析标题/列表/表格/代码块/行内格式；链接仅允许 http(s)；无第三方依赖。清空按钮用 CSS 按压动画，并以短暂“对话已清空”状态反馈（CSS 动画，不依赖定时器）
- **Alternatives**：引入 `marked` + `DOMPurify`（增加本地资产、版本与升级面，否）；服务端 Markdown 渲染（新增 Python 依赖、历史恢复需保存 HTML，否）；不渲染（用户不认可，否）

### D21 技能页 2018 期性能优化

- **Why**：2018 期 `job_skills` 约 57 万行，`GROUP BY LOWER(skill)` 与技能自连接实测 top100 20s、共现 36s，页面约 56s
- **实现**：增加 `(snapshot_id, skill, source_map_id)` 复合索引，并利用 `utf8mb4_unicode_ci` 大小写不敏感排序规则直接 `GROUP BY skill`；共现改为按岗位 `GROUP_CONCAT` 后在 Python 两两计数，复用已查出的 Top 列表；真实数据新旧矩阵逐项一致
- **效果**：top100 20s → 0.86s，共现 36s → 0.56s，页面约 56s → 1.75s
- **Alternatives**：进程内缓存（首次仍慢、ETL 后失效，否）；预计算汇总表（改动大，否）

## Risks / Trade-offs

- [模型漏调/错调工具] → 工具少且描述具体；首轮未调用工具且问题需要数据时补一次“请先调用工具核实”；固定验收题库
- [模型编造数字] → 数字只来自 `tool_result`；system prompt 禁止；验收用例与直接查询比对
- [上下文膨胀/费用] → 聚合结果只回汇总值、样例上限 20、历史上限 10 轮、工具轮次上限 6
- [不同厂商工具调用兼容性差异] → `providers.py` 隔离；解析 `tool_calls` 做容错；必要时降级为 JSON 输出解析
- [2020 期覆盖范围被误读] → system prompt 与页面说明固定标注 12 城市样本、非全国全年
- [无凭据时 Web 入口残留] → 入口对登录用户可见但页面显示配置提示；接口返回 503；测试覆盖
- [用户 Key 泄露] → 加密存储、页面只回显掩码、响应与日志不包含完整 Key；数据库访问权限由 MySQL 账号控制
- [`RECRUIT_SECRET_KEY` 变更导致旧 Key 无法解密] → 解密失败视为未配置并回退服务端 Key；文档提示保持密钥稳定
- [新增 `openai` / `cryptography` 依赖] → 仅 Agent 与用户凭据模块使用；不启用 Agent 时不影响现有离线路径

## Migration Plan

- 新增 `user_agent_settings` 表，由 `python -m app init-db` 幂等创建；现有分析表结构与数据不变
- 部署顺序：1) 安装依赖（含 `cryptography`）；2) 执行 `init-db`；3) 配置可选环境变量；4) CLI 验收；5) 启用 Web 入口
- 回滚：移除/禁用 `RECRUIT_AGENT_*` 配置即可恢复原有功能；用户凭据表保留不影响现有页面
- 验收：现有测试全通过；新增测试在无真实 API 时通过；有凭据时人工跑固定题库；用户 Key 保存后能覆盖服务端 Key

## Open Questions

- DeepSeek 当前模型的工具调用细节、超时与重试参数以官方文档为准；实现时可通过 `RECRUIT_AGENT_MODEL` 切换，不影响本设计的规格与任务拆分
