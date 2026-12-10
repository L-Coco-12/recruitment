"""模型厂商适配层：首版实现 DeepSeek 的 OpenAI 兼容 chat/completions。"""

import json

import openai

from agent.model import ModelError, ModelReply, ToolCall


def to_openai_messages(messages):
    """把 Agent 内部消息结构转换为 OpenAI chat/completions 的 messages。"""
    out = []
    for message in messages:
        role = message["role"]
        if role == "tool":
            out.append({
                "role": "tool",
                "tool_call_id": message["tool_call_id"],
                "content": message["content"],
            })
            continue
        item = {"role": role, "content": message.get("content") or ""}
        calls = message.get("tool_calls") or []
        if role == "assistant" and calls:
            item["tool_calls"] = [
                {
                    "id": call.id or f"call_{index}",
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": json.dumps(call.arguments, ensure_ascii=False),
                    },
                }
                for index, call in enumerate(calls)
            ]
        out.append(item)
    return out


class OpenAICompatibleModel:
    """OpenAI-compatible 适配器：DeepSeek 及同类端点共用。"""

    def __init__(self, api_key, base_url, model, client=None):
        self._model = model
        if client is None:
            client = openai.OpenAI(api_key=api_key, base_url=base_url)
        self._client = client

    def ask(self, messages, tools=None):
        kwargs = {
            "model": self._model,
            "messages": to_openai_messages(messages),
            "max_tokens": 4096,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        try:
            response = self._client.chat.completions.create(**kwargs)
        except openai.OpenAIError as exc:
            raise ModelError(f"模型服务调用失败：{exc}") from exc

        choice = response.choices[0]
        message = choice.message
        tool_calls = []
        for index, call in enumerate(message.tool_calls or []):
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError as exc:
                raise ModelError("模型返回的工具参数不是有效 JSON") from exc
            if not isinstance(arguments, dict):
                raise ModelError("模型返回的工具参数必须是 JSON 对象")
            tool_calls.append(
                ToolCall(
                    id=call.id or f"call_{index}",
                    name=call.function.name,
                    arguments=arguments,
                )
            )
        content = message.content or ""
        if getattr(choice, "finish_reason", None) == "length":
            note = "（回答因模型输出长度限制被截断，请重试或缩小问题范围）"
            content = f"{content.rstrip()}\n\n{note}" if content.strip() else note
        return ModelReply(content=content, tool_calls=tool_calls)


def build_model(config):
    """按配置创建模型客户端（构造时不发起网络请求）。"""
    return OpenAICompatibleModel(
        api_key=config["api_key"],
        base_url=config["base_url"],
        model=config["model"],
    )
