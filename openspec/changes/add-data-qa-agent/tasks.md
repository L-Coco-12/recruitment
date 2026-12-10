# Tasks

## 1. 岗位关键词检索（queries.search_jobs）

- [x] 1.1 先在 `tests/test_queries.py` 写 `search_jobs` 的失败用例：关键词命中（Python/Java）、大小写不敏感、与城市/学历筛选交集、期次隔离、空关键词拒绝、无命中、limit 钳制；运行 `... -m unittest tests.test_queries -v`，确认新增用例按预期失败（红）
- [x] 1.2 在 `queries.py` 实现 `search_jobs(conn, keyword, filters, limit=20)`：`strip()` 后为空抛 `ValueError`；复用 `_where()` 注入 `snapshot_id`；`job_name/company LIKE` 参数化；limit 钳制到 1-20；运行 1.1 用例转绿
- [x] 1.3 在 1.1 用例中补充“命中数与平均薪资与直接查询一致”的集成断言；设置 `RECRUIT_TEST_DB_NAME` 后运行 `... -m unittest tests.test_queries -v`，确认全绿且无跳过
- [x] 1.4 更新 `docs/architecture.md` 的查询层说明，记录关键词检索语义（大小写、空关键词、期次隔离、limit）；核对文档中的函数名与命令与实际代码一致

## 2. Agent 骨架、配置与模型适配

- [x] 2.1 创建 `agent/` 包骨架（`__init__.py`、`model.py`、`providers.py`、`tools.py`、`executor.py`、`core.py`、`__main__.py` 占位）；验证 `... -c "import agent"` 成功
- [x] 2.2 在 `config.py` 增加 `AGENT` 配置（api_key/base_url/model/enabled），在 `.env.example` 增加 `RECRUIT_AGENT_API_KEY` / `RECRUIT_AGENT_BASE_URL` / `RECRUIT_AGENT_MODEL`；先写 `tests/test_agent_config.py` 失败用例（无 key 时 `enabled=False`、有 key 时 True、默认 base_url/model 正确），实现后转绿
- [x] 2.3 在 `requirements.txt` 增加 `openai` 并安装；验证 `... -m pip install -r requirements.txt` 成功、`... -c "import openai"` 无报错
- [x] 2.4 按 TDD 先写 `tests/test_agent_provider.py` 失败用例：纯文字响应、单工具调用解析、非法 `arguments` JSON 报可读错误、HTTP 错误转换；实现 `agent/model.py` 接口与 `agent/providers.py` 的 OpenAI-compatible 适配后转绿；测试使用假 client/桩响应，不访问网络
- [x] 2.5 按 TDD 先写 `tests/test_agent_tools.py` 失败用例：工具注册表包含 7 个工具、未知工具拒绝、`dimension` 非法值拒绝、`top_n`/`limit` 钳制、空关键词拒绝、filters 复用 `parse_filters`/`resolve_snapshot`；实现 `agent/tools.py` 与 `agent/executor.py` 后转绿（用测试库或假连接）
- [x] 2.6 创建 `docs/agent.md` 的配置与依赖说明（环境变量、安装命令、无 key 禁用行为）；验证文档中的命令可执行

## 3. Agent 循环与 CLI

- [x] 3.1 按 TDD 先写 `tests/test_agent_core.py` 失败用例，再实现 `agent/core.py`：system prompt 固化数据口径与边界；单轮 `tool_calls` 串行执行；最多 6 轮；历史裁剪至 10 轮；首轮未调工具且问题需要数据时补一次提示；用例覆盖“工具→回答”“直接回答”“超轮次”“模型异常”
- [x] 3.2 按 TDD 先写 CLI 用例（注入假模型），再实现 `agent/__main__.py`：带问题参数单次问答、无参数交互模式、退出命令、无 key 提示并非零退出；另手工运行 `... -m agent "..."` 确认无 key 时的提示与退出码
- [x] 3.3 在 `docs/agent.md` 增加 CLI 用法、示例问题与数据边界说明；验证按文档命令在无 key 模式下得到预期提示
- [x] 3.4 配置真实 DeepSeek 凭据，运行固定题库中的 CLI 部分（整体薪资、杭州本科、2020 杭州 Java、2018 技能、2020 技能空态、两期对比、预测拒绝），逐条与直接查询比对；验证数字一致且回答注明期次与口径

## 4. Web 问答页

- [x] 4.1 按 TDD 先写 `tests/test_assistant_web.py` 失败用例（未登录重定向、已登录 200、无 key 降级、历史超限拒绝、假模型返回回答），再实现 `web/assistant.py` 蓝图（`GET /assistant`、`POST /assistant/ask`）并转绿
- [x] 4.2 新增 `templates/assistant.html`，在 `templates/base.html` 导航按 `agent_enabled` 显示入口；验证渲染测试：有 key 显示、无 key 隐藏，页面可访问
- [x] 4.3 在 `web/__init__.py` 注册蓝图并注入 `agent_enabled`；运行 `tests/test_app.py`、`tests/test_web_unit.py` 与新增 Web 用例，确认现有 5 个分析页面不受影响
- [x] 4.4 更新 `docs/agent.md`、`docs/run.md` 和 `README.md`，记录 Web 用法与降级行为；验证文档中的路径与命令可执行

