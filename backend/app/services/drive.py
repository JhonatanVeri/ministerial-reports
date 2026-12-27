"""Google Drive archive for old receipts.

The zone owns a Drive account; we authenticate with a long-lived OAuth *refresh token* of that
account and keep everything under one root folder, organised as ``<church>/<yyyy-mm>/<file>``.
Only the narrow ``drive.file`` scope is needed (files created by this app).
"""

import json
import time
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.crypto import decrypt
from app.models import Zone

TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - public endpoint, not a secret
API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER_MIME = "application/vnd.google-apps.folder"


@dataclass
class DriveFile:
    file_id: str
    web_link: str


class DriveArchive(Protocol):
    def upload(self, path: list[str], name: str, content_type: str, data: bytes) -> DriveFile: ...
    def read(self, file_id: str) -> bytes: ...
    def delete(self, file_id: str) -> None: ...


class GoogleDriveArchive:
    """One Drive account. The OAuth app (client id/secret) is shared; the refresh token and the
    root folder belong to the zone's account."""

    def __init__(
        self,
        client: httpx.Client | None = None,
        refresh_token: str | None = None,
        folder_id: str | None = None,
    ) -> None:
        self.settings = get_settings()
        self.refresh_token = refresh_token or self.settings.google_refresh_token
        self.folder_id = folder_id or self.settings.google_drive_folder_id
        self.http = client or httpx.Client(timeout=30)
        self._token: str | None = None
        self._expires = 0.0
        self._folders: dict[tuple[str, str], str] = {}

    def _headers(self) -> dict[str, str]:
        if self._token is None or time.monotonic() >= self._expires:
            response = self.http.post(
                TOKEN_URL,
                data={
                    "client_id": self.settings.google_client_id,
                    "client_secret": self.settings.google_client_secret,
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            response.raise_for_status()
            data = response.json()
            self._token = data["access_token"]
            # this object outlives the token on a warm instance
            self._expires = time.monotonic() + data.get("expires_in", 3600) - 60
        return {"Authorization": f"Bearer {self._token}"}

    def _folder(self, parent: str, name: str) -> str:
        cached = self._folders.get((parent, name))
        if cached:
            return cached
        safe = name.replace("\\", "\\\\").replace("'", "\\'")
        query = (
            f"name = '{safe}' and '{parent}' in parents "
            f"and mimeType = '{FOLDER_MIME}' and trashed = false"
        )
        found = self.http.get(
            f"{API}/files", params={"q": query, "fields": "files(id)"}, headers=self._headers()
        )
        found.raise_for_status()
        files = found.json().get("files", [])
        if files:
            folder_id = files[0]["id"]
        else:
            created = self.http.post(
                f"{API}/files",
                json={"name": name, "mimeType": FOLDER_MIME, "parents": [parent]},
                headers=self._headers(),
            )
            created.raise_for_status()
            folder_id = created.json()["id"]
        self._folders[(parent, name)] = folder_id
        return folder_id

    def upload(self, path: list[str], name: str, content_type: str, data: bytes) -> DriveFile:
        parent = self.folder_id
        for part in path:
            parent = self._folder(parent, part)
        boundary = "mr-boundary-7f3a"
        metadata = json.dumps({"name": name, "parents": [parent]})
        head = (
            f"--{boundary}\r\n"
            "Content-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{metadata}\r\n"
            f"--{boundary}\r\n"
            f"Content-Type: {content_type}\r\n\r\n"
        )
        body = head.encode() + data + f"\r\n--{boundary}--".encode()
        response = self.http.post(
            UPLOAD,
            params={"uploadType": "multipart", "fields": "id,webViewLink"},
            content=body,
            headers={
                **self._headers(),
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
        )
        response.raise_for_status()
        payload = response.json()
        return DriveFile(payload["id"], payload.get("webViewLink", ""))

    def read(self, file_id: str) -> bytes:
        response = self.http.get(
            f"{API}/files/{file_id}", params={"alt": "media"}, headers=self._headers()
        )
        response.raise_for_status()
        return response.content

    def delete(self, file_id: str) -> None:
        self.http.delete(f"{API}/files/{file_id}", headers=self._headers()).raise_for_status()

    def prune(self, path: list[str], keep: int) -> int:
        """Delete all but the newest ``keep`` files of a folder; returns how many were removed."""
        parent = self.folder_id
        for part in path:
            parent = self._folder(parent, part)
        found = self.http.get(
            f"{API}/files",
            params={
                "q": f"'{parent}' in parents and mimeType != '{FOLDER_MIME}' and trashed = false",
                "orderBy": "createdTime desc",
                "fields": "files(id)",
                "pageSize": 1000,
            },
            headers=self._headers(),
        )
        found.raise_for_status()
        old = [f["id"] for f in found.json().get("files", [])][keep:]
        for file_id in old:
            self.http.delete(f"{API}/files/{file_id}", headers=self._headers()).raise_for_status()
        return len(old)


_override: DriveArchive | None = None
_cache: dict[str, GoogleDriveArchive] = {}


def get_archive(zone: "Zone | None" = None) -> DriveArchive | None:
    """The archive for a zone: its own Drive account, else the deployment-wide one, else None."""
    if _override is not None:
        return _override
    settings = get_settings()
    if zone is not None and zone.drive_refresh_token and zone.drive_folder_id:
        key = f"{zone.id}:{zone.drive_folder_id}:{zone.drive_refresh_token[-12:]}"
        if key not in _cache:
            _cache[key] = GoogleDriveArchive(
                refresh_token=decrypt(zone.drive_refresh_token), folder_id=zone.drive_folder_id
            )
        return _cache[key]
    if settings.drive_backend == "google" and settings.google_refresh_token:
        return _cache.setdefault("global", GoogleDriveArchive())
    return None


def set_archive(archive: DriveArchive | None) -> None:
    """Force one archive for every zone (tests)."""
    global _override
    _override = archive
