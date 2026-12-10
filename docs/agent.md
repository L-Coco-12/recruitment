# 数据问答 Agent

Agent 是分析仪表盘的可选模块：用自然语言提问，模型只负责选择只读工具和组织语言，统计口径、期次隔离与数据边界仍由 `queries.py` 和工具执行器强制执行。

> 支持 CLI 与 Web 页面两种入口；服务端默认 Key 或登录用户自己的 Key 可用时启用。

## 依赖

`requirements.txt` 新增 `openai`（访问 OpenAI-compatible 端点，首版为 DeepSeek）与 `cryptography`（用户级 Key 加密存储）。安装方式不变：

```bash
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

验证依赖可导入：

```bash
.venv\Scripts\python.exe -c "import openai; print(openai.__version__)"
```

## 配置

在项目根目录的 `.env` 中按需添加（模板见 `.env.example`）：

```bash
RECRUIT_AGENT_API_KEY=你的模型服务密钥
RECRUIT_AGENT_BASE_URL=https://api.deepseek.com
RECRUIT_AGENT_MODEL=deepseek-chat
```

- `RECRUIT_AGENT_API_KEY`：服务端默认 Key，可留空；用户可在 Web 设置页填写自己的 Key。
- `RECRUIT_AGENT_BASE_URL`：OpenAI 兼容端点；换厂商时只改这里与模型名。
- `RECRUIT_AGENT_MODEL`：模型名称，默认 `deepseek-chat`。
- 服务端与用户都没有可用 Key 时 Agent 不可用，现有 5 个分析页面与离线运行不受影响。

## 用户级 Key（Web）

登录后点击右上角“API 设置”（`/settings/agent`）可以填写、更新或清除自己的模型 API Key，以及可选的 Base URL 与模型名：

- 优先级：用户 Key → 服务端 `RECRUIT_AGENT_API_KEY` → 不可用。
- 页面只显示 Key 的尾号掩码（如 `****abcd`），不会回显完整 Key；保存后留空表示保持不变。
- Key 使用 `cryptography.Fernet` 加密后存入 `user_agent_settings` 表，并按用户隔离；接口响应与日志不包含完整 Key。
- 加密密钥由 `RECRUIT_SECRET_KEY` 派生，保存用户 Key 后请保持该值稳定；修改后旧 Key 无法解密，需要重新填写。
- 首次部署或升级后执行 `.venv\Scripts\python.exe -m app init-db` 创建 `user_agent_settings` 表（幂等，不删除现有数据）。

## CLI 用法

配置好模型密钥后，单次问答：

```bash
.venv\Scripts\python.exe -X utf8 -m agent "2020 年杭州 Java 岗位的平均薪资是多少？"
```

不带参数进入交互模式：

```bash
.venv\Scripts\python.exe -X utf8 -m agent
```

```text
问题> 2018 年最热门的技能是什么？
...
问题> exit
```

交互模式保留最近 10 轮对话；输入 `exit` / `quit` / `退出` 结束。未配置 `RECRUIT_AGENT_API_KEY` 时，命令会输出配置提示并以退出码 2 结束。

示例问题：

- 2020 年整体平均薪资是多少？
- 按城市看岗位数最多的 10 个城市？
- 杭州本科岗位的平均薪资？
- 2020 年杭州 Java 岗位平均薪资？（岗位关键词检索）
- 2018 年最热门的技能？
- 2020 年主要技能是什么？（应回答该期无技能数据）
- 2018 和 2020 的岗位数对比？（应分别查询后并列，并注明不可直接推断涨跌）

## Web 问答页

启动服务后，导航栏为登录用户显示“问答”入口，访问 `http://127.0.0.1:5000/assistant`：

- 页面内输入问题，回答以聊天气泡呈现；对话记录保存在浏览器 `sessionStorage`（按登录用户隔离），同一标签页内切换导航或刷新后仍保留，关闭标签页或点击“清空对话”后清除。提交给服务端的历史最多 10 轮，服务端不持久化对话内容。
- 提交后显示“Agent 正在思考”动画并暂时禁用输入与发送；回答或错误返回后恢复。模型输出达到长度上限时，回答末尾会标注截断提示。
- 回答按结构化 Markdown 渲染（标题、加粗、列表、表格、代码块）；渲染前会转义原始 HTML，链接只允许 http(s)。清空对话有按压动画和“对话已清空”提示。
- 服务端与用户都没有可用 Key 时：页面显示配置提示与“API 设置”链接；`/assistant/ask` 返回 503；现有 5 个分析页面不受影响。
- 登录要求沿用现有门卫：未登录访问会跳转登录页，登录后回到问答页。
- 只读、期次隔离、技能边界与薪资口径与 CLI 完全一致。

## 安全边界

- 只读：Agent 只能调用固定工具集，不开放自由 SQL，不执行数据库写操作。
- 期次隔离：工具入参的期次、城市、学历、经验复用页面筛选解析；期次条件永远注入，统计不混合多期。
- 数据边界：2018/2020 采样范围不同，不可直接推断涨跌；2020 期无技能明细；薪资为折算口径。
- 用户凭据：加密存储、按用户隔离、页面只回显尾号；完整 Key 不进入响应、日志或客户端 Cookie。
- 测试：默认测试套件不调用真实模型 API；适配层用假客户端验证消息与工具调用转换，凭据测试使用隔离测试库。

## 测试

```bash
# 不依赖数据库与模型 API 的单元测试
.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -t . -v
```

MySQL 集成测试的准备方式见 [testing.md](testing.md)。
