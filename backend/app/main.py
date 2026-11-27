import io
import os
import uuid
from functools import cache
from typing import Literal

import psycopg
from celery import Celery
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from minio import Minio

S3_BUCKET = os.getenv("S3_BUCKET", "jalurkita-foto")
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita"
)
MAX_BYTES = 10 * 1024 * 1024
celery = Celery(
    broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://redis:6379/0"),
)


@cache
def s3() -> Minio:
    """Klien MinIO; bucket privat dibuat bila belum ada (tanpa policy publik)."""
    client = Minio(
        os.getenv("S3_ENDPOINT", "minio:9000"),
        access_key=os.getenv("S3_ACCESS_KEY", "jalurkita"),
        secret_key=os.getenv("S3_SECRET_KEY", "jalurkita123"),
        secure=os.getenv("S3_SECURE", "false") == "true",
    )
    if not client.bucket_exists(S3_BUCKET):
        client.make_bucket(S3_BUCKET)
    return client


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
    # objek mentah hanya hidup sampai worker selesai anonimisasi lalu dihapus (T03)
    key = f"mentah/{report_id}"
    path = f"s3://{S3_BUCKET}/{key}"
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
            (report_id, path),
        )
        # dalam transaksi: gagal unggah → baris di-rollback
        s3().put_object(
            S3_BUCKET, key, io.BytesIO(data), len(data), content_type=foto.content_type
        )
    job = celery.send_task("proses_laporan", args=[report_id, path])
    return {"report_id": report_id, "job_id": job.id}


@app.get("/v1/jobs/{job_id}")
def status_job(job_id: str):
    res = celery.AsyncResult(job_id)
    return {
        "job_id": job_id,
        "status": res.status,
        "hasil": res.result if res.successful() else None,
    }


Profil = Literal["kursi_roda", "tunanetra", "lansia"]
BATAS_BARIS = 2000


def parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    """'lon_min,lat_min,lon_max,lat_max' → tuple; 422 bila salah."""
    try:
        x1, y1, x2, y2 = (float(v) for v in bbox.split(","))
    except ValueError:
        raise HTTPException(422, "bbox harus lon_min,lat_min,lon_max,lat_max")
    if not (-180 <= x1 < x2 <= 180 and -90 <= y1 < y2 <= 90):
        raise HTTPException(422, "bbox di luar rentang atau terbalik")
    return x1, y1, x2, y2


# ponytail: endpoint baca belum difilter tenant_id karena auth belum ada (T12);
# tambahkan `AND r.tenant_id = %(tenant)s` saat token tersedia
@app.get("/v1/findings")
def daftar_temuan(bbox: str, kelas: str | None = None):
    x1, y1, x2, y2 = parse_bbox(bbox)
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT id, kelas, confidence, keparahan, lebar_bebas_m, segment_id, terverifikasi, "
            "ST_X(geom), ST_Y(geom), created_at FROM findings "
            "WHERE geom && ST_MakeEnvelope(%(x1)s, %(y1)s, %(x2)s, %(y2)s, 4326) "
            "AND (%(kelas)s::text IS NULL OR kelas = %(kelas)s) "
            "ORDER BY created_at DESC LIMIT %(n)s",
            {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "kelas": kelas, "n": BATAS_BARIS},
        ).fetchall()
    kolom = (
        "id",
        "kelas",
        "confidence",
        "keparahan",
        "lebar_bebas_m",
        "segment_id",
        "terverifikasi",
        "lon",
        "lat",
        "created_at",
    )
    return [dict(zip(kolom, r)) for r in rows]


@app.get("/v1/segments")
def daftar_ruas(bbox: str, profil: Profil = "kursi_roda"):
    """GeoJSON ruas dalam bbox + skor profil (null = belum diaudit). Pengganti sementara vector tile."""
    x1, y1, x2, y2 = parse_bbox(bbox)
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT s.id, s.kota, s.panjang_m, sc.skor, sc.kategori, ST_AsGeoJSON(s.geom)::json "
            "FROM segments s LEFT JOIN segment_scores sc ON sc.segment_id = s.id AND sc.profil = %(p)s "
            "WHERE s.geom && ST_MakeEnvelope(%(x1)s, %(y1)s, %(x2)s, %(y2)s, 4326) LIMIT %(n)s",
            {"p": profil, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "n": BATAS_BARIS},
        ).fetchall()
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": sid,
                "geometry": geom,
                "properties": {
                    "id": sid,
                    "kota": kota,
                    "panjang_m": panjang,
                    "skor": skor,
                    "kategori": kat,
                },
            }
            for sid, kota, panjang, skor, kat, geom in rows
        ],
    }


@app.get("/v1/segments/{segment_id}/score")
def skor_ruas(segment_id: int, profil: Profil | None = None):
    with psycopg.connect(DATABASE_URL) as conn:
        seg = conn.execute(
            "SELECT kota, panjang_m FROM segments WHERE id = %s", (segment_id,)
        ).fetchone()
        if not seg:
            raise HTTPException(404, "Ruas tidak ditemukan")
        rows = conn.execute(
            "SELECT profil, skor, kategori, dihitung_pada FROM segment_scores "
            "WHERE segment_id = %(id)s AND (%(p)s::text IS NULL OR profil = %(p)s) ORDER BY profil",
            {"id": segment_id, "p": profil},
        ).fetchall()
        temuan = conn.execute(
            "SELECT kelas, count(*) FROM findings WHERE segment_id = %s GROUP BY kelas ORDER BY 2 DESC",
            (segment_id,),
        ).fetchall()
    return {
        "segment_id": segment_id,
        "kota": seg[0],
        "panjang_m": seg[1],
        "skor": [
            dict(zip(("profil", "skor", "kategori", "dihitung_pada"), r)) for r in rows
        ],
        "temuan": [{"kelas": k, "jumlah": n} for k, n in temuan],
    }
