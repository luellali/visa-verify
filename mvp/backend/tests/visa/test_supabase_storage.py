import uuid

import httpx
import pytest

from app.services.supabase_storage import SupabasePrivateStorage


def test_private_storage_scopes_objects_to_user_and_authenticates():
    owner, obj = uuid.uuid4(), uuid.uuid4()
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, content=b"ok")

    store = SupabasePrivateStorage(
        "https://example.supabase.co",
        "public-key",
        "user-jwt",
        transport=httpx.MockTransport(handler),
    )
    expected = f"{owner}/{obj.hex}"
    assert store.upload(owner, obj, b"%PDF-example", "application/pdf") == expected
    assert store.download(owner, obj) == b"ok"
    store.delete(owner, obj)
    assert all(
        request.headers["authorization"] == "Bearer user-jwt" for request in seen
    )
    assert expected in str(seen[0].url) and expected in str(seen[1].url)
    store.close()
    with pytest.raises(ValueError):
        SupabasePrivateStorage("https://attacker.invalid", "public-key", "user-jwt")
