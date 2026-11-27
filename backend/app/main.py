import os
import uuid
from pathlib import Path
from typing import Literal

import psycopg
from celery import Celery
from fastapi import FastAPI, File, Form, HTTPException, UploadFile

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "/data/uploads"))
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita")
MAX_BYTES = 10 * 1024 * 1024
celery = Celery(broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
                backend=os.getenv("REDIS_URL", "redis://redis:6379/0"))

app = FastAPI(title="JalurKita API", version="0.1.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/reports", status_code=202)
def buat_laporan(
    foto: UploadFile = File(...),
    lat: float = Form(..., ge=-90, le=90),
    lon: float = Form(..., ge=-180, le=180),
    sumber: Literal["warga", "dashcam", "streetview"] = Form("warga"),
):
    if foto.content_type not in ("image/jpeg", "image/png"):
        raise HTTPException(415, "Hanya JPEG/PNG")
    data = foto.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Maksimal 10 MB")
    report_id = str(uuid.uuid4())
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / f"{report_id}{Path(foto.filename or '').suffix or '.jpg'}"
    # ponytail: koneksi per request, ganti psycopg_pool bila throughput jadi masalah
    # tenant_id NULL sampai auth ada (T12)
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "INSERT INTO reports (id, sumber, geom) "
            "VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            (report_id, sumber, lon, lat),
        )
        conn.execute(
            "INSERT INTO images (report_id, storage_path) VALUES (%s, %s)",
            (report_id, str(path)),
        )
        path.write_bytes(data)  # dalam transaksi: gagal tulis → baris di-rollback
    job = celery.send_task("proses_laporan", args=[report_id, str(path)])
    return {"report_id": report_id, "job_id": job.id}


@app.get("/v1/jobs/{job_id}")
def status_job(job_id: str):
    res = celery.AsyncResult(job_id)
    return {"job_id": job_id, "status": res.status,
            "hasil": res.result if res.successful() else None}
