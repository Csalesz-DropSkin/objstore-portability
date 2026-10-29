from contextlib import contextmanager

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import ClientError

from .base import ObjectInfo, ObjectNotFound, StorageAdapter, VersionInfo

STORAGE_CLASSES = {"hot": "STANDARD", "cool": "STANDARD_IA", "cold": "GLACIER"}
GENERIC_CLASSES = {v: k for k, v in STORAGE_CLASSES.items()}
NOT_FOUND_CODES = {"NoSuchKey", "NotFound", "404"}
PART_SIZE = 8 * 1024 * 1024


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
        self.transfer = TransferConfig(multipart_threshold=PART_SIZE,
                                       multipart_chunksize=PART_SIZE)

    @contextmanager
    def _not_found(self, key):
        try:
            yield
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in NOT_FOUND_CODES:
                raise ObjectNotFound(key) from exc
            raise

    def put(self, key, data, metadata=None, content_type=None, storage_class=None,
            encrypt=False):
        extra = {}
        if content_type:
            extra["ContentType"] = content_type
        if storage_class:
            extra["StorageClass"] = STORAGE_CLASSES.get(storage_class, storage_class)
        if encrypt:
            extra["ServerSideEncryption"] = "AES256"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data,
                               Metadata=metadata or {}, **extra)

    def upload_file(self, key, fileobj, metadata=None, content_type=None):
        extra = {"Metadata": metadata or {}}
        if content_type:
            extra["ContentType"] = content_type
        self.client.upload_fileobj(fileobj, self.bucket, key, ExtraArgs=extra,
                                   Config=self.transfer)

    def get(self, key):
        with self._not_found(key):
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def get_range(self, key, start, end):
        with self._not_found(key):
            r = self.client.get_object(Bucket=self.bucket, Key=key, Range=f"bytes={start}-{end}")
            return r["Body"].read()

    def get_if_none_match(self, key, etag):
        try:
            with self._not_found(key):
                r = self.client.get_object(Bucket=self.bucket, Key=key, IfNoneMatch=f'"{etag}"')
                return r["Body"].read()
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in {"304", "NotModified"}:
                return None
            raise

    def delete(self, key):
        with self._not_found(key):
            self.client.delete_object(Bucket=self.bucket, Key=key)

    def list(self, prefix=""):
        result = []
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                result.append(ObjectInfo(
                    key=obj["Key"], size=obj["Size"],
                    last_modified=obj["LastModified"].isoformat(),
                    etag=obj.get("ETag", "").strip('"') or None,
                    storage_class=GENERIC_CLASSES.get(obj.get("StorageClass", "STANDARD"),
                                                      obj.get("StorageClass"))))
        return result

    def head(self, key):
        with self._not_found(key):
            r = self.client.head_object(Bucket=self.bucket, Key=key)
        raw_class = r.get("StorageClass", "STANDARD")
        return ObjectInfo(key=key, size=r["ContentLength"],
                          last_modified=r["LastModified"].isoformat(),
                          metadata=r.get("Metadata", {}),
                          etag=r.get("ETag", "").strip('"') or None,
                          content_type=r.get("ContentType"),
                          storage_class=GENERIC_CLASSES.get(raw_class, raw_class),
                          encryption=r.get("ServerSideEncryption"))

    def copy(self, src_key, dst_key):
        with self._not_found(src_key):
            self.client.copy_object(Bucket=self.bucket, Key=dst_key,
                                    CopySource={"Bucket": self.bucket, "Key": src_key})

    def presigned_url(self, key, expires_seconds=3600):
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_seconds)

    def presigned_upload_url(self, key, expires_seconds=3600):
        return self.client.generate_presigned_url(
            "put_object", Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_seconds)

    def list_versions(self, key):
        r = self.client.list_object_versions(Bucket=self.bucket, Prefix=key)
        return [VersionInfo(version_id=v["VersionId"], is_latest=v["IsLatest"],
                            last_modified=v["LastModified"].isoformat())
                for v in r.get("Versions", []) if v["Key"] == key]
