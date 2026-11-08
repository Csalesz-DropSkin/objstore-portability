import argparse
import csv
import io
import json
import os
import subprocess
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from storage import ObjectNotFound, StorageAdapter, create_adapter

OK, DEVIATION, FAIL = "ok", "eltéréssel", "fail"


class Deviation(Exception):
    pass


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def deviate_if(condition: bool, message: str) -> None:
    if condition:
        raise Deviation(message)


def run_suite(store: StorageAdapter, large_mb: int | None = None) -> list[dict]:
    large_mb = large_mb or int(os.environ.get("COMPAT_LARGE_MB", "20"))
    prefix = f"compat-test/{uuid.uuid4().hex[:8]}/"
    key = prefix + "proba.txt"
    copy_key = prefix + "masolat.txt"
    big_key = prefix + "nagy.bin"
    payload = "árvíztűrő tükörfúrógép".encode()

    def t_put():
        store.put(key, payload, metadata={"szerzo": "teszt"}, content_type="text/plain")

    def t_get():
        expect(store.get(key) == payload, "eltérő tartalom")

    def t_head_size():
        expect(store.head(key).size == len(payload), "rossz méret")

    def t_content_type():
        ct = store.head(key).content_type
        expect(ct is not None, "nincs content-type")
        deviate_if(ct != "text/plain", f"visszakapott content-type: {ct}")

    def t_metadata():
        meta = store.head(key).metadata
        expect(meta.get("szerzo") == "teszt", f"visszakapott metaadat: {meta}")

    def t_metadata_key_case():
        k = prefix + "kisnagybetu.txt"
        store.put(k, b"x", metadata={"SzerzoNev": "teszt"})
        meta = store.head(k).metadata
        if "SzerzoNev" in meta:
            return
        lowered = {m.lower(): v for m, v in meta.items()}
        expect(lowered.get("szerzonev") == "teszt", f"visszakapott metaadat: {meta}")
        raise Deviation(f"a kulcs kis-nagybetűi nem maradtak meg: {list(meta)}")

    def t_metadata_non_ascii():
        k = prefix + "ekezetes-meta.txt"
        store.put(k, b"x", metadata={"cim": "árvíztűrő"})
        value = store.head(k).metadata.get("cim")
        deviate_if(value != "árvíztűrő", f"visszakapott érték: {value!r}")

    def t_list_prefix():
        expect(key in [o.key for o in store.list(prefix)], "nem jelenik meg a listában")

    def t_read_after_write():
        k = prefix + "felulir.txt"
        store.put(k, b"v1")
        expect(store.get(k) == b"v1", "az első írás után régi/hiányzó tartalom")
        store.put(k, b"v2")
        expect(store.get(k) == b"v2", "felülírás után a régi tartalmat adta vissza")
        expect(k in [o.key for o in store.list(prefix)], "írás után nem listázza azonnal")

    def t_range_get():
        expect(store.get_range(key, 0, 4) == payload[0:5], "eltérő részleges tartalom")

    def t_conditional_get():
        etag = store.head(key).etag
        expect(etag is not None, "nincs ETag")
        expect(store.get_if_none_match(key, etag) is None,
               "egyező ETag mellett is visszaadta a tartalmat")

    def t_copy():
        store.copy(key, copy_key)
        expect(store.get(copy_key) == payload, "a másolat tartalma eltér")

    def t_copy_metadata():
        meta = store.head(copy_key).metadata
        expect(meta.get("szerzo") == "teszt", f"a másolat metaadata: {meta}")

    def t_presigned_url():
        with urllib.request.urlopen(store.presigned_url(key, 60), timeout=10) as r:
            expect(r.read() == payload, "a presigned URL más tartalmat adott")

    def t_presigned_upload():
        k = prefix + "presigned-feltoltes.txt"
        req = urllib.request.Request(store.presigned_upload_url(k, 60), data=b"feltoltve",
                                     method="PUT")
        with urllib.request.urlopen(req, timeout=10):
            pass
        expect(store.get(k) == b"feltoltve", "a feltöltött tartalom eltér")

    def t_multipart_upload():
        size = large_mb * 1024 * 1024
        data = os.urandom(size)
        store.upload_file(big_key, io.BytesIO(data), content_type="application/octet-stream")
        expect(store.head(big_key).size == size, "rossz méret")
        expect(store.get_range(big_key, size - 1024, size - 1) == data[-1024:],
               "eltérő tartalom a fájl végén")

    def t_storage_class():
        k = prefix + "ritka.txt"
        store.put(k, b"x", storage_class="cool")
        sc = store.head(k).storage_class
        expect(sc is not None, "nem adja vissza a tárolási osztályt")
        deviate_if(sc != "cool", f"visszakapott tárolási osztály: {sc}")

    def t_sse():
        k = prefix + "titkositott.txt"
        store.put(k, b"x", encrypt=True)
        enc = store.head(k).encryption
        expect(enc is not None, "nem jelez titkosítást")
        deviate_if(enc != "AES256", f"titkosítás jelölése: {enc}")

    def t_versions():
        store.put(key, payload + b"!")
        expect(len(store.list_versions(key)) >= 2, "nincs verziókezelés (be van kapcsolva?)")

    def t_not_found():
        try:
            store.get(prefix + "nincs-ilyen.txt")
        except ObjectNotFound:
            return
        raise AssertionError("nem létező objektumra nem jött hiba")

    def t_delete_missing():
        try:
            store.delete(prefix + "nincs-ilyen.txt")
        except ObjectNotFound:
            raise Deviation("nem létező objektum törlése hibát ad (nem idempotens)")

    def t_delete():
        store.delete(key)
        store.delete(copy_key)
        expect(key not in [o.key for o in store.list(prefix)], "törlés után is listázza")

    tests = [t_put, t_get, t_head_size, t_content_type, t_metadata, t_metadata_key_case,
             t_metadata_non_ascii, t_list_prefix, t_read_after_write, t_range_get,
             t_conditional_get, t_copy, t_copy_metadata, t_presigned_url, t_presigned_upload,
             t_multipart_upload, t_storage_class, t_sse, t_versions, t_not_found,
             t_delete_missing, t_delete]

    results = []
    for test in tests:
        start = time.perf_counter()
        try:
            test()
            status, error = OK, None
        except Deviation as exc:
            status, error = DEVIATION, str(exc)
        except Exception as exc:
            status, error = FAIL, f"{type(exc).__name__}: {exc}"
        results.append({"test": test.__name__.removeprefix("t_"), "status": status,
                        "ms": round((time.perf_counter() - start) * 1000, 1),
                        "error": error})

    try:
        for obj in store.list(prefix):
            store.delete(obj.key)
    except Exception:
        pass
    return results


def run_info() -> dict:
    commit = os.environ.get("GIT_COMMIT")
    if not commit:
        try:
            commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                    check=True, cwd=Path(__file__).parent).stdout.strip()
        except Exception:
            commit = None
    return {"commit": commit, "runner": os.environ.get("COMPAT_RUNNER", "local")}


def save_results(provider: str, results: list[dict], out_dir: str) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    json_path = out / f"{provider}-{stamp}.json"
    csv_path = out / f"{provider}-{stamp}.csv"
    json_path.write_text(json.dumps({"provider": provider, "timestamp": stamp, **run_info(),
                                     "results": results}, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["provider", "test", "status", "ms", "error"])
        writer.writeheader()
        for row in results:
            writer.writerow({"provider": provider, **row})
    return [json_path, csv_path]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.environ.get("RESULTS_DIR"))
    parser.add_argument("--large-mb", type=int, default=None)
    args = parser.parse_args()

    adapter = create_adapter()
    suite = run_suite(adapter, args.large_mb)
    print(json.dumps({"provider": adapter.provider, **run_info(), "results": suite},
                     ensure_ascii=False, indent=2))
    if args.out:
        for path in save_results(adapter.provider, suite, args.out):
            print(f"mentve: {path}")
