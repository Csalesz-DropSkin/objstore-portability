import os

os.environ.setdefault("AWS_REQUEST_CHECKSUM_CALCULATION", "when_required")
os.environ.setdefault("AWS_RESPONSE_CHECKSUM_VALIDATION", "when_required")

import boto3
from botocore.config import Config

PREFIX = "migration/"
OBS_ENDPOINT = "https://obs.eu-de.otc.t-systems.com"
RCLONE_META = {"mtime", "btime", "md5chksum"}


def s3_client(target):
    if target == "aws":
        return boto3.client(
            "s3",
            region_name=os.environ.get("AWS_MIG_REGION", "eu-central-1"),
            aws_access_key_id=os.environ["AWS_MIG_ACCESS_KEY"],
            aws_secret_access_key=os.environ["AWS_MIG_SECRET_KEY"],
            config=Config(signature_version="s3v4"),
        ), os.environ["AWS_MIG_BUCKET"]
    if target == "obs":
        return boto3.client(
            "s3",
            endpoint_url=os.environ.get("OBS_MIG_ENDPOINT", OBS_ENDPOINT),
            region_name="eu-de",
            aws_access_key_id=os.environ["OBS_MIG_ACCESS_KEY"],
            aws_secret_access_key=os.environ["OBS_MIG_SECRET_KEY"],
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        ), os.environ["OBS_MIG_BUCKET"]
    raise ValueError(target)


def azure_container():
    from azure.storage.blob import BlobServiceClient
    account = os.environ["AZ_MIG_ACCOUNT"]
    service = BlobServiceClient(f"https://{account}.blob.core.windows.net",
                                credential=os.environ["AZ_MIG_KEY"])
    return service.get_container_client(os.environ.get("AZ_MIG_CONTAINER", "objstore"))
