"""命令行入口：单次问答或交互式会话。"""

import sys

from agent.core import run_question
from agent.model import ModelError
from agent.providers import build_model
from config import AGENT
from db import connection

_EXIT_OK = 0
_EXIT_ERROR = 2


def _config_hint():
    return (
        "Agent 未启用：请在 .env 配置 RECRUIT_AGENT_API_KEY，"
        "并按需设置 RECRUIT_AGENT_BASE_URL / RECRUIT_AGENT_MODEL。"
    )


def main(argv=None, model_factory=None, connection_factory=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not AGENT.get("enabled"):
        print(_config_hint(), file=sys.stderr)
        return _EXIT_ERROR

    model_factory = model_factory or build_model
    connection_factory = connection_factory or connection
    question = " ".join(args).strip()

    try:
        model = model_factory(AGENT)
        if question:
            with connection_factory() as conn:
                print(run_question(question, model, conn))
            return _EXIT_OK

        print("招聘数据问答 Agent（输入 exit / quit 退出）")
        history = []
        while True:
            try:
                question = input("问题> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return _EXIT_OK
            if not question:
                continue
            if question.lower() in ("exit", "quit", "q") or question == "退出":
                return _EXIT_OK
            with connection_factory() as conn:
                answer = run_question(question, model, conn, history=history)
            print(answer)
            history.append({"question": question, "answer": answer})
    except ModelError as exc:
        print(f"模型调用失败：{exc}", file=sys.stderr)
        return _EXIT_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
