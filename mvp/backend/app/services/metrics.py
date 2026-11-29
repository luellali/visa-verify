"""Versioned assessment coverage without unsupported probability estimates."""

import json
from collections.abc import Sequence

from app.models import VisaFact
from app.services.context_review import context_plan

CHECKPOINTS = (
    "访问目的",
    "行程时长",
    "费用承担",
    "职业",
    "工作状态",
    "收入来源及周期",
    "本人资金来源",
    "旅行预算及币种",
    "是否曾被拒签",
    "拒签经历说明",
    "过往旅行情况",
    "入境日期",
    "离境日期",
    "护照有效期至",
    "费用承担方式",
    "资助人与关系",
    "资助范围",
    "出生日期",
    "同行方式",
    "监护人同意情况",
)
UNKNOWN = {"", "未知", "不知道", "待确认"}


def metric_snapshot(facts: Sequence[VisaFact], input_version: int) -> str:
    latest = {fact.key: fact for fact in facts}
    checkpoints = [
        {
            "name": key,
            "status": (
                "待确认"
                if key not in latest or latest[key].value.strip() in UNKNOWN
                else "材料提取，待核验"
                if latest[key].source_type == "confirmed_document_suggestion"
                else "已自述"
            ),
        }
        for key in CHECKPOINTS
    ]
    result = {
        "config_version": "coverage-unweighted-v3",
        "input_version": input_version,
        "modules": context_plan(list(facts))["modules"],
        "knowledge": None,
        "knowledge_detail": {
            "status": "partial",
            "scope": "当前只展示部分背景与日期；材料、身份和其他适用模块尚未完整评估。",
            "reason": "完成度权重和材料证据核验尚未配置；目前只展示已自述及待确认项目。",
            "checkpoints": checkpoints,
        },
        "simulation": None,
        "simulation_detail": {
            "status": "unavailable",
            "reason": "模拟评分的适用范围、启动门槛及参数尚未经审核，无法给出可信的模拟数值。",
        },
    }
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
