"""Agent 循环：工具调用、直接回答、补提示、轮次上限、历史裁剪与异常。"""

import json
import unittest
from unittest.mock import patch

from agent.core import (
    LIMIT_MESSAGE,
    SYSTEM_PROMPT,
    UNCERTIFIED_ANSWER,
    build_messages,
    run_question,
)
from agent.model import ModelError, ModelReply, ToolCall


class ScriptedModel:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def ask(self, messages, tools=None):
        self.calls.append((list(messages), tools))
        if not self.replies:
            raise AssertionError("unexpected extra model call")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class TestBuildMessages(unittest.TestCase):
    def test_history_trimmed_to_last_ten_turns(self):
        history = [{"question": f"q{i}", "answer": f"a{i}"} for i in range(12)]
        messages = build_messages("now", history)
        self.assertEqual(messages[0]["role"], "system")
        user_texts = [m["content"] for m in messages if m["role"] == "user"]
        self.assertNotIn("q0", user_texts)
        self.assertNotIn("q1", user_texts)
        self.assertIn("q2", user_texts)
        self.assertEqual(user_texts[-1], "now")
        self.assertEqual(len(messages), 1 + 20 + 1)

    def test_system_prompt_has_data_boundaries(self):
        for text in ("不可直接推断涨跌", "2020 期没有技能明细", "不要编造", "问候"):
            self.assertIn(text, SYSTEM_PROMPT)


class TestRunQuestion(unittest.TestCase):
    def test_tool_call_then_answer(self):
        model = ScriptedModel(
            [
                ModelReply(
                    "",
                    [ToolCall(id="c1", name="data_overview", arguments={"snapshot": "2018"})],
                ),
                ModelReply("2018 年共有 4 个岗位。", []),
            ]
        )
        with patch("agent.core.execute_tool", return_value={"job_count": 4}) as execute:
            answer = run_question("2018 年有多少岗位？", model, conn=None)
        self.assertEqual(answer, "2018 年共有 4 个岗位。")
        execute.assert_called_once_with(None, "data_overview", {"snapshot": "2018"})
        tool_messages = [m for m in model.calls[1][0] if m["role"] == "tool"]
        self.assertEqual(tool_messages[0]["tool_call_id"], "c1")
        self.assertEqual(json.loads(tool_messages[0]["content"]), {"job_count": 4})

    def test_direct_answer_for_non_data_question(self):
        model = ScriptedModel([ModelReply("你好，我可以回答招聘数据问题。", [])])
        answer = run_question("你好", model, conn=None)
        self.assertIn("你好", answer)
        self.assertEqual(len(model.calls), 1)

    def test_empty_content_without_tools_returns_fallback(self):
        model = ScriptedModel([ModelReply("   ", [])])
        answer = run_question("你好", model, conn=None)
        self.assertIn("没有返回内容", answer)

    def test_hint_then_tool_call(self):
        model = ScriptedModel(
            [
                ModelReply("2020 年平均薪资是 10000。", []),
                ModelReply("", [ToolCall(id="c1", name="salary_summary", arguments={})]),
                ModelReply("2020 期平均薪资为 10000 元。", []),
            ]
        )
        with patch("agent.core.execute_tool", return_value={"avg_salary": 10000}):
            answer = run_question("2020 年的平均薪资是多少？", model, conn=None)
        self.assertEqual(answer, "2020 期平均薪资为 10000 元。")
        self.assertEqual(len(model.calls), 3)
        hint = model.calls[1][0][-1]
        self.assertEqual(hint["role"], "user")
        self.assertIn("先使用工具", hint["content"])

    def test_prediction_question_returns_direct_refusal(self):
        model = ScriptedModel([ModelReply("无法预测未来薪资。", [])])
        answer = run_question("预测一下 2027 年的平均薪资？", model, conn=None)
        self.assertEqual(answer, "无法预测未来薪资。")
        self.assertEqual(len(model.calls), 1)

    def test_hint_without_tool_call_returns_uncertified(self):
        model = ScriptedModel(
            [
                ModelReply("2020 年平均薪资是 10000。", []),
                ModelReply("2020 年平均薪资是 12000。", []),
            ]
        )
        answer = run_question("2020 年的平均薪资是多少？", model, conn=None)
        self.assertEqual(answer, UNCERTIFIED_ANSWER)

    def test_tool_round_limit(self):
        replies = [
            ModelReply("", [ToolCall(id=f"c{i}", name="data_overview", arguments={})])
            for i in range(7)
        ]
        model = ScriptedModel(replies)
        with patch("agent.core.execute_tool", return_value={"job_count": 1}) as execute:
            answer = run_question("2020 年有多少岗位？", model, conn=None)
        self.assertEqual(answer, LIMIT_MESSAGE)
        self.assertEqual(execute.call_count, 6)

    def test_model_error_propagates(self):
        model = ScriptedModel([ModelError("模型服务调用失败：boom")])
        with self.assertRaisesRegex(ModelError, "boom"):
            run_question("2020 年有多少岗位？", model, conn=None)


if __name__ == "__main__":
    unittest.main()
