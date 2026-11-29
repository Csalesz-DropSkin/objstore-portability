import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from common import PREFIX, RCLONE_META, azure_container, s3_client

VERSION_SUFFIX = re.compile(r"-v\d{4}-\d{2}-\d{2}-\d{6}-\d{3}")


class S3Target:
    def __init__(self, name):
        self.s3, self.bucket = s3_client(name)

    def keys(self, prefix):
        out = []
        for page in self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix):
            out += [o["Key"] for o in page.get("Contents", [])]
        return out

    def read(self, key):
        r = self.s3.get_object(Bucket=self.bucket, Key=key)
        return r["Body"].read(), r.get("ContentType"), r.get("Metadata", {})

    def versions(self, key):
        r = self.s3.list_object_versions(Bucket=self.bucket, Prefix=key)
        return sum(1 for v in r.get("Versions", []) if v["Key"] == key)


class AzureTarget:
    def __init__(self):
        self.c = azure_container()

    def keys(self, prefix):
        return [b.name for b in self.c.list_blobs(name_starts_with=prefix)]

    def read(self, key):
        b = self.c.get_blob_client(key)
        p = b.get_blob_properties()
        return b.download_blob().readall(), p.content_settings.content_type, dict(p.metadata or {})

    def versions(self, key):
        return sum(1 for b in self.c.list_blobs(name_starts_with=key, include=["versions"]) if b.name == key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["aws", "obs", "azure"], required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--prefix", default=PREFIX)
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent / "results"
    manifest = json.loads((root / "migration-manifest.json").read_text(encoding="utf-8"))
    target = AzureTarget() if args.target == "azure" else S3Target(args.target)

    present = set(target.keys(args.prefix))
    expected = {args.prefix + o["key"] for o in manifest["objects"]}
    stats = {"objects": len(expected), "present": 0, "content_ok": 0, "content_type_ok": 0,
             "metadata_ok": 0, "metadata_case_preserved": 0, "multipart_ok": 0,
             "versioned_objects": 0, "versions_preserved": 0}
    issues = []
    extra_meta = set()
    for o in manifest["objects"]:
        key = args.prefix + o["key"]
        if key not in present:
            issues.append({"key": o["key"], "problem": "missing"})
            continue
        stats["present"] += 1
        body, ctype, meta = target.read(key)
        if hashlib.sha256(body).hexdigest() == o["sha256"]:
            stats["content_ok"] += 1
            if o["multipart"]:
                stats["multipart_ok"] += 1
        else:
            issues.append({"key": o["key"], "problem": "content differs"})
        if ctype == o["content_type"]:
            stats["content_type_ok"] += 1
        else:
            issues.append({"key": o["key"], "problem": f"content type {ctype!r}"})
        got = {k.lower(): v for k, v in meta.items() if k.lower() not in RCLONE_META}
        extra_meta |= {k for k in meta if k.lower() in RCLONE_META}
        if got == o["metadata"]:
            stats["metadata_ok"] += 1
            if "mixed-case" not in o["metadata"] or "Mixed-Case" in meta:
                stats["metadata_case_preserved"] += 1
        else:
            issues.append({"key": o["key"], "problem": "metadata differs",
                           "expected": o["metadata"], "got": dict(meta)})
        if o["versions"] > 1:
            stats["versioned_objects"] += 1
            n = target.versions(key)
            if n == o["versions"]:
                stats["versions_preserved"] += 1
            else:
                issues.append({"key": o["key"], "problem": f"versions {n}/{o['versions']}"})

    extra = sorted(present - expected)
    result = {
        "label": args.label,
        "target": args.target,
        "prefix": args.prefix,
        "checked": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "summary": stats,
        "rclone_metadata_keys": sorted(extra_meta),
        "extra_objects": len(extra),
        "extra_versioned_copies": sum(1 for k in extra if VERSION_SUFFIX.search(k)),
        "extra_examples": extra[:10],
        "issues": issues[:100],
        "issue_count": len(issues),
    }
    out = root / f"migration-{args.label}-{datetime.now():%Y%m%d}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    print(f"extra objects: {len(extra)}, issues: {len(issues)} -> {out}")


if __name__ == "__main__":
    main()
