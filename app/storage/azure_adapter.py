from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from azure.core import MatchConditions
from azure.core.exceptions import ResourceNotFoundError, ResourceNotModifiedError
from azure.storage.blob import (BlobSasPermissions, BlobServiceClient,
                                ContentSettings, StandardBlobTier, generate_blob_sas)

from .base import ObjectInfo, ObjectNotFound, StorageAdapter, VersionInfo

TIERS = {"hot": StandardBlobTier.HOT, "cool": StandardBlobTier.COOL,
         "cold": StandardBlobTier.COLD}
BLOCK_SIZE = 8 * 1024 * 1024


class AzureBlobAdapter(StorageAdapter):
    provider = "azure"

    def __init__(self, connection_string: str, container: str):
        self.service = BlobServiceClient.from_connection_string(
            connection_string, max_single_put_size=BLOCK_SIZE, max_block_size=BLOCK_SIZE)
        self.container = self.service.get_container_client(container)
        self.container_name = container

    @contextmanager
    def _not_found(self, key):
        try:
            yield
        except ResourceNotFoundError as exc:
            raise ObjectNotFound(key) from exc

    def put(self, key, data, metadata=None, content_type=None, storage_class=None,
            encrypt=False):
        settings = ContentSettings(content_type=content_type) if content_type else None
        tier = TIERS.get(storage_class) if storage_class else None
        self.container.upload_blob(key, data, overwrite=True, metadata=metadata or {},
                                   content_settings=settings, standard_blob_tier=tier)

    def upload_file(self, key, fileobj, metadata=None, content_type=None):
        settings = ContentSettings(content_type=content_type) if content_type else None
        self.container.upload_blob(key, fileobj, overwrite=True, metadata=metadata or {},
                                   content_settings=settings, max_concurrency=4)

    def get(self, key):
        with self._not_found(key):
            return self.container.download_blob(key).readall()

    def get_range(self, key, start, end):
        with self._not_found(key):
            return self.container.download_blob(key, offset=start,
                                                length=end - start + 1).readall()

    def get_if_none_match(self, key, etag):
        try:
            with self._not_found(key):
                return self.container.download_blob(
                    key, etag=f'"{etag}"', match_condition=MatchConditions.IfModified).readall()
        except ResourceNotModifiedError:
            return None

    def delete(self, key):
        with self._not_found(key):
            self.container.delete_blob(key)

    def list(self, prefix=""):
        return [ObjectInfo(key=b.name, size=b.size, last_modified=b.last_modified.isoformat(),
                           etag=(b.etag or "").strip('"') or None,
                           storage_class=str(b.blob_tier).lower() if b.blob_tier else None)
                for b in self.container.list_blobs(name_starts_with=prefix or None)]

    def head(self, key):
        with self._not_found(key):
            p = self.container.get_blob_client(key).get_blob_properties()
        return ObjectInfo(key=key, size=p.size, last_modified=p.last_modified.isoformat(),
                          metadata=p.metadata or {},
                          etag=(p.etag or "").strip('"') or None,
                          content_type=p.content_settings.content_type,
                          storage_class=str(p.blob_tier).lower() if p.blob_tier else None,
                          encryption="service-managed" if p.server_encrypted else None)

    def copy(self, src_key, dst_key):
        with self._not_found(src_key):
            src = self.container.get_blob_client(src_key)
            props = src.get_blob_properties()
            data = src.download_blob().readall()
        self.put(dst_key, data, metadata=props.metadata,
                 content_type=props.content_settings.content_type)

    def _sas_url(self, key, permission, expires_seconds):
        sas = generate_blob_sas(
            account_name=self.service.account_name,
            container_name=self.container_name,
            blob_name=key,
            account_key=self.service.credential.account_key,
            permission=permission,
            expiry=datetime.now(timezone.utc) + timedelta(seconds=expires_seconds),
        )
        return f"{self.container.get_blob_client(key).url}?{sas}"

    def presigned_url(self, key, expires_seconds=3600):
        return self._sas_url(key, BlobSasPermissions(read=True), expires_seconds)

    def presigned_upload_url(self, key, expires_seconds=3600):
        return self._sas_url(key, BlobSasPermissions(create=True, write=True), expires_seconds)

    def list_versions(self, key):
        return [VersionInfo(version_id=b.version_id, is_latest=bool(b.is_current_version),
                            last_modified=b.last_modified.isoformat())
                for b in self.container.list_blobs(name_starts_with=key, include=["versions"])
                if b.name == key]
