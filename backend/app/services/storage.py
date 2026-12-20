"""Receipt storage behind a small interface so the provider can be swapped.

* `MemoryStorage` is used in development and tests.
* `CloudinaryStorage` stores files as *authenticated* assets (never public) and hands out
  short-lived signed download links.
"""

import io
import time
import uuid
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

from app.core.config import get_settings


@dataclass
class StoredFile:
    key: str
    resource_type: str
    file_format: str
    size: int


class StorageBackend(Protocol):
    def upload(self, data: bytes, folder: str, file_format: str) -> StoredFile: ...

    def delete(self, key: str, resource_type: str) -> None: ...

    def download_url(
        self, key: str, resource_type: str, file_format: str, expires_seconds: int = 300
    ) -> str: ...

    def read(self, key: str, resource_type: str, file_format: str) -> bytes: ...

    def ping(self) -> None: ...


class MemoryStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def ping(self) -> None:
        """Always reachable."""

    def upload(self, data: bytes, folder: str, file_format: str) -> StoredFile:
        key = f"{folder}/{uuid.uuid4().hex}"
        self.files[key] = data
        resource = "raw" if file_format == "pdf" else "image"
        return StoredFile(key, resource, file_format, len(data))

    def delete(self, key: str, resource_type: str) -> None:
        self.files.pop(key, None)

    def read(self, key: str, resource_type: str, file_format: str) -> bytes:
        return self.files[key]

    def download_url(
        self, key: str, resource_type: str, file_format: str, expires_seconds: int = 300
    ) -> str:
        return f"memory://{key}.{file_format}"


class CloudinaryStorage:
    def __init__(self, cloudinary_url: str) -> None:
        import cloudinary

        parsed = urlparse(cloudinary_url)
        cloudinary.config(
            cloud_name=parsed.hostname,
            api_key=parsed.username,
            api_secret=parsed.password,
            secure=True,
        )

    def ping(self) -> None:
        import cloudinary.api

        cloudinary.api.ping()

    def upload(self, data: bytes, folder: str, file_format: str) -> StoredFile:
        import cloudinary.uploader

        result = cloudinary.uploader.upload(
            io.BytesIO(data),
            resource_type="auto",
            type="authenticated",
            folder=folder,
            unique_filename=True,
            overwrite=False,
        )
        return StoredFile(
            key=result["public_id"],
            resource_type=result.get("resource_type", "image"),
            file_format=result.get("format", file_format),
            size=result.get("bytes", len(data)),
        )

    def delete(self, key: str, resource_type: str) -> None:
        import cloudinary.uploader

        cloudinary.uploader.destroy(
            key, resource_type=resource_type, type="authenticated", invalidate=True
        )

    def download_url(
        self, key: str, resource_type: str, file_format: str, expires_seconds: int = 300
    ) -> str:
        import cloudinary.utils

        return cloudinary.utils.private_download_url(
            key,
            file_format,
            resource_type=resource_type,
            type="authenticated",
            expires_at=int(time.time()) + expires_seconds,
        )

    def read(self, key: str, resource_type: str, file_format: str) -> bytes:
        import httpx

        response = httpx.get(self.download_url(key, resource_type, file_format), timeout=30)
        response.raise_for_status()
        return response.content


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is None:
        settings = get_settings()
        if settings.storage_backend == "cloudinary":
            _storage = CloudinaryStorage(settings.cloudinary_url)
        else:
            _storage = MemoryStorage()
    return _storage


def set_storage(storage: StorageBackend | None) -> None:
    """Override the backend (tests)."""
    global _storage
    _storage = storage
