import os

from .base import StorageAdapter


def create_adapter() -> StorageAdapter:
    backend = os.environ.get("STORAGE_BACKEND", "s3")

    if backend == "s3":
        from .s3_adapter import S3Adapter
        return S3Adapter(
            bucket=os.environ["S3_BUCKET"],
            provider=os.environ.get("PROVIDER_NAME", "aws"),
            endpoint_url=os.environ.get("S3_ENDPOINT_URL"),
            region=os.environ.get("S3_REGION"),
            addressing_style=os.environ.get("S3_ADDRESSING_STYLE", "virtual"),
        )

    if backend == "azure":
        from .azure_adapter import AzureBlobAdapter
        return AzureBlobAdapter(
            connection_string=os.environ["AZURE_STORAGE_CONNECTION_STRING"],
            container=os.environ["AZURE_CONTAINER"],
        )

    raise ValueError(f"Ismeretlen STORAGE_BACKEND: {backend}")
