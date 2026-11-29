import hashlib
import io
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

from boto3.s3.transfer import TransferConfig

from common import PREFIX, s3_client

SEED = 20261129
FOLDERS = ["docs", "docs/2025", "docs/2026/q4", "images", "data/raw", "data/processed", "logs"]
TYPES = {"docs": "text/plain", "images": "image/png", "data": "application/json", "logs": "text/plain"}
PART = 8 * 1024 * 1024


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    rnd = random.Random(SEED)
    s3, bucket = s3_client("aws")
    transfer = TransferConfig(multipart_threshold=PART, multipart_chunksize=PART)
    objects = []
    for i in range(count):
        folder = FOLDERS[i % len(FOLDERS)]
        key = f"{folder}/file-{i:04d}.bin"
        multipart = i % 60 == 0
        size = 12 * 1024 * 1024 if multipart else rnd.randint(1024, 64 * 1024)
        versions = 3 if i % 30 == 5 else 1
        meta = {"author": "kallay", "index": str(i), "project-name": "objstore-portability"}
        if i % 10 == 0:
            meta["Mixed-Case"] = "Value"
        content_type = TYPES[folder.split("/")[0]]
        hashes = []
        for _ in range(versions):
            body = rnd.randbytes(size)
            if multipart:
                s3.upload_fileobj(io.BytesIO(body), bucket, PREFIX + key,
                                  ExtraArgs={"Metadata": meta, "ContentType": content_type},
                                  Config=transfer)
            else:
                s3.put_object(Bucket=bucket, Key=PREFIX + key, Body=body,
                              Metadata=meta, ContentType=content_type)
            hashes.append(hashlib.sha256(body).hexdigest())
        objects.append({
            "key": key,
            "size": size,
            "content_type": content_type,
            "metadata": {k.lower(): v for k, v in meta.items()},
            "versions": versions,
            "sha256": hashes[-1],
            "sha256_versions": hashes,
            "multipart": multipart,
        })
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{count}")
    manifest = {
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "aws",
        "bucket": bucket,
        "prefix": PREFIX,
        "objects": objects,
    }
    out = Path(__file__).resolve().parent.parent / "results" / "migration-manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(o["size"] * o["versions"] for o in objects)
    print(f"{len(objects)} objects, {sum(o['versions'] for o in objects)} versions, "
          f"{total / 1024 / 1024:.1f} MiB -> {out}")


if __name__ == "__main__":
    main()
