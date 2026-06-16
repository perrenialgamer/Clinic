"""Pluggable file storage.

A small abstraction so the application logic never depends on *where* files
live. The ``local`` backend writes under ``STORAGE_LOCAL_DIR`` (great for a
clinic PC); the ``s3`` backend targets any S3-compatible service (AWS S3,
Supabase Storage, Cloudflare R2). Swapping backends is a config change only.
"""

from __future__ import annotations

import os
import re
import uuid
from abc import ABC, abstractmethod

from app.core.config import settings

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_name(name: str) -> str:
    """Strip path separators and unusual characters from an upload name."""
    base = os.path.basename(name or "file")
    base = _SAFE.sub("_", base).strip("._") or "file"
    return base[:120]


def build_key(patient_id: int, original_name: str) -> str:
    """A collision-resistant storage key namespaced by patient."""
    return f"patients/{patient_id}/{uuid.uuid4().hex}_{_safe_name(original_name)}"


class StorageBackend(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes, content_type: str | None = None) -> str: ...

    @abstractmethod
    def load(self, key: str) -> bytes: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def local_path(self, key: str) -> str | None:
        """Absolute filesystem path if available (local backend), else None."""


class LocalStorage(StorageBackend):
    def __init__(self, root: str) -> None:
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)

    def _full(self, key: str) -> str:
        # Defence-in-depth: never let a key escape the storage root.
        full = os.path.abspath(os.path.join(self.root, key))
        if not full.startswith(self.root + os.sep) and full != self.root:
            raise ValueError("Invalid storage key (path traversal blocked)")
        return full

    def save(self, key: str, data: bytes, content_type: str | None = None) -> str:
        full = self._full(key)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data)
        return key

    def load(self, key: str) -> bytes:
        with open(self._full(key), "rb") as fh:
            return fh.read()

    def delete(self, key: str) -> None:
        try:
            os.remove(self._full(key))
        except FileNotFoundError:
            pass

    def local_path(self, key: str) -> str | None:
        return self._full(key)


class S3Storage(StorageBackend):
    """S3-compatible backend (lazy-imports boto3 so it stays optional)."""

    def __init__(self) -> None:
        try:
            import boto3  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "STORAGE_BACKEND=s3 requires boto3 (`pip install boto3`)."
            ) from exc
        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            region_name=settings.s3_region or None,
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.s3_access_key or None,
            aws_secret_access_key=settings.s3_secret_key or None,
        )

    def save(self, key: str, data: bytes, content_type: str | None = None) -> str:
        extra = {"ContentType": content_type} if content_type else {}
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, **extra)
        return key

    def load(self, key: str) -> bytes:
        obj = self.client.get_object(Bucket=self.bucket, Key=key)
        return obj["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def local_path(self, key: str) -> str | None:
        return None


def get_storage() -> StorageBackend:
    if settings.storage_backend == "s3":
        return S3Storage()
    return LocalStorage(settings.storage_local_dir)
