"""工具执行器：筛选解析、参数校验与查询分发（不接收自由 SQL）。"""

import statistics

import pandas as pd

from agent.tools import TOOL_NAMES
from queries import (
    FILTER_FIELDS,
    get_group_stats,
    get_overview,
    get_province_totals,
    get_salary_values,
    get_skill_cooccurrence,
    get_skill_top,
    get_snapshots,
    parse_filters,
    resolve_snapshot,
    search_jobs,
)


class ToolError(Exception):
    """工具参数或执行错误；会作为 tool_result 返回给模型。"""


def _resolve_filters(conn, args):
    """复用页面筛选解析与期次回退规则（未知期次 -> 最新期）。"""
    raw = args or {}
    cleaned = {}
    for key in ("snapshot", "city", "edu", "exp"):
        value = raw.get(key)
        cleaned[key] = None if value is None else str(value)
    filters = parse_filters(cleaned)
    resolve_snapshot(conn, filters)
    return filters


def _snapshot_label(conn, filters):
    """返回本次查询实际使用的期次标签（未指定期次时为最新期）。"""
    if filters.get("snapshot"):
        return filters["snapshot"]
    current = next(
        (s for s in get_snapshots(conn) if s["id"] == filters.get("snapshot_id")),
        None,
    )
    return current["label"] if current else None


def _clamp_int(value, low, high, name):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ToolError(f"{name} 必须是整数") from None
    return max(low, min(number, high))


def _num(value):
    if value is None or pd.isna(value):
        return None
    return round(float(value), 1)


def _quantile(ordered, q):
    """线性插值分位数；ordered 必须已升序且非空。"""
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * weight)


def _salary_summary(values):
    if not values:
        return {
            "n": 0,
            "avg_salary": None,
            "median_salary": None,
            "p25": None,
            "p75": None,
            "min": None,
            "max": None,
        }
    ordered = sorted(float(value) for value in values)
    return {
        "n": len(ordered),
        "avg_salary": round(statistics.fmean(ordered), 1),
        "median_salary": round(statistics.median(ordered), 1),
        "p25": round(_quantile(ordered, 0.25), 1),
        "p75": round(_quantile(ordered, 0.75), 1),
        "min": round(ordered[0], 1),
        "max": round(ordered[-1], 1),
    }


def execute_tool(conn, name, arguments=None):
    """执行一次工具调用；name 必须来自固定工具集。"""
    if name not in TOOL_NAMES:
        raise ToolError(f"不支持的工具：{name}")
    args = arguments or {}
    if not isinstance(args, dict):
        raise ToolError("工具参数必须是 JSON 对象")

    if name == "list_snapshots":
        snapshots = get_snapshots(conn)
        return {
            "snapshots": snapshots,
            "default": snapshots[-1]["label"] if snapshots else None,
        }

    filters = _resolve_filters(conn, args)
    snapshot = _snapshot_label(conn, filters)

    if name == "data_overview":
        return {"snapshot": snapshot, **get_overview(conn, filters)}

    if name == "aggregate":
        dimension = args.get("dimension")
        if dimension not in FILTER_FIELDS:
            raise ToolError("dimension 只能是 city/edu/exp")
        top_n = _clamp_int(args.get("top_n", 10), 1, 100, "top_n")
        frame = get_group_stats(conn, dimension, filters)
        groups = [
            {
                "value": None if pd.isna(row["value"]) else str(row["value"]),
                "n": int(row["n"]),
                "avg_salary": _num(row["avg_salary"]),
                "median_salary": _num(row["median_salary"]),
            }
            for _, row in frame.head(top_n).iterrows()
        ]
        return {"snapshot": snapshot, "dimension": dimension, "top_n": top_n, "groups": groups}

    if name == "salary_summary":
        return {
            "snapshot": snapshot,
            **_salary_summary(get_salary_values(conn, filters)),
        }

    if name == "skill_analysis":
        top_n = _clamp_int(args.get("top_n", 15), 1, 30, "top_n")
        snapshot_id = filters["snapshot_id"]
        top = get_skill_top(conn, top_n=top_n, snapshot_id=snapshot_id)
        if not top:
            return {
                "snapshot": snapshot,
                "has_skills": False,
                "top": [],
                "cooccurrence": {"skills": [], "matrix": []},
            }
        co = get_skill_cooccurrence(
            conn, top_n=min(top_n, 12), snapshot_id=snapshot_id
        )
        return {
            "snapshot": snapshot,
            "has_skills": True,
            "top": top,
            "cooccurrence": co,
        }

    if name == "search_jobs":
        limit = _clamp_int(args.get("limit", 10), 1, 20, "limit")
        try:
            result = search_jobs(conn, args.get("keyword"), filters, limit=limit)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc
        result["snapshot"] = snapshot
        return result

    if name == "region_totals":
        return {"snapshot": snapshot, "provinces": get_province_totals(conn, filters)}

    raise ToolError(f"不支持的工具：{name}")
