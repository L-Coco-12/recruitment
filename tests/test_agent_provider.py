"""Agent 模型适配层：用假 client 验证消息/工具调用转换，不访问网络。"""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

import openai

from agent.model import ModelError, ToolCall
from agent.providers import OpenAICompatibleModel, build_model


def _response(content=None, tool_calls=None, finish_reason=None):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason=finish_reason)]
    )


def _tool_call(call_id, name, arguments):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))


class TestOpenAICompatibleModel(unittest.TestCase):
    def _model(self, response=None, error=None):
        client = MagicMock()
        create = client.chat.completions.create
        if error is not None:
            create.side_effect = error
        else:
            create.return_value = response
        model = OpenAICompatibleModel(
            api_key="k", base_url="https://example.test", model="m", client=client
        )
        return model, client

    def test_plain_text_reply(self):
        model, client = self._model(response=_response(content="你好"))
        reply = model.ask([{"role": "user", "content": "hi"}], tools=[])
        self.assertEqual(reply.content, "你好")
        self.assertEqual(reply.tool_calls, [])
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "m")
        self.assertEqual(kwargs["messages"], [{"role": "user", "content": "hi"}])
        self.assertNotIn("tools", kwargs)

    def test_tool_call_parsed(self):
        model, client = self._model(response=_response(
            content=None,
            tool_calls=[_tool_call("call_1", "search_jobs", '{"keyword": "Java"}')],
        ))
        reply = model.ask(
            [
                {"role": "user", "content": "2020 杭州 Java"},
                {"role": "assistant", "content": "", "tool_calls": [
                    ToolCall(id="call_0", name="list_snapshots", arguments={})
                ]},
                {"role": "tool", "tool_call_id": "call_0", "content": '{"snapshots": []}'},
            ],
            tools=[{"type": "function", "function": {"name": "search_jobs"}}],
        )
        self.assertEqual(reply.content, "")
        self.assertEqual(
            reply.tool_calls,
            [ToolCall(id="call_1", name="search_jobs", arguments={"keyword": "Java"})],
        )
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["tool_choice"], "auto")
        sent = kwargs["messages"]
        self.assertEqual(sent[1]["tool_calls"][0]["id"], "call_0")
        self.assertEqual(sent[1]["tool_calls"][0]["function"]["arguments"], "{}")
        self.assertEqual(
            sent[2],
            {"role": "tool", "tool_call_id": "call_0", "content": '{"snapshots": []}'},
        )

    def test_request_sets_generous_max_tokens(self):
        model, client = self._model(response=_response(content="hi"))
        model.ask([{"role": "user", "content": "hi"}], tools=[])
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertGreaterEqual(kwargs["max_tokens"], 2048)

    def test_length_finish_reason_is_flagged(self):
        model, _ = self._model(
            response=_response(content="你好", finish_reason="length")
        )
        reply = model.ask([{"role": "user", "content": "你好"}], tools=[])
        self.assertIn("截断", reply.content)

    def test_tool_call_without_id_gets_generated(self):
        model, _ = self._model(
            response=_response(tool_calls=[_tool_call(None, "list_snapshots", "{}")])
        )
        reply = model.ask([{"role": "user", "content": "x"}], tools=[])
        self.assertEqual(reply.tool_calls[0].id, "call_0")

    def test_invalid_arguments_json(self):
        model, _ = self._model(
            response=_response(tool_calls=[_tool_call("call_1", "search_jobs", "not-json")])
        )
        with self.assertRaisesRegex(ModelError, "JSON"):
            model.ask([{"role": "user", "content": "x"}], tools=[])

    def test_arguments_must_be_object(self):
        model, _ = self._model(
            response=_response(tool_calls=[_tool_call("call_1", "search_jobs", '["x"]')])
        )
        with self.assertRaisesRegex(ModelError, "JSON 对象"):
            model.ask([{"role": "user", "content": "x"}], tools=[])

    def test_http_error_wrapped(self):
        model, _ = self._model(error=openai.OpenAIError("boom"))
        with self.assertRaisesRegex(ModelError, "模型服务调用失败"):
            model.ask([{"role": "user", "content": "x"}], tools=[])

    def test_build_model_uses_config(self):
        model = build_model({"api_key": "k", "base_url": "https://example.test", "model": "m"})
        self.assertIsInstance(model, OpenAICompatibleModel)
        self.assertEqual(model._model, "m")


if __name__ == "__main__":
    unittest.main()
