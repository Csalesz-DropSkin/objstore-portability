from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ObjectInfo:
    key: str
    size: int
    last_modified: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass
class VersionInfo:
    version_id: str
    is_latest: bool
    last_modified: str


class StorageAdapter(ABC):

    provider: str = "unknown"

    @abstractmethod
    def put(self, key: str, data: bytes, metadata: dict[str, str] | None = None,
            content_type: str | None = None) -> None:
        ...

    @abstractmethod
    def get(self, key: str) -> bytes:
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
    def list_versions(self, key: str) -> list[VersionInfo]:
        ...
