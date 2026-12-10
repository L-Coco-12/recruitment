"""用户级模型凭据：加密存储、隔离、清除、掩码与优先级。"""

import unittest

from agent.credentials import (
    clear_user_agent_config,
    get_user_agent_config,
    mask_api_key,
    resolve_user_agent_config,
    save_user_agent_config,
)
from tests.support import MySQLTestCase


class TestMask(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(mask_api_key("sk-1234567890"), "****7890")
        self.assertEqual(mask_api_key("abc"), "****")
        self.assertEqual(mask_api_key(""), "")


class TestCredentials(MySQLTestCase):
    def _user_id(self, username="test_user"):
        with self.conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username=%s", (username,))
            return cur.fetchone()[0]

    def test_save_get_roundtrip_and_encrypted_at_rest(self):
        user_id = self._user_id()
        save_user_agent_config(
            self.conn, user_id, "sk-secret-1234", "https://example.test", "m1"
        )
        cfg = get_user_agent_config(self.conn, user_id)
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["api_key"], "sk-secret-1234")
        self.assertEqual(cfg["base_url"], "https://example.test")
        self.assertEqual(cfg["model"], "m1")
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT api_key_encrypted FROM user_agent_settings WHERE user_id=%s",
                (user_id,),
            )
            raw = cur.fetchone()[0]
        self.assertNotIn("sk-secret-1234", raw)

    def test_update_and_clear(self):
        user_id = self._user_id()
        save_user_agent_config(self.conn, user_id, "sk-one", "https://a", "m1")
        save_user_agent_config(self.conn, user_id, "sk-two", "https://b", "m2")
        cfg = get_user_agent_config(self.conn, user_id)
        self.assertEqual(
            (cfg["api_key"], cfg["base_url"], cfg["model"]),
            ("sk-two", "https://b", "m2"),
        )
        clear_user_agent_config(self.conn, user_id)
        self.assertIsNone(get_user_agent_config(self.conn, user_id))

    def test_user_isolation(self):
        with self.conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
                ("other_user", "x"),
            )
            other_id = cur.lastrowid
        self.conn.commit()
        save_user_agent_config(self.conn, self._user_id(), "sk-a", "https://a", "m1")
        save_user_agent_config(self.conn, other_id, "sk-b", "https://b", "m2")
        self.assertEqual(get_user_agent_config(self.conn, self._user_id())["api_key"], "sk-a")
        self.assertEqual(get_user_agent_config(self.conn, other_id)["api_key"], "sk-b")

    def test_invalid_token_returns_none(self):
        user_id = self._user_id()
        with self.conn.cursor() as cur:
            cur.execute(
                "INSERT INTO user_agent_settings (user_id, api_key_encrypted, base_url, model) "
                "VALUES (%s, %s, %s, %s)",
                (user_id, "not-a-valid-token", "https://a", "m"),
            )
        self.conn.commit()
        self.assertIsNone(get_user_agent_config(self.conn, user_id))

    def test_resolve_prefers_user_then_server(self):
        user_id = self._user_id()
        server = {
            "api_key": "server-key",
            "base_url": "https://server",
            "model": "sm",
            "enabled": True,
        }
        self.assertEqual(resolve_user_agent_config(self.conn, user_id, server), server)
        save_user_agent_config(self.conn, user_id, "user-key", "https://user", "um")
        resolved = resolve_user_agent_config(self.conn, user_id, server)
        self.assertEqual(resolved["api_key"], "user-key")
        clear_user_agent_config(self.conn, user_id)
        self.assertEqual(resolve_user_agent_config(self.conn, user_id, server), server)
        self.assertFalse(
            resolve_user_agent_config(self.conn, user_id, {"enabled": False})["enabled"]
        )


if __name__ == "__main__":
    unittest.main()
