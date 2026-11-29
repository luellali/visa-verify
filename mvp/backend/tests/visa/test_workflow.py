"""Workflow API isolation and persistence tests; does not require PostgreSQL."""

import io
import json
import uuid
import wave
import zipfile

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_current_user, get_db
from app.api.routes import visa as visa_routes
from app.api.routes.visa import router
from app.models import User


def test_chat_requires_consent_and_returns_one_reply_per_message(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="owner@example.com", hashed_password="hash")
    with Session(engine, expire_on_commit=False) as session:
        session.add(owner)
        session.commit()
    current = [owner]
    app = FastAPI()
    app.include_router(router)

    def sessions():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = sessions
    app.dependency_overrides[get_current_user] = lambda: current[0]
    calls = []
    monkeypatch.setattr(visa_routes.settings, "DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(
        visa_routes,
        "deepseek_client",
        lambda: httpx.Client(
            base_url="https://example.test",
            transport=httpx.MockTransport(
                lambda request: (
                    calls.append(request)
                    or httpx.Response(
                        200,
                        json={"choices": [{"message": {"content": "计划停留多久？"}}]},
                    )
                )
            ),
        ),
    )
    client = TestClient(app, headers={"Authorization": "Bearer test"})
    app_id = client.post("/visa/applications", json={}).json()["id"]
    base = f"/visa/applications/{app_id}"
    message = client.post(
        base + "/messages", json={"content": "我计划去英国旅游"}
    ).json()
    url = base + "/chat-replies"
    assert (
        client.post(
            url,
            json={
                "message_id": message["id"],
                "consent_to_send_messages_to_deepseek": False,
            },
        ).status_code
        == 422
    )
    assert not calls
    payload = {
        "message_id": message["id"],
        "consent_to_send_messages_to_deepseek": True,
    }
    current[0] = User(
        id=uuid.uuid4(), email="other@example.com", hashed_password="hash"
    )
    assert client.post(url, json=payload).status_code == 404
    assert not calls
    current[0] = owner
    result = client.post(url, json=payload)
    assert result.status_code == 200
    assert result.json()["role"] == "assistant"
    assert result.json()["content"] == "计划停留多久？"
    assert client.post(url, json=payload).json()["id"] == result.json()["id"]
    assert len(calls) == 1
    assert len(client.get(base).json()["messages"]) == 2


