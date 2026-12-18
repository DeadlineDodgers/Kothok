"""File storage interface and S3 adapter (ADR-0017, NFR-PO-03).

The interface keeps the rest of the code independent of the storage provider:
tests use `FakeStorage`, the app uses `S3Storage` (SeaweedFS through the S3 API).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, Protocol, runtime_checkable

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

_logger = get_logger(__name__)

CHUNK_SIZE = 1024 * 1024
"""Read size for uploads and downloads (1 MB)."""


class StorageError(Exception):
    """Raised when a storage operation fails."""


@runtime_checkable
class FileStorage(Protocol):
    """Minimal file storage operations the application needs."""

    async def put(self, key: str, data: bytes) -> None:
        """Store `data` under `key`, replacing any existing object."""
        ...

    async def delete(self, key: str) -> None:
        """Remove the object at `key`; missing objects are not an error."""
        ...

    async def get(self, key: str) -> bytes:
        """Return the full contents of the object at `key`."""
        ...

    def stream(self, key: str) -> AsyncIterator[bytes]:
        """Yield the object at `key` in chunks."""
        ...

    async def signed_url(self, key: str, *, expires_in: int = 300) -> str:
        """Return a short-lived download URL for `key`."""
        ...


class S3Storage:
    """File storage backed by any S3-compatible server (SeaweedFS, ADR-0017)."""

    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or get_settings()
        self._endpoint_url = cfg.s3_endpoint
        self._public_endpoint_url = cfg.s3_public_endpoint
        self._bucket = cfg.s3_bucket
        self._access_key = cfg.s3_access_key
        self._secret_key = cfg.s3_secret_key

    def _session(self) -> Any:
        import aioboto3

        return aioboto3.Session(
            aws_access_key_id=self._access_key,
            aws_secret_access_key=self._secret_key,
            region_name="us-east-1",
        )

    async def put(self, key: str, data: bytes) -> None:
        """Store `data` under `key` in the bucket."""
        session = self._session()
        async with session.client("s3", endpoint_url=self._endpoint_url) as client:
            try:
                await client.put_object(Bucket=self._bucket, Key=key, Body=data)
            except Exception as exc:  # noqa: BLE001 - re-raised as a domain error
                raise StorageError(f"Could not store object {key}: {exc}") from exc

    async def delete(self, key: str) -> None:
        """Remove the object at `key`; a missing object is not an error."""
        session = self._session()
        async with session.client("s3", endpoint_url=self._endpoint_url) as client:
            try:
                await client.delete_object(Bucket=self._bucket, Key=key)
            except Exception as exc:  # noqa: BLE001 - re-raised as a domain error
                raise StorageError(f"Could not delete object {key}: {exc}") from exc

    async def get(self, key: str) -> bytes:
        """Return the full contents of the object at `key`."""
        chunks: list[bytes] = []
        async for chunk in self.stream(key):
            chunks.append(chunk)
        return b"".join(chunks)

    async def stream(self, key: str) -> AsyncIterator[bytes]:
        """Yield the object at `key` in chunks."""
        session = self._session()
        async with session.client("s3", endpoint_url=self._endpoint_url) as client:
            try:
                response = await client.get_object(Bucket=self._bucket, Key=key)
                body = response["Body"]
                while True:
                    chunk = await body.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    yield chunk
            except Exception as exc:  # noqa: BLE001 - re-raised as a domain error
                raise StorageError(f"Could not read object {key}: {exc}") from exc

    async def signed_url(self, key: str, *, expires_in: int = 300) -> str:
        """Return a short-lived download URL pointing at the public endpoint."""
        session = self._session()
        async with session.client("s3", endpoint_url=self._public_endpoint_url) as client:
            try:
                url: str = await client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self._bucket, "Key": key},
                    ExpiresIn=expires_in,
                )
                return url
            except Exception as exc:  # noqa: BLE001 - re-raised as a domain error
                raise StorageError(f"Could not sign object {key}: {exc}") from exc


class FakeStorage:
    """In-memory storage used by tests (CI has no SeaweedFS)."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail_on_put = False
        self.fail_on_delete = False

    async def put(self, key: str, data: bytes) -> None:
        """Store `data` under `key`."""
        if self.fail_on_put:
            raise StorageError("fake storage put failure")
        self.objects[key] = data

    async def delete(self, key: str) -> None:
        """Remove the object at `key`; a missing object is not an error."""
        if self.fail_on_delete:
            raise StorageError("fake storage delete failure")
        self.objects.pop(key, None)

    async def get(self, key: str) -> bytes:
        """Return the full contents of the object at `key`."""
        return self.objects[key]

    async def stream(self, key: str) -> AsyncIterator[bytes]:
        """Yield the object at `key` in chunks."""
        data = self.objects[key]
        for start in range(0, len(data), CHUNK_SIZE):
            yield data[start : start + CHUNK_SIZE]

    async def signed_url(self, key: str, *, expires_in: int = 300) -> str:
        """Return a fake signed URL for `key`."""
        return f"https://fake.invalid/{key}?expires={expires_in}"
