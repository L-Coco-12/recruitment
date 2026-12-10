"""Agent 工具定义与执行器：注册表、参数校验、筛选/期次复用。"""

import unittest

from agent.executor import ToolError, execute_tool
from agent.tools import TOOL_NAMES, TOOLS
from tests.support import MySQLTestCase


class TestToolRegistry(unittest.TestCase):
    def test_exactly_seven_tools(self):
        self.assertEqual(
            TOOL_NAMES,
            {
                "list_snapshots",
                "data_overview",
                "aggregate",
                "salary_summary",
                "skill_analysis",
                "search_jobs",
                "region_totals",
            },
        )
        self.assertEqual(len(TOOLS), 7)

    def test_each_tool_has_schema(self):
        for tool in TOOLS:
            self.assertEqual(tool["type"], "function")
            fn = tool["function"]
            self.assertTrue(fn["name"])
            self.assertTrue(fn["description"])
            self.assertEqual(fn["parameters"]["type"], "object")
            self.assertIn("properties", fn["parameters"])

    def test_unknown_tool_rejected(self):
        with self.assertRaisesRegex(ToolError, "不支持的工具"):
            execute_tool(None, "run_sql", {})


class TestExecutor(MySQLTestCase):
    def test_list_snapshots(self):
        result = execute_tool(self.conn, "list_snapshots", {})
        self.assertEqual([s["label"] for s in result["snapshots"]], ["2018", "2020"])
        self.assertEqual(result["default"], "2020")

    def test_data_overview_uses_latest_by_default(self):
        result = execute_tool(self.conn, "data_overview", {})
        self.assertEqual(result["job_count"], 2)  # 2020 期
        self.assertEqual(result["top_city"], "上海")  # 并列时按名称升序

    def test_unknown_snapshot_falls_back(self):
        result = execute_tool(self.conn, "data_overview", {"snapshot": "missing"})
        self.assertEqual(result["job_count"], 2)

    def test_numeric_snapshot_is_coerced(self):
        result = execute_tool(self.conn, "data_overview", {"snapshot": 2018})
        self.assertEqual(result["job_count"], 4)

    def test_aggregate_invalid_dimension(self):
        with self.assertRaisesRegex(ToolError, "dimension"):
            execute_tool(self.conn, "aggregate", {"dimension": "title"})

    def test_aggregate_clamps_top_n(self):
        result = execute_tool(
            self.conn, "aggregate", {"dimension": "city", "top_n": 0, "snapshot": "2018"}
        )
        self.assertEqual(result["top_n"], 1)
        self.assertEqual(len(result["groups"]), 1)
        result = execute_tool(
            self.conn, "aggregate", {"dimension": "city", "top_n": 9999, "snapshot": "2018"}
        )
        self.assertEqual(result["top_n"], 100)
        self.assertEqual(len(result["groups"]), 2)

    def test_salary_summary(self):
        result = execute_tool(self.conn, "salary_summary", {"snapshot": "2018"})
        self.assertEqual(result["n"], 3)
        self.assertAlmostEqual(result["avg_salary"], 20000.0)
        self.assertAlmostEqual(result["median_salary"], 20000.0)
        self.assertAlmostEqual(result["p25"], 15000.0)
        self.assertAlmostEqual(result["p75"], 25000.0)
        self.assertAlmostEqual(result["min"], 10000.0)
        self.assertAlmostEqual(result["max"], 30000.0)

    def test_skill_analysis_has_data_and_empty_period(self):
        result = execute_tool(self.conn, "skill_analysis", {"snapshot": "2018"})
        self.assertTrue(result["has_skills"])
        self.assertIn("python", [t["skill"] for t in result["top"]])
        result = execute_tool(self.conn, "skill_analysis", {"snapshot": "2020"})
        self.assertFalse(result["has_skills"])
        self.assertEqual(result["top"], [])

    def test_search_jobs_and_empty_keyword(self):
        result = execute_tool(self.conn, "search_jobs", {"keyword": "Java", "snapshot": "2018"})
        self.assertEqual(result["n"], 1)
        self.assertAlmostEqual(result["avg_salary"], 20000.0)
        with self.assertRaisesRegex(ToolError, "关键词"):
            execute_tool(self.conn, "search_jobs", {"keyword": "   "})

    def test_search_jobs_limit_clamped(self):
        result = execute_tool(
            self.conn, "search_jobs", {"keyword": "a", "snapshot": "2018", "limit": 0}
        )
        self.assertEqual(result["limit"], 1)
        self.assertEqual(len(result["samples"]), 1)
        result = execute_tool(
            self.conn, "search_jobs", {"keyword": "a", "snapshot": "2018", "limit": 999}
        )
        self.assertEqual(result["limit"], 20)
        self.assertEqual(len(result["samples"]), 2)

    def test_region_totals(self):
        result = execute_tool(self.conn, "region_totals", {"snapshot": "2018"})
        self.assertEqual(sum(p["n"] for p in result["provinces"]), 4)


if __name__ == "__main__":
    unittest.main()