def test_issue_document_link_requires_same_owner_and_stays_unverified(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("VISA_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(visa_routes.settings, "STORAGE_PROVIDER", "local")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    current = [User(id=uuid.uuid4(), email="one@example.com", hashed_password="hash")]
    app = FastAPI()
    app.include_router(router)

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    app.dependency_overrides[get_current_user] = lambda: current[0]
    client = TestClient(app)
    client.headers["Authorization"] = "Bearer test-token"
    app_id = client.post("/visa/applications", json={}).json()["id"]
    base = f"/visa/applications/{app_id}"
    issue = client.post(
        base + "/issues", json={"category": "evidence", "title": "补充材料"}
    ).json()
    doc = client.post(
        base + "/documents",
        files={"file": ("test.pdf", b"%PDF-1.4\nsynthetic", "application/pdf")},
    ).json()
    url = base + f"/issues/{issue['id']}/documents"
    payload = {"document_id": doc["id"]}
    assert client.post(url, json=payload).status_code == 201
    assert client.post(url, json=payload).status_code == 201
    detail = client.get(base).json()
    assert len(detail["issue_documents"]) == 1
    assert detail["issues"][0]["status"] == "submitted"
    assert detail["issue_events"][-1]["action"] == "document_submitted"
    other_app = client.post("/visa/applications", json={}).json()["id"]
    assert (
        client.post(
            f"/visa/applications/{other_app}/issues/{issue['id']}/documents",
            json=payload,
        ).status_code
        == 404
    )
    current[0] = User(id=uuid.uuid4(), email="two@example.com", hashed_password="hash")
    assert client.post(url, json=payload).status_code == 404


def test_confirm_reply_is_explicit_scoped_and_rechecks():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="owner@example.com", hashed_password="hash")
    other = User(id=uuid.uuid4(), email="other@example.com", hashed_password="hash")
    current = [owner]
    app = FastAPI()
    app.include_router(router)

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    app.dependency_overrides[get_current_user] = lambda: current[0]
    client = TestClient(app)
    client.headers["Authorization"] = "Bearer test-token"
    app_id = client.post("/visa/applications", json={}).json()["id"]
    base = f"/visa/applications/{app_id}"
    client.post(base + "/basic-review")
    issue = next(
        i for i in client.get(base).json()["issues"] if i["rule_key"] == "basic:purpose"
    )
    url = base + f"/issues/{issue['id']}"
    first = client.post(url + "/clarifications", json={"content": "旅游"}).json()
    latest = client.post(url + "/clarifications", json={"content": "探亲"}).json()
    assert not client.get(base).json()["facts"]
    assert (
        client.post(
            url + "/confirm-clarification", json={"clarification_id": first["id"]}
        ).status_code
        == 409
    )
    current[0] = other
    assert (
        client.post(
            url + "/confirm-clarification", json={"clarification_id": latest["id"]}
        ).status_code
        == 404
    )
    current[0] = owner
    result = client.post(
        url + "/confirm-clarification", json={"clarification_id": latest["id"]}
    )
    assert result.status_code == 201
    assert result.json()["value"] == "探亲"
    assert result.json()["source_ref"] == latest["id"]
    updated = client.get(base).json()
    assert (
        next(i for i in updated["issues"] if i["id"] == issue["id"])["status"]
        == "resolved"
    )
    assert (
        client.post(
            url + "/confirm-clarification", json={"clarification_id": latest["id"]}
        ).status_code
        == 409
    )


def test_owner_isolation_and_clarification_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setenv("VISA_STORAGE_DIR", str(tmp_path))
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="owner@example.com", hashed_password="hash")
    other = User(id=uuid.uuid4(), email="other@example.com", hashed_password="hash")
    current = [owner]
    app = FastAPI()
    app.include_router(router)

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    app.dependency_overrides[get_current_user] = lambda: current[0]
    client = TestClient(app)
    client.headers["Authorization"] = "Bearer test-token"
    created = client.post("/visa/applications", json={"destination": "GB"})
    assert created.status_code == 201
    app_id = created.json()["id"]
    message_response = client.post(
        f"/visa/applications/{app_id}/messages", json={"content": "旅游十天"}
    )
    assert message_response.status_code == 201
    monkeypatch.setattr(visa_routes.settings, "ASR_URL", "http://127.0.0.1:5002")
    monkeypatch.setattr(visa_routes.settings, "ASR_API_KEY", "local-test-key")
    original_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        visa_routes.httpx,
        "AsyncClient",
        lambda **kwargs: original_async_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json={"text": "测试语音"})
            ),
            **kwargs,
        ),
    )
    audio_buffer = io.BytesIO()
    with wave.open(audio_buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 160)
    transcription = client.post(
        f"/visa/applications/{app_id}/transcriptions",
        files={"audio": ("recording.wav", audio_buffer.getvalue(), "audio/wav")},
    )
    assert transcription.status_code == 200
    assert transcription.json()["text"] == "测试语音"
    assert len(client.get(f"/visa/applications/{app_id}").json()["messages"]) == 1
    assert (
        client.post(
            f"/visa/applications/{app_id}/transcriptions",
            files={"audio": ("bad.wav", b"invalid", "audio/wav")},
        ).status_code
        == 415
    )
    suggestion = {
        "key": "停留时间",
        "value": "十天",
        "quote": "十天",
        "source_message_id": message_response.json()["id"],
    }
    bad = client.post(
        f"/visa/applications/{app_id}/facts/from-suggestion",
        json={**suggestion, "quote": "三十天"},
    )
    assert bad.status_code == 400
    confirmed = client.post(
        f"/visa/applications/{app_id}/facts/from-suggestion", json=suggestion
    )
    assert confirmed.status_code == 201
    assert confirmed.json()["key"] == "行程时长"
    assert confirmed.json()["source_ref"] == message_response.json()["id"]
    first = client.post(
        f"/visa/applications/{app_id}/facts", json={"key": "purpose", "value": "旅游"}
    ).json()
    revised = client.post(
        f"/visa/applications/{app_id}/facts",
        json={"key": "purpose", "value": "探亲", "supersedes_id": first["id"]},
    )
    assert revised.status_code == 201
    issue = client.post(
        f"/visa/applications/{app_id}/issues",
        json={"category": "explanation", "title": "资金来源"},
    ).json()
    reply = client.post(
        f"/visa/applications/{app_id}/issues/{issue['id']}/clarifications",
        json={"content": "存款"},
    )
    assert reply.status_code == 201
    assert (
        client.post(
            f"/visa/applications/{app_id}/issues/{issue['id']}/action",
            json={"action": "defer"},
        ).json()["status"]
        == "deferred"
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/issues/{issue['id']}/action",
            json={"action": "resume"},
        ).json()["status"]
        == "open"
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/issues/{issue['id']}/clarifications",
            json={"content": "补充说明"},
        ).status_code
        == 201
    )
    detail = client.get(f"/visa/applications/{app_id}").json()
    assert (
        next(item for item in detail["issues"] if item["id"] == issue["id"])["status"]
        == "submitted"
    )
    assert len(detail["facts"]) == 3
    assert detail["metrics"]["simulation"] is None
    document = client.post(
        f"/visa/applications/{app_id}/documents",
        files={"file": ("passport.pdf", b"%PDF-1.4\nexample", "application/pdf")},
    )
    assert document.status_code == 201
    assert "storage_key" not in document.json()
    doc_id = document.json()["id"]

    def docling_response(request):
        if request.url.path == "/v1/convert/file/async":
            return httpx.Response(200, json={"task_id": "test-task-1"})
        if request.url.path == "/v1/status/poll/test-task-1":
            return httpx.Response(200, json={"task_status": "success"})
        if request.url.path == "/v1/result/test-task-1":
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "document": {
                        "json_content": {
                            "pages": {"1": {"size": {"width": 100, "height": 100}}},
                            "texts": [
                                {
                                    "text": "模拟原文",
                                    "self_ref": "#/texts/0",
                                    "prov": [
                                        {
                                            "page_no": 1,
                                            "bbox": {
                                                "l": 10,
                                                "t": 10,
                                                "r": 40,
                                                "b": 20,
                                                "coord_origin": "TOPLEFT",
                                            },
                                        }
                                    ],
                                }
                            ],
                        }
                    },
                },
            )
        return httpx.Response(404)

    monkeypatch.setattr(
        visa_routes,
        "docling_client",
        lambda: httpx.Client(
            base_url="http://localhost:5001",
            transport=httpx.MockTransport(docling_response),
        ),
    )
    job = client.post(f"/visa/applications/{app_id}/documents/{doc_id}/parse")
    assert job.status_code == 202
    job_id = job.json()["id"]
    parsed = client.get(
        f"/visa/applications/{app_id}/documents/{doc_id}/parse/{job_id}"
    )
    assert parsed.status_code == 200
    assert parsed.json()["status"] == "complete"
    assert parsed.json()["result"]["json_content"]["texts"][0]["text"] == "模拟原文"
    evidence = client.get(f"/visa/applications/{app_id}/documents/{doc_id}/evidence")
    assert evidence.status_code == 200
    assert evidence.json()["items"][0]["page"] == 1
    assert evidence.json()["items"][0]["rect"]["x"] == 0.1
    current[0] = other
    assert (
        client.get(
            f"/visa/applications/{app_id}/documents/{doc_id}/evidence"
        ).status_code
        == 404
    )
    current[0] = owner
    metadata_url = f"/visa/applications/{app_id}/documents/{doc_id}/metadata"
    version = client.get(f"/visa/applications/{app_id}").json()["application"][
        "input_version"
    ]
    assert (
        client.post(
            metadata_url,
            json={
                "category": "护照",
                "subject": "本人",
                "expected_input_version": version - 1,
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/documents/{doc_id}/suggestions",
            json={"consent_to_send_document_text_to_deepseek": True},
        ).status_code
        == 409
    )
    assert (
        client.post(
            metadata_url,
            json={
                "category": "护照",
                "subject": "本人",
                "expected_input_version": version,
            },
        ).status_code
        == 200
    )
    with monkeypatch.context() as model_mock:
        model_mock.setattr(visa_routes.settings, "DEEPSEEK_API_KEY", "test-key")
        result_body = {
            "facts": [
                {
                    "key": "访问目的",
                    "value": "旅游",
                    "block_id": "#/texts/0:0",
                    "quote": "模拟原文",
                },
                {
                    "key": "职业",
                    "value": "虚构",
                    "block_id": "#/texts/0:0",
                    "quote": "不存在的原文",
                },
            ]
        }
        model_mock.setattr(
            visa_routes,
            "deepseek_client",
            lambda: httpx.Client(
                base_url="https://api.deepseek.com",
                transport=httpx.MockTransport(
                    lambda request: httpx.Response(
                        200,
                        json={
                            "choices": [
                                {
                                    "message": {
                                        "content": json.dumps(
                                            result_body, ensure_ascii=False
                                        )
                                    }
                                }
                            ]
                        },
                    )
                ),
            ),
        )
        endpoint = f"/visa/applications/{app_id}/documents/{doc_id}/suggestions"
        assert (
            client.post(
                endpoint, json={"consent_to_send_document_text_to_deepseek": False}
            ).status_code
            == 422
        )
        extracted = client.post(
            endpoint, json={"consent_to_send_document_text_to_deepseek": True}
        )
        assert extracted.status_code == 200
        assert len(extracted.json()["suggestions"]) == 1
        candidate = {
            **extracted.json()["suggestions"][0],
            "parse_job_id": extracted.json()["parse_job_id"],
        }
        target = f"/visa/applications/{app_id}/documents/{doc_id}/facts"
        assert (
            client.post(target, json={**candidate, "quote": "篡改"}).status_code == 400
        )
        saved = client.post(target, json=candidate)
        assert saved.status_code == 201
        assert saved.json()["source_type"] == "confirmed_document_suggestion"
    assert (
        client.get(f"/visa/applications/{app_id}/documents/{doc_id}").content
        == b"%PDF-1.4\nexample"
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/documents",
            files={"file": ("duplicate.pdf", b"%PDF-1.4\nexample", "application/pdf")},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/documents",
            files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
        ).status_code
        == 415
    )
    assert len(list(tmp_path.iterdir())) == 1
    exported = client.post(
        f"/visa/applications/{app_id}/exports", json={"document_ids": [doc_id]}
    )
    assert exported.status_code == 201
    snapshot_id = exported.json()["id"]
    assert any(
        item["title"] == "资金来源"
        for item in exported.json()["manifest"]["unresolved_issues"]
    )
    archive = client.get(f"/visa/applications/{app_id}/exports/{snapshot_id}")
    with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
        assert z.namelist() == ["01-passport.pdf"]
        assert z.read(z.namelist()[0]) == b"%PDF-1.4\nexample"
    second = client.post(
        f"/visa/applications/{app_id}/documents",
        files={"file": ("itinerary.pdf", b"%PDF-1.4\nother", "application/pdf")},
    ).json()
    reordered = client.post(
        f"/visa/applications/{app_id}/exports",
        json={"document_ids": [second["id"], doc_id]},
    )
    assert reordered.status_code == 201
    ordered_zip = client.get(
        f"/visa/applications/{app_id}/exports/{reordered.json()['id']}"
    )
    with zipfile.ZipFile(io.BytesIO(ordered_zip.content)) as z:
        assert z.namelist() == ["01-itinerary.pdf", "02-passport.pdf"]
    assert (
        client.post(
            f"/visa/applications/{app_id}/exports",
            json={"document_ids": [doc_id, doc_id]},
        ).status_code
        == 400
    )
    message_id = detail["messages"][0]["id"]
    model_calls = []

    def model_response(request):
        model_calls.append(request)
        payload = {
            "facts": [
                {
                    "key": "访问目的",
                    "value": "旅游",
                    "source_message_id": message_id,
                    "quote": "旅游",
                },
                {
                    "key": "收入",
                    "value": "一百万",
                    "source_message_id": message_id,
                    "quote": "不存在的原文",
                },
            ]
        }
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": __import__("json").dumps(payload)}}]
            },
        )

    monkeypatch.setattr(visa_routes.settings, "DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(
        visa_routes,
        "deepseek_client",
        lambda: httpx.Client(
            base_url="https://api.deepseek.com",
            transport=httpx.MockTransport(model_response),
        ),
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/profile-suggestions",
            json={"consent_to_send_messages_to_deepseek": False},
        ).status_code
        == 422
    )
    assert not model_calls
    suggestions = client.post(
        f"/visa/applications/{app_id}/profile-suggestions",
        json={"consent_to_send_messages_to_deepseek": True},
    )
    assert suggestions.status_code == 200
    assert len(suggestions.json()["suggestions"]) == 1
    assert len(client.get(f"/visa/applications/{app_id}").json()["facts"]) == 4
    current[0] = other
    assert (
        client.get(
            f"/visa/applications/{app_id}/documents/{doc_id}/parse/{job_id}"
        ).status_code
        == 404
    )
    assert (
        client.get(f"/visa/applications/{app_id}/exports/{snapshot_id}").status_code
        == 404
    )
    assert (
        client.get(f"/visa/applications/{app_id}/documents/{doc_id}").status_code == 404
    )
    assert client.get(f"/visa/applications/{app_id}").status_code == 404
    assert (
        client.post(
            f"/visa/applications/{app_id}/messages", json={"content": "不应写入"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/visa/applications/{app_id}/issues/{issue['id']}/clarifications",
            json={"content": "不应写入"},
        ).status_code
        == 404
    )
    assert client.get("/visa/applications").json() == []


def test_supabase_identity_fails_closed(monkeypatch):
    import pytest
    from fastapi import HTTPException

    from app.api import deps

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    subject = uuid.uuid4()
    monkeypatch.setattr(deps.settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(deps.settings, "SUPABASE_PUBLISHABLE_KEY", "public-test-key")
    monkeypatch.setattr(
        deps.httpx,
        "get",
        lambda *a, **kw: httpx.Response(
            200,
            json={"id": str(subject), "email": "supabase@example.com"},
            request=httpx.Request("GET", "https://example.supabase.co/auth/v1/user"),
        ),
    )
    with Session(engine) as session:
        user = deps.get_supabase_user(session, "fake-token")
        assert user.id == subject and user.auth_provider == "supabase"
        assert deps.get_supabase_user(session, "fake-token").id == subject
    monkeypatch.setattr(deps.settings, "SUPABASE_URL", "https://attacker.invalid")
    with Session(engine) as session, pytest.raises(HTTPException) as error:
        deps.get_supabase_user(session, "fake-token")
    assert error.value.status_code == 503


def test_cloud_upload_requires_consent_and_keeps_owner_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("VISA_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(visa_routes.settings, "STORAGE_PROVIDER", "supabase")
    monkeypatch.setattr(visa_routes.settings, "AUTH_PROVIDER", "supabase")
    objects = {}

    class FakeStore:
        def upload(self, owner, obj, data, media_type):
            objects[(owner, obj)] = data

        def download(self, owner, obj):
            return objects[(owner, obj)]

        def delete(self, owner, obj):
            objects.pop((owner, obj), None)

        def close(self):
            pass

    monkeypatch.setattr(visa_routes, "cloud_storage", lambda token: FakeStore())
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="cloud@example.com", hashed_password="hash")
    other = User(id=uuid.uuid4(), email="else@example.com", hashed_password="hash")
    current = [owner]
    app = FastAPI()
    app.include_router(router)

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    app.dependency_overrides[get_current_user] = lambda: current[0]
    client = TestClient(app, headers={"Authorization": "Bearer fake-user-token"})
    app_id = client.post("/visa/applications", json={"destination": "GB"}).json()["id"]
    base = f"/visa/applications/{app_id}/documents"
    assert (
        client.post(
            base, files={"file": ("test.pdf", b"%PDF-test", "application/pdf")}
        ).status_code
        == 400
    )
    assert not objects
    result = client.post(
        base,
        data={"cloud_consent": "true"},
        files={"file": ("test.pdf", b"%PDF-test", "application/pdf")},
    )
    assert result.status_code == 201
    assert result.json()["storage_backend"] == "supabase"
    doc_id = result.json()["id"]
    assert not list(tmp_path.iterdir())
    assert client.get(f"{base}/{doc_id}").content == b"%PDF-test"
    assert (
        client.post(
            f"/visa/applications/{app_id}/exports", json={"document_ids": [doc_id]}
        ).status_code
        == 201
    )
    current[0] = other
    assert client.get(f"{base}/{doc_id}").status_code == 404


def test_basic_review_is_repeatable_and_only_resolves_filled_checkpoints():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    owner = User(id=uuid.uuid4(), email="review@example.com", hashed_password="hash")
    app = FastAPI()
    app.include_router(router)

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    app.dependency_overrides[get_current_user] = lambda: owner
    client = TestClient(app, headers={"Authorization": "Bearer test-token"})
    app_id = client.post("/visa/applications", json={"destination": "GB"}).json()["id"]
    base = f"/visa/applications/{app_id}"
    assert client.post(base + "/basic-review").status_code == 201
    assert client.post(base + "/basic-review").status_code == 201
    first = client.get(base).json()
    assert len(first["issues"]) == 3
    assert len(first["issue_events"]) == 3
    assert len(first["reviews"]) == 2
    assert first["metrics"]["simulation"] is None
    assert first["metrics"]["knowledge"] is None
    assert first["metrics"]["stale"] is False
    assert all(
        item["status"] == "待确认"
        for item in first["metrics"]["knowledge_detail"]["checkpoints"]
    )
    assert (
        client.post(
            base + "/facts", json={"key": "访问目的", "value": "旅游"}
        ).status_code
        == 201
    )
    assert client.get(base).json()["metrics"]["stale"] is False
    assert (
        client.post(base + "/messages", json={"content": "补充的虚构说明"}).status_code
        == 201
    )
    assert client.get(base).json()["metrics"]["stale"] is True
    assert client.post(base + "/basic-review").status_code == 201
    after = client.get(base).json()
    assert after["metrics"]["stale"] is False
    assert (
        next(
            item
            for item in after["metrics"]["knowledge_detail"]["checkpoints"]
            if item["name"] == "访问目的"
        )["status"]
        == "已自述"
    )
    by_rule = {item["rule_key"]: item["status"] for item in after["issues"]}
    assert len(after["issue_events"]) == 4
    assert any(
        event["action"] == "resolved"
        and event["reason"] == "用户已填写该项；未核验真实性"
        for event in after["issue_events"]
    )
    assert by_rule == {
        "basic:purpose": "resolved",
        "basic:duration": "open",
        "basic:payer": "open",
    }
    for key, value in [
        ("入境日期", "2027-05-12"),
        ("离境日期", "2027-05-10"),
        ("护照有效期至", "2027-05-01"),
    ]:
        assert (
            client.post(base + "/facts", json={"key": key, "value": value}).status_code
            == 201
        )
    auto_state = client.get(base).json()
    assert {
        i["rule_key"]
        for i in auto_state["issues"]
        if (i["rule_key"] or "").startswith("timeline:")
    } == {"timeline:date-order-v1", "timeline:passport-validity-v1"}
    assert client.post(base + "/timeline-review").status_code == 201
    assert client.post(base + "/timeline-review").status_code == 201
    state = client.get(base).json()
    timeline = {
        item["rule_key"]: item["status"]
        for item in state["issues"]
        if (item["rule_key"] or "").startswith("timeline:")
    }
    assert timeline == {
        "timeline:date-order-v1": "open",
        "timeline:passport-validity-v1": "open",
    }
    assert (
        client.post(
            base + "/facts", json={"key": "护照有效期至", "value": "待确认"}
        ).status_code
        == 201
    )
    assert client.post(base + "/timeline-review").status_code == 201
    assert (
        next(
            i
            for i in client.get(base).json()["issues"]
            if i["rule_key"] == "timeline:passport-validity-v1"
        )["status"]
        == "open"
    )
    assert (
        client.post(
            base + "/facts", json={"key": "护照有效期至", "value": "2028-01-01"}
        ).status_code
        == 201
    )
    assert (
        next(
            i
            for i in client.get(base).json()["issues"]
            if i["rule_key"] == "timeline:passport-validity-v1"
        )["status"]
        == "resolved"
    )
    assert client.post(base + "/timeline-review").status_code == 201
    assert (
        next(
            i
            for i in client.get(base).json()["issues"]
            if i["rule_key"] == "timeline:passport-validity-v1"
        )["status"]
        == "resolved"
    )
    assert (
        client.post(
            base + "/facts", json={"key": "护照有效期至", "value": "待确认"}
        ).status_code
        == 201
    )
    assert (
        next(
            i
            for i in client.get(base).json()["issues"]
            if i["rule_key"] == "timeline:passport-validity-v1"
        )["status"]
        == "open"
    )
    assert (
        client.post(
            base + "/facts", json={"key": "护照有效期至", "value": "2027-01-01"}
        ).status_code
        == 201
    )
    assert client.post(base + "/timeline-review").status_code == 201
    assert (
        next(
            i
            for i in client.get(base).json()["issues"]
            if i["rule_key"] == "timeline:passport-validity-v1"
        )["status"]
        == "open"
    )
