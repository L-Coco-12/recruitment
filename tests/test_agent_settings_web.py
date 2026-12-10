"""设置页与用户级 Key 解析：掩码、保存/清除、回退与问答接口。"""

import unittest
from unittest.mock import patch

from agent.credentials import get_user_agent_config, save_user_agent_config
from tests.support import TEST_USER, MySQLTestCase

ENABLED = {
    "enabled": True,
    "api_key": "server-key",
    "base_url": "https://server",
    "model": "server-model",
}
DISABLED = {
    "enabled": False,
    "api_key": "",
    "base_url": "https://api.deepseek.com",
    "model": "deepseek-chat",
}


class TestAgentSettingsWeb(MySQLTestCase):
    def setUp(self):
        super().setUp()
        self.app.config["AGENT"] = dict(ENABLED)
        with self.conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username=%s", (TEST_USER,))
            self.user_id = cur.fetchone()[0]
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.user_id
            sess["username"] = TEST_USER

    def test_settings_requires_login(self):
        client = self.app.test_client()
        response = client.get("/settings/agent")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_get_masks_saved_key(self):
        save_user_agent_config(
            self.conn, self.user_id, "sk-secret-1234", "https://user", "um"
        )
        response = self.client.get("/settings/agent")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("****1234", html)
        self.assertNotIn("sk-secret-1234", html)

    def test_post_saves_and_redirects(self):
        response = self.client.post(
            "/settings/agent",
            data={
                "action": "save",
                "api_key": "sk-new-5678",
                "base_url": "https://user",
                "model": "um",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/settings/agent", response.headers["Location"])
        self.conn.commit()  # 结束测试连接的事务快照，读到路由连接写入的行
        cfg = get_user_agent_config(self.conn, self.user_id)
        self.assertEqual(cfg["api_key"], "sk-new-5678")
        self.assertEqual(cfg["base_url"], "https://user")

    def test_post_keeps_existing_key_when_blank(self):
        save_user_agent_config(self.conn, self.user_id, "sk-old-1234", "https://old", "om")
        response = self.client.post(
            "/settings/agent",
            data={
                "action": "save",
                "api_key": "",
                "base_url": "https://new",
                "model": "nm",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.conn.commit()
        cfg = get_user_agent_config(self.conn, self.user_id)
        self.assertEqual(cfg["api_key"], "sk-old-1234")
        self.assertEqual(cfg["base_url"], "https://new")
        self.assertEqual(cfg["model"], "nm")

    def test_post_clear(self):
        save_user_agent_config(self.conn, self.user_id, "sk-old-1234", "https://old", "om")
        response = self.client.post("/settings/agent", data={"action": "clear"})
        self.assertEqual(response.status_code, 302)
        self.conn.commit()
        self.assertIsNone(get_user_agent_config(self.conn, self.user_id))

    def test_post_rejects_empty_key_without_existing(self):
        response = self.client.post(
            "/settings/agent",
            data={
                "action": "save",
                "api_key": "",
                "base_url": "https://user",
                "model": "um",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("请填写 API Key", response.get_data(as_text=True))
        self.assertIsNone(get_user_agent_config(self.conn, self.user_id))

    def test_post_rejects_bad_base_url(self):
        response = self.client.post(
            "/settings/agent",
            data={
                "action": "save",
                "api_key": "sk-1",
                "base_url": "ftp://x",
                "model": "um",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("http", response.get_data(as_text=True))

    def test_assistant_uses_user_key_over_server(self):
        save_user_agent_config(
            self.conn, self.user_id, "sk-user-9999", "https://user", "um"
        )
        with patch("web.assistant.build_model") as build, patch(
            "web.assistant.run_question", return_value="答案"
        ):
            response = self.client.post("/assistant/ask", json={"question": "你好"})
        self.assertEqual(response.status_code, 200)
        build.assert_called_once()
        cfg = build.call_args.args[0]
        self.assertEqual(cfg["api_key"], "sk-user-9999")
        self.assertEqual(cfg["base_url"], "https://user")

    def test_assistant_falls_back_to_server_key(self):
        with patch("web.assistant.build_model") as build, patch(
            "web.assistant.run_question", return_value="答案"
        ):
            response = self.client.post("/assistant/ask", json={"question": "你好"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(build.call_args.args[0]["api_key"], "server-key")

    def test_assistant_503_without_any_key(self):
        self.app.config["AGENT"] = dict(DISABLED)
        with patch("web.assistant.build_model") as build:
            response = self.client.post("/assistant/ask", json={"question": "你好"})
        self.assertEqual(response.status_code, 503)
        build.assert_not_called()

    def test_assistant_page_prompts_settings_without_key(self):
        self.app.config["AGENT"] = dict(DISABLED)
        response = self.client.get("/assistant")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("/settings/agent", html)
        self.assertNotIn("/assistant/ask", html)

    def test_assistant_page_shows_form_with_user_key(self):
        save_user_agent_config(
            self.conn, self.user_id, "sk-user-9999", "https://user", "um"
        )
        self.app.config["AGENT"] = dict(DISABLED)
        response = self.client.get("/assistant")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("/assistant/ask", html)


if __name__ == "__main__":
    unittest.main()
