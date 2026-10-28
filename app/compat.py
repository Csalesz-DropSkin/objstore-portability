import json
import time
import urllib.request
import uuid

from storage import StorageAdapter, create_adapter


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def run_suite(store: StorageAdapter) -> list[dict]:
    prefix = f"compat-test/{uuid.uuid4().hex[:8]}/"
    key, copy_key = prefix + "proba.txt", prefix + "masolat.txt"
    payload = "árvíztűrő tükörfúrógép".encode()

    def t_put():
        store.put(key, payload, metadata={"szerzo": "teszt"}, content_type="text/plain")

    def t_get():
        expect(store.get(key) == payload, "eltérő tartalom")

    def t_head_size():
        expect(store.head(key).size == len(payload), "rossz méret")

    def t_metadata():
        meta = store.head(key).metadata
        expect(meta.get("szerzo") == "teszt", f"visszakapott metaadat: {meta}")

    def t_list_prefix():
        expect(key in [o.key for o in store.list(prefix)], "nem jelenik meg a listában")

    def t_copy():
        store.copy(key, copy_key)
        expect(store.get(copy_key) == payload, "a másolat tartalma eltér")

    def t_presigned_url():
        with urllib.request.urlopen(store.presigned_url(key, 60), timeout=10) as r:
            expect(r.read() == payload, "a presigned URL más tartalmat adott")

    def t_versions():
        store.put(key, payload + b"!")
        expect(len(store.list_versions(key)) >= 2, "nincs verziókezelés (be van kapcsolva?)")

    def t_delete():
        store.delete(key)
        store.delete(copy_key)
        expect(key not in [o.key for o in store.list(prefix)], "törlés után is listázza")

    tests = [t_put, t_get, t_head_size, t_metadata, t_list_prefix,
             t_copy, t_presigned_url, t_versions, t_delete]

    results = []
    for test in tests:
        start = time.perf_counter()
        try:
            test()
            status, error = "ok", None
        except Exception as exc:
            status, error = "fail", f"{type(exc).__name__}: {exc}"
        results.append({"test": test.__name__.removeprefix("t_"), "status": status,
                        "ms": round((time.perf_counter() - start) * 1000, 1),
                        "error": error})
    return results


if __name__ == "__main__":
    adapter = create_adapter()
    print(json.dumps({"provider": adapter.provider, "results": run_suite(adapter)},
                     ensure_ascii=False, indent=2))
