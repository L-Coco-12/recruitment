"""CLI：无 key 提示、单次问答、交互退出与模型错误。"""

import contextlib
import io
import unittest
from unittest.mock import patch

from agent import __main__ as cli
from agent.model import ModelError, ModelReply


class FakeModel:
    def __init__(self, replies):
        self.replies = list(replies)

    def ask(self, messages, tools=None):
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@contextlib.contextmanager
def fake_connection():
    yield object()


ENABLED = {"enabled": True, "api_key": "k", "base_url": "x", "model": "m"}


class TestCli(unittest.TestCase):
    def test_disabled_without_key(self):
        with patch.object(cli, "AGENT", {"enabled": False}), \
             patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main(["2020 年平均薪资？"])
        self.assertEqual(code, 2)
        self.assertIn("RECRUIT_AGENT_API_KEY", err.getvalue())

    def test_single_question(self):
        model = FakeModel([ModelReply("你好，我可以回答招聘数据问题。", [])])
        with patch.object(cli, "AGENT", ENABLED), \
             patch.object(cli, "build_model", return_value=model), \
             patch.object(cli, "connection", fake_connection), \
             patch("sys.stdout", new_callable=io.StringIO) as out:
            code = cli.main(["你好"])
        self.assertEqual(code, 0)
        self.assertIn("你好", out.getvalue())

    def test_interactive_exit(self):
        model = FakeModel([ModelReply("你好", [])])
        with patch.object(cli, "AGENT", ENABLED), \
             patch.object(cli, "build_model", return_value=model), \
             patch.object(cli, "connection", fake_connection), \
             patch("builtins.input", side_effect=["你好", "exit"]), \
             patch("sys.stdout", new_callable=io.StringIO) as out:
            code = cli.main([])
        self.assertEqual(code, 0)
        self.assertIn("你好", out.getvalue())

    def test_model_error_readable(self):
        model = FakeModel([ModelError("模型服务调用失败：boom")])
        with patch.object(cli, "AGENT", ENABLED), \
             patch.object(cli, "build_model", return_value=model), \
             patch.object(cli, "connection", fake_connection), \
             patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main(["你好"])
        self.assertEqual(code, 2)
        self.assertIn("模型调用失败", err.getvalue())


if __name__ == "__main__":
    unittest.main()
