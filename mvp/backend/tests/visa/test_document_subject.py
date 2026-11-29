import json
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_current_user, get_db
from app.api.routes import visa
from app.models import User, VisaFact


def test_changed_document_subject_invalidates_only_current_sourced_facts(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("VISA_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(visa.settings, "STORAGE_PROVIDER", "local")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="owner@example.com", hashed_password="test")
    other = User(id=uuid.uuid4(), email="other@example.com", hashed_password="test")
    current = [owner]
    app = FastAPI()
    app.include_router(visa.router)

    def db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = db
    app.dependency_overrides[get_current_user] = lambda: current[0]
    client = TestClient(app, headers={"Authorization": "Bearer test"})
    app_id = client.post("/visa/applications", json={}).json()["id"]
    base = f"/visa/applications/{app_id}"
    document = client.post(
        base + "/documents",
        files={"file": ("test.pdf", b"%PDF-1.4\ntest", "application/pdf")},
    ).json()
    url = base + f"/documents/{document['id']}/metadata"

    def update(subject):
        version = client.get(base).json()["application"]["input_version"]
        return client.post(
            url,
            json={
                "category": "护照",
                "subject": subject,
                "expected_input_version": version,
            },
        )

    assert update("本人").status_code == 200
    client.post(base + "/basic-review")
    with Session(engine) as session:
        sourced = VisaFact(
            application_id=uuid.UUID(app_id),
            key="访问目的",
            value="旅游",
            source_type="confirmed_document_suggestion",
            source_ref=json.dumps({"document_id": document["id"]}),
        )
        session.add(sourced)
        session.commit()
    client.post(base + "/basic-review")
    assert (
        next(
            i
            for i in client.get(base).json()["issues"]
            if i["rule_key"] == "basic:purpose"
        )["status"]
        == "resolved"
    )
    current[0] = other
    assert (
        client.post(
            url,
            json={"category": "护照", "subject": "其他人", "expected_input_version": 1},
        ).status_code
        == 404
    )
    current[0] = owner
    assert update("其他人").status_code == 200
    detail = client.get(base).json()
    purpose = [f for f in detail["facts"] if f["key"] == "访问目的"]
    assert [f["value"] for f in purpose] == ["旅游", "待确认"]
    assert purpose[-1]["source_type"] == "document_subject_changed"
    assert purpose[-1]["supersedes_id"] == purpose[0]["id"]
    assert (
        next(i for i in detail["issues"] if i["rule_key"] == "basic:purpose")["status"]
        == "open"
    )
    assert (
        client.get(base + f"/documents/{document['id']}").content == b"%PDF-1.4\ntest"
    )
    legacy = client.post(
        base + "/documents",
        files={"file": ("legacy.pdf", b"%PDF-1.4\nlegacy", "application/pdf")},
    ).json()
    with Session(engine) as session:
        session.add(
            VisaFact(
                application_id=uuid.UUID(app_id),
                key="行程时长",
                value="十天",
                source_type="confirmed_document_suggestion",
                source_ref=json.dumps({"document_id": legacy["id"]}),
            )
        )
        session.commit()
    assert client.post(base + "/basic-review").status_code == 201
    detail = client.get(base).json()
    assert detail["unconfirmed_source_facts"] == 1
    assert next(f for f in detail["facts"] if f["key"] == "行程时长")["value"] == "十天"
    assert (
        next(i for i in detail["issues"] if i["rule_key"] == "basic:duration")["status"]
        == "open"
    )
    version = detail["application"]["input_version"]
    assert (
        client.post(
            base + f"/documents/{legacy['id']}/metadata",
            json={
                "category": "行程资料",
                "subject": "本人",
                "expected_input_version": version,
            },
        ).status_code
        == 200
    )
    detail = client.get(base).json()
    assert detail["unconfirmed_source_facts"] == 0
    assert (
        next(i for i in detail["issues"] if i["rule_key"] == "basic:duration")["status"]
        == "resolved"
    )
