"""Agent 配置：无 key 禁用、有 key 启用、默认端点与模型。"""

import unittest

import config


class TestAgentConfig(unittest.TestCase):
    def test_disabled_without_key(self):
        cfg = config.get_agent_config({})
        self.assertFalse(cfg["enabled"])
        self.assertEqual(cfg["api_key"], "")
        self.assertEqual(cfg["base_url"], "https://api.deepseek.com")
        self.assertEqual(cfg["model"], "deepseek-chat")

    def test_enabled_with_key(self):
        cfg = config.get_agent_config({"RECRUIT_AGENT_API_KEY": "sk-test"})
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["api_key"], "sk-test")

    def test_overrides(self):
        cfg = config.get_agent_config({
            "RECRUIT_AGENT_API_KEY": "k",
            "RECRUIT_AGENT_BASE_URL": "https://example.test/v1",
            "RECRUIT_AGENT_MODEL": "custom-model",
        })
        self.assertEqual(cfg["base_url"], "https://example.test/v1")
        self.assertEqual(cfg["model"], "custom-model")

    def test_blank_key_is_disabled(self):
        self.assertFalse(config.get_agent_config({"RECRUIT_AGENT_API_KEY": "   "})["enabled"])


if __name__ == "__main__":
    unittest.main()
