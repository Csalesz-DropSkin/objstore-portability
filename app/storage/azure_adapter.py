from datetime import datetime, timedelta, timezone

from azure.storage.blob import (BlobSasPermissions, BlobServiceClient,
                                ContentSettings, generate_blob_sas)

from .base import ObjectInfo, StorageAdapter, VersionInfo


class AzureBlobAdapter(StorageAdapter):
    provider = "azure"

    def __init__(self, connection_string: str, container: str):
        self.service = BlobServiceClient.from_connection_string(connection_string)
        self.container = self.service.get_container_client(container)
        self.container_name = container

    def put(self, key, data, metadata=None, content_type=None):
        settings = ContentSettings(content_type=content_type) if content_type else None
        self.container.upload_blob(key, data, overwrite=True,
                                   metadata=metadata or {}, content_settings=settings)

    def get(self, key):
        return self.container.download_blob(key).readall()

    def delete(self, key):
        self.container.delete_blob(key)

    def list(self, prefix=""):
        return [ObjectInfo(key=b.name, size=b.size, last_modified=b.last_modified.isoformat())
                for b in self.container.list_blobs(name_starts_with=prefix or None)]

    def head(self, key):
        p = self.container.get_blob_client(key).get_blob_properties()
        return ObjectInfo(key=key, size=p.size, last_modified=p.last_modified.isoformat(),
                          metadata=p.metadata or {})

    def copy(self, src_key, dst_key):
        src = self.container.get_blob_client(src_key)
        props = src.get_blob_properties()
        self.put(dst_key, src.download_blob().readall(), metadata=props.metadata,
                 content_type=props.content_settings.content_type)

    def presigned_url(self, key, expires_seconds=3600):
        sas = generate_blob_sas(
            account_name=self.service.account_name,
            container_name=self.container_name,
            blob_name=key,
            account_key=self.service.credential.account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.now(timezone.utc) + timedelta(seconds=expires_seconds),
        )
        return f"{self.container.get_blob_client(key).url}?{sas}"

    def list_versions(self, key):
        return [VersionInfo(version_id=b.version_id, is_latest=bool(b.is_current_version),
                            last_modified=b.last_modified.isoformat())
                for b in self.container.list_blobs(name_starts_with=key, include=["versions"])
                if b.name == key]
