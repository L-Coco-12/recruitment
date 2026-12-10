"""Agent 工具定义：JSON Schema 形式的固定只读工具集。"""

_FILTERS = {
    "snapshot": {"type": "string", "description": "期次标签（如 2018 / 2020）；省略时使用最新一期"},
    "city": {"type": "string", "description": "城市名（如 杭州）；省略为全部城市"},
    "edu": {"type": "string", "description": "学历档位：博士/硕士/本科/大专/高中及以下/不限"},
    "exp": {"type": "string", "description": "经验档位：应届生/1年以内/1-3年/3-5年/5-10年/10年以上/不限"},
}


def _filters(**extra):
    """复制筛选属性并附加工具专属参数，避免共享字典被修改。"""
    return {**_FILTERS, **extra}


def _tool(name, description, properties=None, required=None):
    parameters = {
        "type": "object",
        "properties": properties or {},
        "additionalProperties": False,
    }
    if required:
        parameters["required"] = required
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters,
        },
    }


TOOLS = [
    _tool(
        "list_snapshots",
        "列出可用期次（如 2018、2020）及默认最新期。回答涉及期次时先调用。",
    ),
    _tool(
        "data_overview",
        "返回筛选后的岗位总数、平均薪资、岗位最多的城市、最高频技能关键词。技能指标来自当前期次全量技能数据。",
        _filters(),
    ),
    _tool(
        "aggregate",
        "按城市/学历/经验分组，返回每组岗位数、平均薪资与中位薪资，按岗位数降序。",
        _filters(
            dimension={
                "type": "string",
                "enum": ["city", "edu", "exp"],
                "description": "分组维度：city=城市，edu=学历，exp=经验",
            },
            top_n={
                "type": "integer",
                "minimum": 1,
                "maximum": 100,
                "default": 10,
                "description": "返回的分组数量，默认 10，最大 100",
            },
        ),
        required=["dimension"],
    ),
    _tool(
        "salary_summary",
        "返回筛选后薪资样本数、平均值、中位数、P25/P75 与最小/最大值；薪资缺失的记录不参与统计。",
        _filters(),
    ),
    _tool(
        "skill_analysis",
        "统计当前期次的技能词频与共现。技能统计不参与城市/学历/经验筛选；当前期次无技能数据时返回 has_skills=false，不得回退其他期次。",
        {
            "snapshot": _FILTERS["snapshot"],
            "top_n": {
                "type": "integer",
                "minimum": 1,
                "maximum": 30,
                "default": 15,
                "description": "返回的技能数量，默认 15，最大 30",
            },
        },
    ),
    _tool(
        "search_jobs",
        "按岗位名或公司名称关键词检索岗位（英文大小写不敏感），返回命中数、薪资统计与样例；可与期次/城市/学历/经验筛选组合。关键词为空时工具会报错。",
        _filters(
            keyword={"type": "string", "description": "岗位名或公司名称中的关键词，不能为空"},
            limit={
                "type": "integer",
                "minimum": 1,
                "maximum": 20,
                "default": 10,
                "description": "返回的样例岗位数量，默认 10，最大 20",
            },
        ),
        required=["keyword"],
    ),
    _tool(
        "region_totals",
        "按省份汇总筛选后的岗位数（城市→省份映射），用于地域类问题。",
        _filters(),
    ),
]

TOOL_NAMES = frozenset(tool["function"]["name"] for tool in TOOLS)
