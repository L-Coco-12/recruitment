"""Web 问答页：登录门卫、无 key 降级、参数校验与假模型回答。"""

import unittest
from unittest.mock import patch

from agent.model import ModelError
from web import create_app

ENABLED = {"enabled": True, "api_key": "k", "base_url": "x", "model": "m"}
DISABLED = {"enabled": False, "api_key": "", "base_url": "x", "model": "m"}


class TestAssistantWeb(unittest.TestCase):
    def _app(self, agent=ENABLED):
        return create_app({"TESTING": True, "SECRET_KEY": "test", "AGENT": agent})

    def _login(self, client):
        with client.session_transaction() as sess:
            sess["user_id"] = 1
            sess["username"] = "tester"

    def test_login_required(self):
        client = self._app().test_client()
        response = client.get("/assistant")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_page_renders_when_enabled(self):
        client = self._app().test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=ENABLED
        ):
            response = client.get("/assistant")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/assistant/ask", response.data)
        self.assertIn(b'href="/assistant"', response.data)  # 导航入口

    def test_page_persists_chat_in_session_storage(self):
        """模板回归守卫：聊天记录按登录用户写入 sessionStorage，并提供清空按钮。"""
        client = self._app().test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=ENABLED
        ):
            response = client.get("/assistant")
        html = response.get_data(as_text=True)
        self.assertIn('data-user="tester"', html)
        self.assertIn("sessionStorage", html)
        self.assertIn("recruit-agent-chat", html)
        self.assertIn('id="chat-clear"', html)
        self.assertIn("chat-thinking", html)
        self.assertIn("Agent 正在思考", html)
        self.assertIn("chat_markdown.js", html)
        self.assertIn("chat-status", html)
        self.assertIn("clear-feedback", html)

    def test_page_without_key_prompts_settings(self):
        client = self._app(DISABLED).test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=DISABLED
        ):
            response = client.get("/assistant")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("未启用", html)
        self.assertIn("/settings/agent", html)
        self.assertNotIn("/assistant/ask", html)
        self.assertIn('href="/assistant"', html)  # 导航入口对登录用户常显

    def test_ask_requires_login(self):
        client = self._app().test_client()
        response = client.post("/assistant/ask", json={"question": "你好"})
        self.assertEqual(response.status_code, 302)

    def test_ask_disabled_returns_503(self):
        client = self._app(DISABLED).test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=DISABLED
        ):
            response = client.post("/assistant/ask", json={"question": "你好"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("error", response.get_json())

    def test_ask_rejects_empty_question(self):
        client = self._app().test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=ENABLED
        ):
            response = client.post("/assistant/ask", json={"question": "   "})
        self.assertEqual(response.status_code, 400)

    def test_ask_rejects_too_much_history(self):
        client = self._app().test_client()
        self._login(client)
        history = [{"question": f"q{i}", "answer": f"a{i}"} for i in range(11)]
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=ENABLED
        ):
            response = client.post(
                "/assistant/ask", json={"question": "现在", "history": history}
            )
        self.assertEqual(response.status_code, 400)

    def test_ask_returns_answer_with_fake_model(self):
        client = self._app().test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=ENABLED
        ), patch("web.assistant.build_model", return_value=object()), patch(
            "web.assistant.run_question", return_value="答案"
        ) as run:
            response = client.post(
                "/assistant/ask",
                json={
                    "question": "2020 年平均薪资？",
                    "history": [{"question": "你好", "answer": "你好"}],
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"answer": "答案"})
        run.assert_called_once()
        args, kwargs = run.call_args
        self.assertEqual(args[0], "2020 年平均薪资？")
        self.assertEqual(kwargs["history"], [{"question": "你好", "answer": "你好"}])

    def test_ask_wraps_model_error(self):
        client = self._app().test_client()
        self._login(client)
        with patch("web.assistant.get_db", return_value=object()), patch(
            "web.assistant.resolve_user_agent_config", return_value=ENABLED
        ), patch("web.assistant.build_model", return_value=object()), patch(
            "web.assistant.run_question",
            side_effect=ModelError("模型服务调用失败：boom"),
        ):
            response = client.post("/assistant/ask", json={"question": "你好"})
        self.assertEqual(response.status_code, 502)
        self.assertIn("模型调用失败", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
