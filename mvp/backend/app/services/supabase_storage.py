"""Private Supabase Storage adapter using a user JWT, never a service-role key.

The bucket must be private and its RLS policies must restrict each object to
its user's UUID prefix. This adapter is not enabled by the local application
until project configuration and integration are validated.
"""

from urllib.parse import urlparse
from uuid import UUID

import httpx


class SupabasePrivateStorage:
    bucket = "visa-documents"

    def __init__(self, url: str, publishable_key: str, token: str, *, transport=None):
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or not parsed.hostname.endswith(".supabase.co")
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("A Supabase project HTTPS URL is required")
        if not publishable_key or not token:
            raise ValueError("A publishable key and user session are required")
        self.client = httpx.Client(
            base_url=url.rstrip("/"),
            headers={"apikey": publishable_key, "Authorization": f"Bearer {token}"},
            timeout=60,
            transport=transport,
        )

    def close(self):
        self.client.close()

    @staticmethod
    def object_path(user_id: UUID, object_id: UUID) -> str:
        return f"{user_id}/{object_id.hex}"

    def upload(
        self, user_id: UUID, object_id: UUID, data: bytes, media_type: str
    ) -> str:
        if not data or len(data) > 10 * 1024 * 1024:
            raise ValueError("File must be between 1 byte and 10 MB")
        if media_type not in {"application/pdf", "image/png", "image/jpeg"}:
            raise ValueError("Unsupported media type")
        path = self.object_path(user_id, object_id)
        response = self.client.post(
            f"/storage/v1/object/{self.bucket}/{path}",
            content=data,
            headers={"Content-Type": media_type, "x-upsert": "false"},
        )
        response.raise_for_status()
        return path

    def download(self, user_id: UUID, object_id: UUID) -> bytes:
        path = self.object_path(user_id, object_id)
        response = self.client.get(
            f"/storage/v1/object/authenticated/{self.bucket}/{path}"
        )
        response.raise_for_status()
        return response.content

    def delete(self, user_id: UUID, object_id: UUID) -> None:
        path = self.object_path(user_id, object_id)
        response = self.client.request(
            "DELETE", f"/storage/v1/object/{self.bucket}", json={"prefixes": [path]}
        )
        response.raise_for_status()
