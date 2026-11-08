from fastapi import FastAPI, Form, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from prometheus_fastapi_instrumentator import Instrumentator

from compat import run_info, run_suite
from storage import ObjectNotFound, create_adapter

app = FastAPI(title="Hordozható fájlmegosztó")
store = create_adapter()
Instrumentator().instrument(app).expose(app)


@app.exception_handler(ObjectNotFound)
async def not_found(request, exc):
    return JSONResponse(status_code=404, content={"detail": f"nem található: {exc}"})


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/provider")
def provider():
    return {"provider": store.provider}


@app.get("/files")
def list_files(prefix: str = ""):
    return store.list(prefix)


@app.post("/files")
def upload(file: UploadFile, folder: str = Form(""), author: str = Form("")):
    key = f"{folder.strip('/')}/{file.filename}".lstrip("/")
    store.upload_file(key, file.file, metadata={"author": author} if author else None,
                      content_type=file.content_type)
    return {"key": key}


@app.get("/files/{key:path}/info")
def info(key: str):
    return store.head(key)


@app.get("/files/{key:path}/download")
def download(key: str):
    return RedirectResponse(store.presigned_url(key, expires_seconds=300))


@app.get("/files/{key:path}/versions")
def versions(key: str):
    return store.list_versions(key)


@app.post("/files/{key:path}/copy")
def copy(key: str, dst: str):
    store.copy(key, dst)
    return {"copied": key, "to": dst}


@app.delete("/files/{key:path}")
def delete(key: str):
    store.delete(key)
    return {"deleted": key}


@app.post("/compat/run")
def compat():
    return {"provider": store.provider, **run_info(), "results": run_suite(store)}
