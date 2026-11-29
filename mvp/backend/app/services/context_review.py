"""Narrow, explicit applicability rules for a UK visitor development build."""

from datetime import date

from app.models import VisaFact

SUPPORT_SOURCE = "https://www.gov.uk/government/publications/visitor-visa-guide-to-supporting-documents/guide-to-supporting-documents-visiting-the-uk"
CHILD_SOURCE = "https://www.gov.uk/standard-visitor/if-youre-under-18"
HISTORY_SOURCE = "https://www.gov.uk/government/publications/visit-guidance/visit-caseworker-guidance-accessible--2"
UNKNOWN = {"", "未知", "不知道", "待确认", "未填写"}


def context_plan(facts: list[VisaFact]) -> dict:
    latest = {fact.key: fact.value.strip() for fact in facts}
    support = latest.get("费用承担方式", "")
    support_state = (
        "applicable"
        if support in {"第三方", "共同承担"}
        else "not_applicable"
        if support == "本人"
        else "unknown"
    )
    own_funds_state = (
        "applicable"
        if support in {"本人", "共同承担"}
        else "not_applicable"
        if support == "第三方"
        else "unknown"
    )
    employment = latest.get("工作状态", "")
    refusal = latest.get("是否曾被拒签", "")
    refusal_state = (
        "applicable"
        if refusal == "有"
        else "not_applicable"
        if refusal == "无"
        else "unknown"
    )
    employment_state = (
        "applicable"
        if employment in {"在职", "自雇"}
        else "not_applicable"
        if employment in {"学生", "退休", "无业"}
        else "unknown"
    )
    try:
        birth = date.fromisoformat(latest.get("出生日期", ""))
        arrival = date.fromisoformat(latest.get("入境日期", ""))
        if birth > arrival:
            raise ValueError("Birth is after arrival")
        age = (
            arrival.year
            - birth.year
            - ((arrival.month, arrival.day) < (birth.month, birth.day))
        )
        minor_state = "applicable" if age < 18 else "not_applicable"
    except ValueError:
        minor_state = "unknown"
    modules = [
        {"key": "third_party", "label": "第三方支持", "status": support_state},
        {"key": "minor", "label": "未成年人出行", "status": minor_state},
        {"key": "employment", "label": "工作与收入", "status": employment_state},
        {"key": "own_funds", "label": "本人资金与流水", "status": own_funds_state},
        {"key": "travel_history", "label": "旅行及签证历史", "status": "applicable"},
    ]
    checks = []

    def add(key: str, label: str, question: str, status: str, source: str, accept=None):
        value = latest.get(label, "")
        if status == "applicable":
            missing = value in UNKNOWN if accept is None else value not in accept
            outcome = "missing" if missing else "provided"
        else:
            outcome = status
        checks.append(
            {"key": key, "question": question, "outcome": outcome, "source": source}
        )

    add(
        "context:refusal-status-v1",
        "是否曾被拒签",
        "是否曾有签证申请被拒绝？不确定时可以先标记待确认。",
        "applicable",
        HISTORY_SOURCE,
        {"有", "无"},
    )
    add(
        "context:refusal-details-v1",
        "拒签经历说明",
        "请根据已有记录说明曾被拒签的情况及之后发生的相关变化；不清楚的内容先保留待确认。",
        refusal_state,
        HISTORY_SOURCE,
    )
    add(
        "context:travel-history-v1",
        "过往旅行情况",
        "请概述相关过往旅行情况；没有出境经历也可以如实说明。",
        "applicable",
        HISTORY_SOURCE,
    )
    add(
        "context:employment-income-v1",
        "收入来源及周期",
        "请说明目前的收入来源和周期；如填写金额，也请注明币种及税前或税后。",
        employment_state,
        SUPPORT_SOURCE,
    )
    add(
        "context:own-funds-source-v1",
        "本人资金来源",
        "用于这次旅行的本人资金来自哪里？",
        own_funds_state,
        SUPPORT_SOURCE,
    )
    add(
        "context:travel-budget-v1",
        "旅行预算及币种",
        "预计本人承担的旅行开支是多少？请注明币种。",
        own_funds_state,
        SUPPORT_SOURCE,
    )
    add(
        "context:sponsor-relationship-v1",
        "资助人与关系",
        "谁提供资助，你们是什么关系？",
        support_state,
        SUPPORT_SOURCE,
    )
    add(
        "context:sponsor-support-v1",
        "资助范围",
        "资助人会承担哪些旅行费用或住宿？",
        support_state,
        SUPPORT_SOURCE,
    )
    add(
        "context:minor-travel-party-v1",
        "同行方式",
        "未成年人是否独自旅行？",
        minor_state,
        CHILD_SOURCE,
        {"独自", "有人陪同"},
    )
    alone_state = (
        "applicable"
        if minor_state == "applicable" and latest.get("同行方式") == "独自"
        else "not_applicable"
        if minor_state == "not_applicable"
        or (minor_state == "applicable" and latest.get("同行方式") == "有人陪同")
        else "unknown"
    )
    add(
        "context:minor-consent-v1",
        "监护人同意情况",
        "请确认是否已取得父母或监护人的书面旅行同意。",
        alone_state,
        CHILD_SOURCE,
        {"已取得"},
    )
    return {"modules": modules, "checks": checks}
