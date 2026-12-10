# Proposal

## Why

仪表盘目前只能通过固定页面和筛选控件查看统计：用户要把问题翻译成"页面 + 期次/城市/学历/经验"才能取数，跨维度问题（如"2020 年杭州 Java 岗位的平均薪资"）需要多次切页、手动组合。项目已有稳定的查询层（`queries.py`）和登录门卫，适合在其上增加一个只读的自然语言问答 Agent：模型只负责选择已有工具和组织语言，统计口径与期次隔离仍由现有代码强制执行。

## What Changes

- 新增只读数据问答 Agent（`agent-assistant` 能力）：自然语言问题 → 选择工具 → 基于查询结果作答
- 工具层只提供薄包装 `queries.py` 的只读工具；**不开放自由 SQL、不写库**；期次未指定时默认最新期，单次统计绝不混合多期
- 新增只读 `queries.search_jobs`：按岗位名/公司关键词检索，与现有期次/城市/学历/经验筛选组合，返回命中数、薪资统计与样例；补上"Python/Java 岗位薪资"这类现有查询无法回答的问题
- 模型接入做成厂商无关的 `ask(messages, tools)` 接口；首版适配 DeepSeek 的 OpenAI 兼容接口（默认 `deepseek-chat`），新增依赖 `openai`，配置走 `RECRUIT_AGENT_*` 环境变量
- 登录用户可在 `/settings/agent` 填写、更新或清除自己的模型 API Key（可选 Base URL / 模型名）；凭据加密存储、按用户隔离，问答优先使用用户 Key，未配置时回退服务端 Key
- 分两阶段交付：先 CLI（`python -m agent "..."`）打通工具层与循环，再加 `/assistant` 聊天页（复用现有登录门卫）
- 回答必须注明当前期次、筛选条件与薪资口径；固定写入数据边界：2018/2020 采样范围不同不可直接推断涨跌、2020 期无技能明细、不预测
- 服务端与用户都未配置 Key 时 Agent 不可用，现有 5 个页面与离线运行不受影响
- 顺带优化技能页 2018 期查询性能（复合索引 + 改写技能聚合/共现），统计口径与页面行为不变
- **明确不做**：自由 SQL/写操作、求职匹配/简历推荐、跨期趋势分析、图表嵌入（首版回答为文字 + 带筛选参数的深链，图表后续独立增量）

## Capabilities

### New Capabilities

- `agent-assistant`: 招聘数据只读问答能力——工具边界、期次隔离、数据口径提示、不支持问题的诚实回答、模型不可用时的降级，以及登录用户级模型凭据的加密管理

### Modified Capabilities

- `recruitment-analytics`: 新增"岗位关键词检索"要求（岗位名/公司模糊匹配，与现有筛选和薪资口径组合）
- `web-dashboard`: 页面结构/导航增加 Agent 问答页与 API 设置页入口；现有 5 个页面行为不变

## Impact

- **代码**：`queries.py` 新增 `search_jobs`；新增 `agent/` 包（tools / executor / core / model / providers / credentials / CLI）；第二阶段新增 `web/assistant.py`、`templates/assistant.html`、`templates/agent_settings.html` 与导航入口
- **API**：新增 CLI 入口 `python -m agent`；第二阶段新增 `/assistant` 页面、`/assistant/ask` 问答接口与 `/settings/agent` 凭据设置页（沿用登录门卫）
- **配置**：`.env.example` 新增 `RECRUIT_AGENT_API_KEY` / `RECRUIT_AGENT_BASE_URL` / `RECRUIT_AGENT_MODEL`；用户凭据加密密钥由 `RECRUIT_SECRET_KEY` 派生（需保持稳定）
- **依赖**：新增 `openai`（OpenAI 兼容端点）与 `cryptography`（用户 Key 加密存储）；Agent 为可选功能
- **数据**：新增 `user_agent_settings` 表（用户级加密凭据）；现有分析表结构不变，新增查询只读
- **测试**：`search_jobs` 与工具层按 TDD 增加用例；Agent 循环用假模型客户端测试，测试套件不调用真实 API；现有测试保持通过
- **运行环境**：启用 Agent 时需要访问所选模型厂商的 API；不启用时保持现有离线可运行特性
