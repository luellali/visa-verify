import json
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_current_user, get_db
from app.api.routes import visa
from app.models import User, VisaFact


def test_adopting_document_version_preserves_old_file_and_invalidates_its_facts(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("VISA_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(visa.settings, "STORAGE_PROVIDER", "local")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="owner@example.com", hashed_password="test")
    with Session(engine, expire_on_commit=False) as session:
        session.add(owner)
        session.commit()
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
    old = client.post(
        base + "/documents", files={"file": ("old.pdf", b"%PDF-old", "application/pdf")}
    ).json()
    new = client.post(
        base + "/documents", files={"file": ("new.pdf", b"%PDF-new", "application/pdf")}
    ).json()

    def version():
        return client.get(base).json()["application"]["input_version"]

    def metadata(doc, category, subject):
        return client.post(
            base + f"/documents/{doc['id']}/metadata",
            json={
                "category": category,
                "subject": subject,
                "expected_input_version": version(),
            },
        )

    url = base + f"/documents/{new['id']}/adopt-version"
    assert (
        client.post(
            url,
            json={
                "previous_document_id": old["id"],
                "expected_input_version": version(),
            },
        ).status_code
        == 409
    )
    assert metadata(old, "护照", "其他人").status_code == 200
    assert metadata(new, "护照", "其他人").status_code == 200
    assert (
        client.post(
            url,
            json={
                "previous_document_id": old["id"],
                "expected_input_version": version(),
            },
        ).status_code
        == 409
    )
    assert metadata(old, "护照", "本人").status_code == 200
    assert metadata(new, "护照", "本人").status_code == 200
    client.post(base + "/basic-review")
    with Session(engine) as session:
        session.add(
            VisaFact(
                application_id=uuid.UUID(app_id),
                key="访问目的",
                value="旅游",
                source_type="confirmed_document_suggestion",
                source_ref=json.dumps({"document_id": old["id"]}),
            )
        )
        session.add(
            VisaFact(
                application_id=uuid.UUID(app_id),
                key="职业",
                value="设计师",
                source_type="user_statement",
            )
        )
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
    stale = version() - 1
    assert (
        client.post(
            url,
            json={"previous_document_id": old["id"], "expected_input_version": stale},
        ).status_code
        == 409
    )
    current[0] = User(
        id=uuid.uuid4(), email="other@example.com", hashed_password="test"
    )
    assert (
        client.post(
            url, json={"previous_document_id": old["id"], "expected_input_version": 1}
        ).status_code
        == 404
    )
    current[0] = owner
    assert (
        client.post(
            url,
            json={
                "previous_document_id": old["id"],
                "expected_input_version": version(),
            },
        ).status_code
        == 200
    )
    detail = client.get(base).json()
    docs = {d["id"]: d for d in detail["documents"]}
    assert not docs[old["id"]]["is_current"]
    assert docs[new["id"]]["is_current"]
    assert docs[new["id"]]["supersedes_document_id"] == old["id"]
    assert [f["value"] for f in detail["facts"] if f["key"] == "访问目的"] == [
        "旅游",
        "待确认",
    ]
    assert [f["value"] for f in detail["facts"] if f["key"] == "职业"] == ["设计师"]
    assert (
        next(i for i in detail["issues"] if i["rule_key"] == "basic:purpose")["status"]
        == "open"
    )
    assert client.get(base + f"/documents/{old['id']}").content == b"%PDF-old"
    assert (
        client.post(base + "/exports", json={"document_ids": [old["id"]]}).status_code
        == 409
    )
    assert (
        client.post(base + "/exports", json={"document_ids": [new["id"]]}).status_code
        == 201
    )
    assert (
        client.post(
            url,
            json={
                "previous_document_id": old["id"],
                "expected_input_version": version(),
            },
        ).status_code
        == 409
    )
