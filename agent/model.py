"""厂商无关的模型接口：``ask(messages, tools)`` 的输入输出结构与错误类型。"""

from dataclasses import dataclass, field


@dataclass
class ToolCall:
    """模型请求执行的一次工具调用。"""

    name: str
    arguments: dict
    id: str | None = None


@dataclass
class ModelReply:
    """模型一次回复：文字内容与（可能为空的）工具调用列表。"""

    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class ModelError(Exception):
    """模型服务失败；消息可直接展示给用户。"""
