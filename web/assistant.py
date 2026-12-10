"""数据问答页与用户级 Key 设置路由：登录门卫由应用工厂统一提供。"""

from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from agent.core import run_question
from agent.credentials import (
    clear_user_agent_config,
    get_user_agent_config,
    mask_api_key,
    resolve_user_agent_config,
    save_user_agent_config,
)
from agent.model import ModelError
from agent.providers import build_model
from db import get_db

bp = Blueprint("assistant", __name__)

MAX_HISTORY_TURNS = 10
MAX_TEXT_LENGTH = 2000
MAX_API_KEY_LENGTH = 512
MAX_BASE_URL_LENGTH = 255
MAX_MODEL_LENGTH = 100
DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


def _server_config():
    return current_app.config.get("AGENT", {})


def _effective_config(conn):
    """用户 Key 优先；未配置时回退服务端 Key。"""
    return resolve_user_agent_config(conn, session.get("user_id"), _server_config())


def _validate_history(history):
    if history is None:
        return []
    if not isinstance(history, list) or len(history) > MAX_HISTORY_TURNS:
        raise ValueError(f"history 必须是不超过 {MAX_HISTORY_TURNS} 轮的数组")
    cleaned = []
    for turn in history:
        if not isinstance(turn, dict):
            raise ValueError("history 中的每一轮必须是对象")
        question = str(turn.get("question") or "").strip()
        answer = str(turn.get("answer") or "").strip()
        if (
            not question
            or len(question) > MAX_TEXT_LENGTH
            or len(answer) > MAX_TEXT_LENGTH
        ):
            raise ValueError("history 中的问题/答案不能为空或过长")
        cleaned.append({"question": question, "answer": answer})
    return cleaned


@bp.route("/assistant")
def index():
    enabled = bool(_effective_config(get_db()).get("enabled"))
    return render_template(
        "assistant.html", page="assistant", filters={}, agent_enabled=enabled
    )


@bp.route("/assistant/ask", methods=["POST"])
def ask():
    conn = get_db()
    config = _effective_config(conn)
    if not config.get("enabled"):
        return (
            jsonify({"error": "Agent 未启用：请先在 API 设置中填写你的 Key"}),
            503,
        )

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400

    question = str(payload.get("question") or "").strip()
    if not question:
        return jsonify({"error": "问题不能为空"}), 400
    if len(question) > MAX_TEXT_LENGTH:
        return jsonify({"error": "问题过长"}), 400

    try:
        history = _validate_history(payload.get("history"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        model = build_model(config)
        answer = run_question(question, model, conn, history=history)
    except ModelError as exc:
        return jsonify({"error": f"模型调用失败：{exc}"}), 502

    return jsonify({"answer": answer})


@bp.route("/settings/agent", methods=["GET", "POST"])
def settings():
    conn = get_db()
    user_id = session.get("user_id")
    server = _server_config()
    current = get_user_agent_config(conn, user_id)
    error = None

    if request.method == "POST":
        action = (request.form.get("action") or "save").strip()
        if action == "clear":
            clear_user_agent_config(conn, user_id)
            return redirect(url_for("assistant.settings", cleared=1))

        api_key = (request.form.get("api_key") or "").strip()
        base_url = (
            (request.form.get("base_url") or "").strip()
            or server.get("base_url")
            or DEFAULT_BASE_URL
        )
        model = (
            (request.form.get("model") or "").strip()
            or server.get("model")
            or DEFAULT_MODEL
        )

        if len(api_key) > MAX_API_KEY_LENGTH:
            error = "API Key 过长"
        elif not base_url.startswith(("http://", "https://")) or len(base_url) > MAX_BASE_URL_LENGTH:
            error = "Base URL 必须以 http:// 或 https:// 开头，且不超过 255 个字符"
        elif not model or len(model) > MAX_MODEL_LENGTH:
            error = "模型名不能为空且不能超过 100 个字符"
        elif not api_key and not current:
            error = "请填写 API Key"
        else:
            save_user_agent_config(
                conn,
                user_id,
                api_key or current["api_key"],
                base_url,
                model,
            )
            return redirect(url_for("assistant.settings", saved=1))

    submitted_base_url = request.form.get("base_url") if request.method == "POST" else None
    submitted_model = request.form.get("model") if request.method == "POST" else None
    view = {
        "masked_key": mask_api_key(current["api_key"]) if current else "",
        "has_user_key": bool(current),
        "server_has_key": bool(server.get("enabled")),
        "base_url": submitted_base_url
        or (current["base_url"] if current else (server.get("base_url") or DEFAULT_BASE_URL)),
        "model": submitted_model
        or (current["model"] if current else (server.get("model") or DEFAULT_MODEL)),
        "saved": request.args.get("saved") == "1",
        "cleared": request.args.get("cleared") == "1",
    }
    return render_template(
        "agent_settings.html", page="settings", filters={}, error=error, **view
    )
