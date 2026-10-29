from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import BinaryIO


class ObjectNotFound(Exception):
    pass


@dataclass
class ObjectInfo:
    key: str
    size: int
    last_modified: str
    metadata: dict[str, str] = field(default_factory=dict)
    etag: str | None = None
    content_type: str | None = None
    storage_class: str | None = None
    encryption: str | None = None


@dataclass
class VersionInfo:
    version_id: str
    is_latest: bool
    last_modified: str


class StorageAdapter(ABC):

    provider: str = "unknown"

    @abstractmethod
    def put(self, key: str, data: bytes, metadata: dict[str, str] | None = None,
            content_type: str | None = None, storage_class: str | None = None,
            encrypt: bool = False) -> None:
        ...

    @abstractmethod
    def upload_file(self, key: str, fileobj: BinaryIO, metadata: dict[str, str] | None = None,
                    content_type: str | None = None) -> None:
        ...

    @abstractmethod
    def get(self, key: str) -> bytes:
        ...

    @abstractmethod
    def get_range(self, key: str, start: int, end: int) -> bytes:
        ...

    @abstractmethod
    def get_if_none_match(self, key: str, etag: str) -> bytes | None:
        ...

    @abstractmethod
    def delete(self, key: str) -> None:
        ...

    @abstractmethod
    def list(self, prefix: str = "") -> list[ObjectInfo]:
        ...

    @abstractmethod
    def head(self, key: str) -> ObjectInfo:
        ...

    @abstractmethod
    def copy(self, src_key: str, dst_key: str) -> None:
        ...

    @abstractmethod
    def presigned_url(self, key: str, expires_seconds: int = 3600) -> str:
        ...

    @abstractmethod
    def presigned_upload_url(self, key: str, expires_seconds: int = 3600) -> str:
        ...

    @abstractmethod
    def list_versions(self, key: str) -> list[VersionInfo]:
        ...
