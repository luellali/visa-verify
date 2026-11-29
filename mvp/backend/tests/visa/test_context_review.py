import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_current_user, get_db
from app.api.routes.visa import router
from app.models import User


def test_conditional_modules_apply_recheck_and_preserve_history():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="context@example.com", hashed_password="test")
    app = FastAPI()
    app.include_router(router)

    def sessions():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = sessions
    app.dependency_overrides[get_current_user] = lambda: owner
    client = TestClient(app, headers={"Authorization": "Bearer test"})
    app_id = client.post("/visa/applications", json={"destination": "GB"}).json()["id"]
    base = f"/visa/applications/{app_id}"

    def put(key, value):
        assert (
            client.post(base + "/facts", json={"key": key, "value": value}).status_code
            == 201
        )

    def statuses():
        return {i["rule_key"]: i["status"] for i in client.get(base).json()["issues"]}

    initial = {m["key"]: m["status"] for m in client.get(base).json()["review_modules"]}
    assert initial["third_party"] == "unknown"
    assert initial["minor"] == "unknown"
    assert initial["own_funds"] == "unknown"
    assert initial["employment"] == "unknown"
    assert initial["travel_history"] == "applicable"
    assert client.post(base + "/context-review").status_code == 201
    assert statuses()["context:refusal-status-v1"] == "open"
    assert statuses()["context:travel-history-v1"] == "open"
    assert "context:refusal-details-v1" not in statuses()
    put("是否曾被拒签", "有")
    assert statuses()["context:refusal-status-v1"] == "resolved"
    assert statuses()["context:refusal-details-v1"] == "open"
    put("拒签经历说明", "曾有拒签，本次拟补充说明")
    assert statuses()["context:refusal-details-v1"] == "resolved"
    put("是否曾被拒签", "无")
    assert statuses()["context:refusal-details-v1"] == "not_applicable"
    put("是否曾被拒签", "待确认")
    assert statuses()["context:refusal-status-v1"] == "open"
    assert statuses()["context:refusal-details-v1"] == "open"
    put("过往旅行情况", "没有出境经历")
    assert statuses()["context:travel-history-v1"] == "resolved"
    put("工作状态", "在职")
    assert statuses()["context:employment-income-v1"] == "open"
    put("收入来源及周期", "每月工资，币种待确认")
    assert statuses()["context:employment-income-v1"] == "resolved"
    put("工作状态", "待确认")
    assert statuses()["context:employment-income-v1"] == "open"
    put("费用承担方式", "第三方")
    assert statuses()["context:sponsor-relationship-v1"] == "open"
    assert statuses()["context:sponsor-support-v1"] == "open"
    put("资助人与关系", "家人")
    assert statuses()["context:sponsor-relationship-v1"] == "resolved"
    put("费用承担方式", "本人")
    assert statuses()["context:sponsor-support-v1"] == "not_applicable"
    assert statuses()["context:own-funds-source-v1"] == "open"
    put("本人资金来源", "工资储蓄")
    assert statuses()["context:own-funds-source-v1"] == "resolved"
    put("费用承担方式", "第三方")
    assert statuses()["context:own-funds-source-v1"] == "not_applicable"
    put("费用承担方式", "本人")
    assert statuses()["context:own-funds-source-v1"] == "resolved"
    put("费用承担方式", "待确认")
    assert statuses()["context:sponsor-support-v1"] == "open"
    put("费用承担方式", "第三方")
    assert statuses()["context:sponsor-support-v1"] == "open"
    put("出生日期", "2014-01-01")
    put("入境日期", "2027-05-10")
    assert statuses()["context:minor-travel-party-v1"] == "open"
    put("同行方式", "独自")
    assert statuses()["context:minor-consent-v1"] == "open"
    put("监护人同意情况", "已取得")
    assert statuses()["context:minor-consent-v1"] == "resolved"
    put("监护人同意情况", "待确认")
    assert statuses()["context:minor-consent-v1"] == "open"
    events = client.get(base).json()["issue_events"]
    assert any(e["action"] == "not_applicable" for e in events)
    assert any(e["action"] == "reopened" for e in events)
