"""Agent 循环：system prompt、工具调用、轮次上限与历史裁剪。"""

import json

from agent.executor import ToolError, execute_tool
from agent.tools import TOOLS

MAX_TOOL_ROUNDS = 6
MAX_HISTORY_TURNS = 10

LIMIT_MESSAGE = "未能完成：工具调用次数超过上限（6 轮）。请缩小问题范围后重试。"
UNCERTIFIED_ANSWER = "我暂时无法从工具中核实该问题的数据，请换一种问法或缩小范围。"
TOOL_HINT = "请先使用工具核实数据，再回答；不要凭记忆或推测给出统计数字。"

SYSTEM_PROMPT = """你是招聘数据分析仪表盘的只读问答助手。回答必须基于工具返回的真实数据。

规则：
1. 用户询问数据（薪资、岗位、城市、学历、经验、技能、期次等）时，必须先调用工具；禁止凭记忆或推测给出统计数字。
2. 只能使用提供的工具，不能执行 SQL、不能修改数据；不要声称执行了工具没有返回的操作。
3. 期次：省略时使用最新一期。单次统计绝不混合多个期次；跨期对比要分别查询后并列展示，并注明两期采样范围不同、不可直接推断涨跌。
4. 技能：技能统计只按当前期次全量数据，不参与城市/学历/经验筛选；2020 期没有技能明细，必须明确说明，不能回退 2018 期数据。
5. 薪资：按区间中点折算，带薪月数（如 13 薪）按月数 ÷ 12 折算为等效月薪。
6. 回答用中文，简洁；注明实际使用的期次、筛选条件和薪资口径。无法回答的问题（预测、推荐、外部数据）直接说明能力边界，不要编造。
7. 对问候或能力询问，直接简短介绍并邀请用户提出招聘数据问题，不要调用工具。"""

_DATA_HINTS = (
    "薪资", "工资", "岗位", "职位", "城市", "学历", "经验", "技能", "平均",
    "中位", "多少", "排行", "top", "期次", "对比", "招聘", "java", "python",
)

# 预测类问题不强制调用工具：模型应当直接说明不能预测，而不是被补提示改写。
_PREDICTION_HINTS = ("预测", "未来", "明年", "后年", "会不会涨", "会不会跌")


def _looks_like_data_question(question):
    text = question.lower()
    if any(hint in text for hint in _PREDICTION_HINTS):
        return False
    return any(hint in text for hint in _DATA_HINTS)


def build_messages(question, history=None):
    """system + 最近 10 轮问答 + 当前问题。"""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in (history or [])[-MAX_HISTORY_TURNS:]:
        messages.append({"role": "user", "content": turn["question"]})
        if turn.get("answer"):
            messages.append({"role": "assistant", "content": turn["answer"]})
    messages.append({"role": "user", "content": question})
    return messages


def run_question(question, model, conn, history=None):
    """执行一次问答；工具结果只经 JSON 回传给模型。"""
    messages = build_messages(question, history)
    data_question = _looks_like_data_question(question)
    hint_used = False
    tool_rounds = 0

    while True:
        reply = model.ask(messages, TOOLS)

        if not reply.tool_calls:
            if data_question and tool_rounds == 0 and not hint_used:
                hint_used = True
                messages.append({"role": "user", "content": TOOL_HINT})
                continue
            if data_question and tool_rounds == 0 and hint_used:
                return UNCERTIFIED_ANSWER
            content = (reply.content or "").strip()
            return content or "模型没有返回内容，请重试。"

        if tool_rounds >= MAX_TOOL_ROUNDS:
            return LIMIT_MESSAGE

        tool_rounds += 1
        messages.append(
            {
                "role": "assistant",
                "content": reply.content,
                "tool_calls": reply.tool_calls,
            }
        )
        for call in reply.tool_calls:
            try:
                result = execute_tool(conn, call.name, call.arguments)
                content = json.dumps(result, ensure_ascii=False)
            except ToolError as exc:
                content = json.dumps({"error": str(exc)}, ensure_ascii=False)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": content,
                }
            )
