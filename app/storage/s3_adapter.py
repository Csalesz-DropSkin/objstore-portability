import boto3
from botocore.config import Config

from .base import ObjectInfo, StorageAdapter, VersionInfo


class S3Adapter(StorageAdapter):
    def __init__(self, bucket: str, provider: str = "aws", endpoint_url: str | None = None,
                 region: str | None = None, addressing_style: str = "virtual"):
        self.provider = provider
        self.bucket = bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            region_name=region or None,
            config=Config(signature_version="s3v4",
                          s3={"addressing_style": addressing_style}),
        )

    def put(self, key, data, metadata=None, content_type=None):
        extra = {"ContentType": content_type} if content_type else {}
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data,
                               Metadata=metadata or {}, **extra)

    def get(self, key):
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def delete(self, key):
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def list(self, prefix=""):
        result = []
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                result.append(ObjectInfo(key=obj["Key"], size=obj["Size"],
                                         last_modified=obj["LastModified"].isoformat()))
        return result

    def head(self, key):
        r = self.client.head_object(Bucket=self.bucket, Key=key)
        return ObjectInfo(key=key, size=r["ContentLength"],
                          last_modified=r["LastModified"].isoformat(),
                          metadata=r.get("Metadata", {}))

    def copy(self, src_key, dst_key):
        self.client.copy_object(Bucket=self.bucket, Key=dst_key,
                                CopySource={"Bucket": self.bucket, "Key": src_key})

    def presigned_url(self, key, expires_seconds=3600):
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_seconds)

    def list_versions(self, key):
        r = self.client.list_object_versions(Bucket=self.bucket, Prefix=key)
        return [VersionInfo(version_id=v["VersionId"], is_latest=v["IsLatest"],
                            last_modified=v["LastModified"].isoformat())
                for v in r.get("Versions", []) if v["Key"] == key]
