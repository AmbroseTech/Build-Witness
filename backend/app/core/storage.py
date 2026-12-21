from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, status

from app.core.config import get_settings

ALLOWED_MIME_EXTENSIONS: dict[str, set[str]] = {
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/webp": {".webp"},
    "image/gif": {".gif"},
    "application/pdf": {".pdf"},
    "text/csv": {".csv"},
    "text/plain": {".txt", ".md", ".csv"},
}

MAGIC_BYTES: dict[str, list[bytes]] = {
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/gif": [b"GIF87a", b"GIF89a"],
    "image/webp": [b"RIFF"],
    "application/pdf": [b"%PDF-"],
}

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


@dataclass
class StoredFile:
    storage_key: str
    filename: str
    mime_type: str
    size_bytes: int


def validate_upload(filename: str, content_type: str, data: bytes) -> tuple[str, str]:
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {MAX_UPLOAD_BYTES // (1024 * 1024)}MB",
        )

    clean_name = os.path.basename(filename or "")
    if not clean_name or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid filename")

    ext = Path(clean_name).suffix.lower()
    mime = (content_type or "").split(";")[0].strip().lower()
    allowed_exts = ALLOWED_MIME_EXTENSIONS.get(mime)
    if not allowed_exts or ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{mime}' with extension '{ext}'",
        )

    expected_magics = MAGIC_BYTES.get(mime)
    if expected_magics and not any(data.startswith(sig) for sig in expected_magics):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match declared MIME type",
        )

    return clean_name, ext


class StorageService:
    def __init__(self) -> None:
        settings = get_settings()
        self.provider = settings.storage_provider
        self.base_path = Path(settings.storage_local_path).resolve()

    def save(self, workspace_id: str, category: str, filename: str, content_type: str, data: bytes) -> StoredFile:
        clean_name, ext = validate_upload(filename, content_type, data)
        safe_category = "".join(ch for ch in category if ch.isalnum() or ch in ("-", "_")) or "files"
        safe_workspace = "".join(ch for ch in workspace_id if ch.isalnum() or ch in ("-", "_"))
        storage_name = f"{uuid.uuid4().hex}{ext}"
        rel_key = f"{safe_workspace}/{safe_category}/{storage_name}"

        if self.provider == "local":
            target = (self.base_path / rel_key).resolve()
            if not str(target).startswith(str(self.base_path)):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Path traversal blocked")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return StoredFile(
            storage_key=rel_key,
            filename=clean_name,
            mime_type=content_type,
            size_bytes=len(data),
        )

    def read(self, storage_key: str) -> bytes:
        target = (self.base_path / storage_key).resolve()
        if not str(target).startswith(str(self.base_path)) or not target.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        return target.read_bytes()