## 5. 集成验收

- [x] 5.1 不设置 `RECRUIT_TEST_DB_NAME` 运行全量测试，确认除明确跳过的 MySQL 集成用例外全部通过
- [x] 5.2 设置独立测试库运行全量测试，确认无跳过、全通过，且默认测试套件不依赖网络或真实 API
- [x] 5.3 手工端到端验收：无可用 Key 时 CLI 非零退出、问答页提示配置且问答接口返回 503；有 Key 时按固定题库（含跨期、2020 技能空态、未知期次、预测拒绝）逐条核对回答与直接查询一致；用户自填 Key 后优先使用
- [x] 5.4 运行 `openspec validate add-data-qa-agent --strict`，确认规格增量通过严格校验

## 6. 用户级模型凭据（范围扩展）

- [x] 6.1 按 TDD 先写 `tests/test_agent_credentials.py` 失败用例（保存/读取往返、加密列不含明文、用户隔离、清除、掩码、InvalidToken 回退），再实现 `agent/credentials.py` 与 `user_agent_settings` 表；`app.init_database` 建表、`tests/support.clear_tables` 清理该表；用测试库跑全绿
- [x] 6.2 按 TDD 先写设置页用例（未登录重定向、GET 掩码且不含完整 Key、保存后生效、清除后回退、Base URL/模型校验），再实现 `/settings/agent` 与 `templates/agent_settings.html` 并转绿
- [x] 6.3 改问答路由按“用户 Key → 服务端 Key → 不可用”解析；未配置时页面显示设置入口、接口返回 503；导航对登录用户始终显示问答与 API 设置入口；更新 `tests/test_assistant_web.py` 与 `tests/test_web_unit.py` 并全绿
- [x] 6.4 更新 `requirements.txt`（`cryptography`）、`.env.example`（`RECRUIT_SECRET_KEY` 稳定性说明）、`docs/agent.md`、`docs/run.md`、`README.md`；验证文档命令可执行
- [x] 6.5 集成验收：不设测试库与设置测试库各跑一次全量测试；用临时 Key 在测试库保存为用户凭据并通过 Web 问答接口做一次真实调用，确认用户 Key 覆盖服务端 Key；完成后勾选 5.3

## 7. 聊天记录跨导航保留（缺陷修复）

- [x] 7.1 先写模板回归用例与 Node 行为测试（两次页面加载、history 恢复、清空），再在 `templates/assistant.html` 用 `sessionStorage` 按登录用户保存/恢复对话，并加清空按钮；Node 测试与 Python 测试全绿
- [x] 7.2 更新 `specs/agent-assistant`、`design.md` 与 `docs/agent.md`；运行严格校验与全量测试

## 8. 回答截断与请求反馈（缺陷修复）

- [x] 8.1 先写失败用例：请求显式设置 `max_tokens`、`finish_reason=length` 时标注截断、空回答返回可读兜底、system prompt 覆盖问候场景；实现后转绿
- [x] 8.2 在 `assistant.html` 增加“Agent 正在思考”三点动画，请求期间禁用输入与发送；扩展 Node 行为测试验证思考提示出现/移除；Python 与 Node 测试全绿
- [x] 8.3 更新 `specs/agent-assistant`、`design.md` 与 `docs/agent.md`；运行严格校验与全量测试

## 9. 回答结构化与清空反馈

- [x] 9.1 按 TDD 先写 Node 渲染器用例（标题/列表/表格/代码/安全链接/XSS）与模板断言，再实现 `static/assets/chat_markdown.js`；Node 与 Python 测试全绿
- [x] 9.2 接入聊天气泡的 Markdown 渲染与样式（表格、代码块、引用、链接），扩展 Node 聊天行为测试
- [x] 9.3 清空按钮增加按压动画与“对话已清空”短暂提示；Node 行为测试覆盖点击反馈
- [x] 9.4 更新 `specs/agent-assistant`、`design.md`、`docs/agent.md` 与 README；运行严格校验与全量测试

## 10. 技能页性能优化（2018 期）

- [x] 10.1 先写索引存在用例；在 DDL 增加 `idx_snapshot_skill_source (snapshot_id, skill, source_map_id)`，并为存量表提供幂等 `ensure_indexes`（由 `ensure_tables` / `init-db` 调用）；测试库全绿
- [x] 10.2 去掉 `LOWER(skill)` 依赖排序规则的聚合；`get_skill_cooccurrence` 改为按岗位 `GROUP_CONCAT` + Python 两两计数，并复用已查出的 Top 列表；真实数据新旧矩阵逐项一致
- [x] 10.3 真实库执行 `init-db` 补索引并测量：2018 技能页 ~56s -> 1.75s；全量测试与严格校验通过

## Workflow follow-up

- Archive the change after review and acceptance.
- Verify the archived main specs (`agent-assistant` and the updated `recruitment-analytics` / `web-dashboard`).
