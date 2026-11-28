import io
import logging
import os
import time
import uuid
from functools import cache
from typing import Literal

import psycopg
from celery import Celery
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from PIL import Image, ImageOps, UnidentifiedImageError
from psycopg import sql
from minio.error import S3Error
from minio import Minio
from psycopg.rows import dict_row

from app import auth, dss, pantau
from app.auth import ADMIN_KE_ATAS, PERAN, RELAWAN_KE_ATAS, Saya, audit, butuh_peran, pengguna_opsional, wajib_login

S3_BUCKET = os.getenv("S3_BUCKET", "jalurkita-foto")
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita"
)
MAX_BYTES = 10 * 1024 * 1024
# sama dengan worker/tasks.py KONDISI_PELAPOR
KONDISI_PELAPOR = {"motor_parkir", "pkl", "lubang_rusak", "lebar_sempit", "sampah", "konstruksi", "guiding_block",
                   "curb_ramp", "curb_tinggi", "curb_ramp_tidak_ada", "trotoar_terputus", "penghalang_permanen"}
# Duplikat: laporan lain dalam radius & selang waktu ini dianggap kejadian yang sama
DUPLIKAT_RADIUS_M = 15
DUPLIKAT_MENIT = 30
PESAN_DUPLIKAT = (
    "Laporan serupa telah dikirim sebelumnya. Terima kasih, laporan Anda akan digunakan "
    "untuk memperkuat validasi laporan yang sudah ada."
)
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


pantau.pasang_log("api")
log = logging.getLogger("jalurkita.api")
app = FastAPI(title="JalurKita API", version="0.3.0",
              description="API JalurKita. Dokumentasi lengkap: docs/api.md; skema interaktif: /docs.")
app.include_router(auth.router)
app.include_router(dss.router)
app.middleware("http")(auth.pasang_identitas)
# Browser memanggil API lewat rewrite Next (same-origin); CORS hanya untuk origin yang didaftarkan.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def jejak_request(request: Request, call_next):
    """Request id + log akses JSON + tangkap galat 500 (dicatat untuk monitoring, detail tidak bocor)."""
    rid = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex[:16]
    pantau.request_id.set(rid)
    t0 = time.monotonic()
    try:
        resp = await call_next(request)
    except Exception:
        log.exception("server_error", extra={"metode": request.method, "path": request.url.path})
        pantau.catat(DATABASE_URL, "server_error", f"{request.method} {request.url.path}")
        resp = JSONResponse({"detail": "Terjadi galat di server", "request_id": rid}, status_code=500)
    resp.headers["X-Request-ID"] = rid
    if request.url.path != "/health":
        log.info("akses", extra={"metode": request.method, "path": request.url.path, "status": resp.status_code,
                                 "ms": round((time.monotonic() - t0) * 1000)})
    return resp


@app.middleware("http")
async def header_keamanan(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    resp.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    if auth.COOKIE_SECURE:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/reports", status_code=202)
def buat_laporan(
    request: Request,
    foto: UploadFile = File(...),
    lat: float = Form(..., ge=-90, le=90),
    lon: float = Form(..., ge=-180, le=180),
    sumber: Literal["warga", "dashcam", "streetview"] = Form("warga"),
    road_name: str | None = Form(None, max_length=120),
    # kondisi yang ditandai pelapor; dinilai dengan confidence rendah sampai diverifikasi
    kondisi: list[str] = Form([]),
    # identitas pelapor HANYA dari JWT; tanpa token = laporan warga anonim
    saya: Saya | None = Depends(pengguna_opsional),
):
    if set(kondisi) - KONDISI_PELAPOR:
        raise HTTPException(422, "Kondisi tidak dikenal")
    road_name = (road_name or "").strip() or None
    data = foto.file.read(MAX_BYTES + 1)
    validasi_foto(foto, data, MAX_BYTES)
    user_id = saya.id if saya else None
    hash_foto = phash(data)
    report_id = str(uuid.uuid4())
    # objek mentah hanya hidup sampai worker selesai anonimisasi lalu dihapus (T03)
    key = f"mentah/{report_id}"
    path = f"s3://{S3_BUCKET}/{key}"
    # ponytail: koneksi per request, ganti psycopg_pool bila throughput jadi masalah
    with psycopg.connect(DATABASE_URL) as conn:
        if lama := laporan_serupa(conn, lon, lat, hash_foto, road_name):
            # duplikat: foto tidak disimpan sama sekali, cukup dicatat sebagai konfirmasi warga
            # laporan ulang milik sendiri tidak menambah validasi; dari warga lain dicatat sekali per orang
            conn.execute(
                "INSERT INTO konfirmasi_laporan (report_id, user_id) SELECT %(r)s, %(u)s "
                "WHERE %(u)s::uuid IS NULL OR %(u)s::uuid IS DISTINCT FROM "
                "(SELECT user_id FROM reports WHERE id = %(r)s) ON CONFLICT DO NOTHING",
                {"r": lama, "u": user_id},
            )
            audit(conn, request, user_id, "laporan.duplikat", str(lama))
            return JSONResponse(
                status_code=409, content={"detail": PESAN_DUPLIKAT, "duplikat": True, "report_id": str(lama)}
            )
        conn.execute(
            "INSERT INTO reports (id, sumber, user_id, road_name, phash, geom) "
            "VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            (report_id, sumber, user_id, road_name, hash_foto, lon, lat),
        )
        audit(conn, request, user_id, "laporan.unggah", report_id)
        conn.execute(
            "INSERT INTO images (report_id, storage_path) VALUES (%s, %s)",
            (report_id, path),
        )
        # dalam transaksi: gagal unggah → baris di-rollback
        s3().put_object(
            S3_BUCKET, key, io.BytesIO(data), len(data), content_type=foto.content_type
        )
    try:
        job = celery.send_task("proses_laporan", args=[report_id, path, kondisi])
    except Exception:  # noqa: BLE001 - antrean (Redis) mati: jangan tinggalkan laporan "queued" selamanya
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute("UPDATE reports SET status = 'failed' WHERE id = %s", (report_id,))
        s3().remove_object(S3_BUCKET, key)
        raise HTTPException(503, "Antrean analisis sedang tidak tersedia, coba lagi sebentar lagi") from None
    dss.kosongkan_cache()
    return {"report_id": report_id, "job_id": job.id}


EKSTENSI = {"JPEG": (".jpg", ".jpeg"), "PNG": (".png",)}
MAKS_PIKSEL = 40_000_000  # tolak "decompression bomb"
Image.MAX_IMAGE_PIXELS = MAKS_PIKSEL


def validasi_foto(foto: UploadFile, data: bytes, maks: int) -> str:
    """Ukuran, ekstensi, MIME, dan isi file (magic bytes lewat Pillow) harus sama-sama JPEG/PNG."""
    def tolak(kode: int, pesan: str):
        pantau.catat(DATABASE_URL, "upload_gagal", pesan, ukuran=len(data), mime=foto.content_type)
        raise HTTPException(kode, pesan)

    if len(data) > maks:
        tolak(413, f"Maksimal {maks // (1024 * 1024)} MB")
    if not data:
        tolak(422, "File kosong")
    if foto.content_type not in ("image/jpeg", "image/png"):
        tolak(415, "Hanya JPEG/PNG")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        tolak(415, "File bukan gambar JPEG/PNG yang valid")
    nama = (foto.filename or "").lower()
    if fmt not in EKSTENSI or ("." in nama and not nama.endswith(EKSTENSI[fmt])):
        tolak(415, "Ekstensi file tidak cocok dengan isinya")
    return fmt


DUPLIKAT_HASH_MAKS = 6  # jarak Hamming dHash 64-bit; foto sama/serupa ≈ 0–6
DUPLIKAT_HASH_RADIUS_M = 100
DUPLIKAT_HASH_HARI = 7


def phash(data: bytes) -> int | None:
    """dHash 64-bit dari foto asli di memori (tidak bisa dibalik menjadi gambar)."""
    try:
        px = list(Image.open(io.BytesIO(data)).convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    except (UnidentifiedImageError, OSError):
        return None
    bit = 0
    for y in range(8):
        for x in range(8):
            bit = (bit << 1) | (px[y * 9 + x + 1] > px[y * 9 + x])
    return bit - (1 << 64) if bit >= 1 << 63 else bit  # BIGINT bertanda


def laporan_serupa(conn: psycopg.Connection, lon: float, lat: float, hash_foto: int | None = None, road_name: str | None = None) -> uuid.UUID | None:
    """Duplikat bila (≤ 15 m & < 30 menit & jalan sama) atau (foto mirip & ≤ 100 m & < 7 hari)."""
    # Tambahkan pengecekan road_name: hanya duplikat jika jalan juga sama
    row = conn.execute(
        "WITH t AS (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography g) "
        "SELECT r.id FROM reports r, t WHERE r.status NOT IN ('failed', 'ditolak') AND r.road_name IS NOT DISTINCT FROM %(rn)s AND ("
        " (r.created_at > now() - make_interval(mins => %(m)s) AND ST_DWithin(r.geom::geography, t.g, %(r)s))"
        " OR (%(h)s::bigint IS NOT NULL AND r.phash IS NOT NULL"
        "     AND bit_count((r.phash # %(h)s::bigint)::bit(64)) <= %(hmax)s"
        "     AND r.created_at > now() - make_interval(days => %(hari)s)"
        "     AND ST_DWithin(r.geom::geography, t.g, %(hr)s))"
        ") ORDER BY r.created_at DESC LIMIT 1",
        {"m": DUPLIKAT_MENIT, "lon": lon, "lat": lat, "r": DUPLIKAT_RADIUS_M, "h": hash_foto,
         "hmax": DUPLIKAT_HASH_MAKS, "hari": DUPLIKAT_HASH_HARI, "hr": DUPLIKAT_HASH_RADIUS_M, "rn": road_name or ""},
    ).fetchone()
    return row[0] if row else None


@app.get("/v1/jobs/{job_id}")
def status_job(job_id: str):
    res = celery.AsyncResult(job_id)
    return {
        "job_id": job_id,
        "status": res.status,
        "hasil": res.result if res.successful() else None,
    }


Profil = Literal["umum", "kursi_roda", "tunanetra", "lansia"]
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
def daftar_ruas(bbox: str, profil: Profil = "umum", semua: bool = False):
    """GeoJSON ruas dalam bbox + skor profil. Default hanya ruas yang sudah diaudit; `semua=true`
    ikut mengirim ruas tanpa skor (null). Pengganti sementara vector tile."""
    x1, y1, x2, y2 = parse_bbox(bbox)
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT s.id, s.kota, s.nama, s.panjang_m, sc.skor, sc.kategori, ST_AsGeoJSON(s.geom)::json "
            "FROM segments s LEFT JOIN segment_scores sc ON sc.segment_id = s.id AND sc.profil = %(p)s "
            "WHERE s.geom && ST_MakeEnvelope(%(x1)s, %(y1)s, %(x2)s, %(y2)s, 4326) "
            "AND (%(semua)s OR sc.skor IS NOT NULL) LIMIT %(n)s",
            {"p": profil, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "n": BATAS_BARIS, "semua": semua},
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
                    "nama": nama,
                    "panjang_m": panjang,
                    "skor": skor,
                    "kategori": kat,
                },
            }
            for sid, kota, nama, panjang, skor, kat, geom in rows
        ],
    }


@app.get("/v1/segments/{segment_id}/score")
def skor_ruas(segment_id: int, profil: Profil | None = None):
    with psycopg.connect(DATABASE_URL) as conn:
        seg = conn.execute(
            "SELECT kota, panjang_m, nama FROM segments WHERE id = %s", (segment_id,)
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
        "nama": seg[2],
        "skor": [
            dict(zip(("profil", "skor", "kategori", "dihitung_pada"), r)) for r in rows
        ],
        "temuan": [{"kelas": k, "jumlah": n} for k, n in temuan],
    }


ZONA = "Asia/Jakarta"


# Baris laporan + pelapor. Nama/avatar/id disembunyikan bila pengguna memilih anonim.
LAPORAN_SQL = (
    "SELECT r.id, r.sumber, r.status, r.created_at, ST_X(r.geom) AS lon, ST_Y(r.geom) AS lat, "
    "r.segment_id, COALESCE(r.road_name, s.nama) AS nama, s.kota, r.accessibility_score, "
    "r.ai_summary, r.skor_profil, r.penilaian, r.alasan, r.lebar_bebas_m, r.lebar_estimasi, "
    "i.blurred AS ada_foto, i.atribusi, "
    "(SELECT count(*) FROM konfirmasi_laporan k WHERE k.report_id = r.id) AS konfirmasi, "
    "COALESCE((SELECT array_agg(DISTINCT f.kelas) FROM findings f WHERE f.image_id = i.id), '{}') AS kelas, "
    "CASE WHEN u.show_name THEN u.id END AS reporter_id, "
    "CASE WHEN u.show_name THEN u.full_name END AS reporter_name, "
    "CASE WHEN u.show_name AND u.show_avatar THEN u.avatar_url END AS reporter_avatar, "
    "u.badge AS reporter_badge, u.total_points AS reporter_points "
    "FROM reports r JOIN images i ON i.report_id = r.id "
    "LEFT JOIN segments s ON s.id = r.segment_id "
    "LEFT JOIN users u ON u.id = r.user_id "
)


def _daftar_laporan(limit: int, user_id: uuid.UUID | None = None, bbox: str | None = None) -> list[dict]:
    """Publik: tanpa laporan gagal/ditolak. Riwayat sendiri (user_id): laporan ditolak tetap tampil."""
    x1, y1, x2, y2 = parse_bbox(bbox) if bbox else (None,) * 4
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            LAPORAN_SQL + "WHERE r.status <> 'failed' AND (%(u)s::uuid IS NULL OR r.user_id = %(u)s) "
            "AND (r.status <> 'ditolak' OR %(u)s::uuid IS NOT NULL) "
            "AND (%(x1)s::float IS NULL OR r.geom && ST_MakeEnvelope(%(x1)s, %(y1)s, %(x2)s, %(y2)s, 4326)) "
            "ORDER BY r.created_at DESC LIMIT %(n)s",
            {"u": user_id, "n": limit, "x1": x1, "y1": y1, "x2": x2, "y2": y2},
        ).fetchall()


@app.get("/v1/reports")
def laporan_terbaru(limit: int = Query(12, ge=1, le=500), bbox: str | None = None):
    """Laporan terbaru publik (gagal disembunyikan); `bbox` = titik di peta. Riwayat sendiri: /v1/me/reports."""
    return _daftar_laporan(limit, bbox=bbox)


@app.get("/v1/reports/{report_id}")
def detail_laporan(report_id: uuid.UUID, saya: Saya | None = Depends(pengguna_opsional)):
    """Satu laporan + temuan + skor ruas; hak aksi dihitung dari JWT yang membuka."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        lap = conn.execute(LAPORAN_SQL + "WHERE r.id = %s", (report_id,)).fetchone()
        if not lap:
            raise HTTPException(404, "Laporan tidak ditemukan")
        lap["temuan"] = conn.execute(
            "SELECT f.kelas, f.keparahan, f.confidence, f.terverifikasi, f.sumber, f.bbox, f.alasan FROM findings f "
            "JOIN images i ON i.id = f.image_id WHERE i.report_id = %s ORDER BY f.confidence DESC",
            (report_id,),
        ).fetchall()
        lap.update(conn.execute(
            "SELECT r.rincian_skor, r.penjelasan, r.model_ai, r.tindak_lanjut_pada, r.tindak_lanjut_catatan "
            "FROM reports r WHERE r.id = %s", (report_id,)
        ).fetchone())
        lap["skor_ruas"] = conn.execute(
            "SELECT profil, skor, kategori FROM segment_scores WHERE segment_id = %s ORDER BY profil",
            (lap["segment_id"],),
        ).fetchall()
        (pemilik,) = conn.execute("SELECT user_id FROM reports WHERE id = %s", (report_id,)).fetchone().values()
        if lap["status"] == "ditolak" and not (saya and (pemilik == saya.id or saya.role in ADMIN_KE_ATAS)):
            raise HTTPException(404, "Laporan tidak ditemukan")
        lap["milik_saya"] = bool(saya and pemilik == saya.id)
        lap["bisa_hapus"] = bool(saya and (pemilik == saya.id or saya.role in ADMIN_KE_ATAS))
        # relawan tidak memverifikasi laporannya sendiri
        lap["bisa_verifikasi"] = bool(
            saya and saya.role in RELAWAN_KE_ATAS and lap["status"] == "verifikasi" and pemilik != saya.id
        )
    return lap


@app.delete("/v1/reports/{report_id}", status_code=204)
def hapus_laporan(report_id: uuid.UUID, request: Request, saya: Saya = Depends(wajib_login)):
    """Hapus laporan (pemilik, atau admin untuk moderasi): foto, temuan, lalu skor ruas & poin dihitung ulang."""
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT r.segment_id, i.storage_path, r.user_id FROM reports r JOIN images i ON i.report_id = r.id "
            "WHERE r.id = %s AND (r.user_id = %s OR %s)",
            (report_id, saya.id, saya.role in ADMIN_KE_ATAS),
        ).fetchone()
        if not row:
            # sama untuk "tidak ada" dan "bukan milikmu" agar id laporan orang lain tidak bisa ditebak
            raise HTTPException(404, "Laporan tidak ditemukan atau bukan milikmu")
        segment_id, path, user_id = row
        conn.execute("DELETE FROM reports WHERE id = %s", (report_id,))  # images & findings ikut (CASCADE)
        if segment_id:
            conn.execute("SELECT hitung_skor_ruas(%s)", (segment_id,))
        if user_id:
            conn.execute("SELECT hitung_poin_pengguna(%s)", (user_id,))
        audit(conn, request, saya.id, "laporan.hapus", str(report_id), pemilik=str(user_id) if user_id else None)
        # foto dihapus terakhir: bila DB gagal, transaksi batal dan foto tetap ada
        bucket, key = path.removeprefix("s3://").split("/", 1)
        s3().remove_object(bucket, key)
    return Response(status_code=204)


@app.get("/v1/reports/{report_id}/foto")
def foto_laporan(report_id: uuid.UUID, ukuran: Literal["penuh", "kecil"] = "penuh"):
    """Foto teranonimisasi saja; foto mentah tidak pernah dilayani. `kecil` = thumbnail 480 px untuk kartu."""
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT storage_path FROM images WHERE report_id = %s AND blurred",
            (report_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Foto tidak tersedia")
    bucket, key = row[0].removeprefix("s3://").split("/", 1)
    if ukuran == "kecil":
        try:
            data = _baca(bucket, f"thumb/{report_id}.jpg")
        except S3Error:
            data = _buat_thumbnail(bucket, key, report_id)  # laporan lama: dibuat sekali, lalu disimpan
    else:
        data = _baca(bucket, key)
    return Response(
        data,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


def _baca(bucket: str, key: str) -> bytes:
    resp = s3().get_object(bucket, key)
    try:
        return resp.read()
    finally:
        resp.close()
        resp.release_conn()


def _buat_thumbnail(bucket: str, key: str, report_id: uuid.UUID) -> bytes:
    asli = _baca(bucket, key)
    try:
        img = Image.open(io.BytesIO(asli)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        return asli
    img.thumbnail((480, 480))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    s3().put_object(bucket, f"thumb/{report_id}.jpg", io.BytesIO(buf.getvalue()), buf.tell(), content_type="image/jpeg")
    return buf.getvalue()


def _laporan_sorotan(conn: psycopg.Connection, terbaik: bool, sejak: str | None) -> dict | None:
    """Laporan selesai dengan skor tertinggi/terendah sejak interval `sejak` (None = kapan pun)."""
    return conn.execute(
        LAPORAN_SQL + "WHERE r.status = 'done' AND r.accessibility_score IS NOT NULL AND i.blurred "
        "AND (%(sejak)s::interval IS NULL OR r.created_at >= now() - %(sejak)s::interval) "
        "ORDER BY r.accessibility_score * %(arah)s DESC, r.created_at DESC LIMIT 1",
        {"sejak": sejak, "arah": 1 if terbaik else -1},
    ).fetchone()


@app.get("/v1/stats")
def statistik(profil: Profil = "kursi_roda"):
    """Ringkasan untuk beranda (cache TTL singkat; dikosongkan saat ada laporan baru)."""
    return dss.cache(f"stats:{profil}", lambda: _statistik(profil))


def _statistik(profil: str) -> dict:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        ringkas = conn.execute(
            "SELECT count(*) AS total, "
            "count(*) FILTER (WHERE (created_at AT TIME ZONE %(z)s)::date = (now() AT TIME ZONE %(z)s)::date) "
            "AS hari_ini, count(*) FILTER (WHERE status = 'done') AS selesai, "
            "count(*) FILTER (WHERE status = 'verifikasi') AS verifikasi, "
            "count(*) FILTER (WHERE status = 'failed') AS gagal FROM reports",
            {"z": ZONA},
        ).fetchone()
        skor = conn.execute(
            "SELECT count(*) AS ruas_diaudit, round(avg(skor)::numeric, 1)::float AS rata_skor, "
            "count(*) FILTER (WHERE kategori = 'aman') AS aman, "
            "count(*) FILTER (WHERE kategori = 'perhatian') AS perhatian, "
            "count(*) FILTER (WHERE kategori = 'sulit') AS sulit, "
            "count(*) FILTER (WHERE kategori = 'tidak_layak') AS tidak_layak "
            "FROM segment_scores WHERE profil = %s",
            (profil,),
        ).fetchone()
        harian = conn.execute(
            "SELECT d::date AS tanggal, count(r.id) AS jumlah "
            "FROM generate_series((now() AT TIME ZONE %(z)s)::date - 6, (now() AT TIME ZONE %(z)s)::date, "
            "'1 day') d LEFT JOIN reports r ON (r.created_at AT TIME ZONE %(z)s)::date = d::date "
            "GROUP BY d ORDER BY d",
            {"z": ZONA},
        ).fetchall()
        terburuk = conn.execute(
            "SELECT sc.segment_id, s.nama, s.kota, sc.skor, sc.kategori, "
            "(SELECT count(*) FROM reports r WHERE r.segment_id = s.id) AS laporan "
            "FROM segment_scores sc JOIN segments s ON s.id = sc.segment_id "
            "WHERE sc.profil = %s ORDER BY sc.skor ASC, laporan DESC LIMIT 8",
            (profil,),
        ).fetchall()
        # sorotan: 24 jam terakhir; bila kosong, sepanjang waktu
        sejak = "24 hours"
        terbaik = _laporan_sorotan(conn, True, sejak)
        if not terbaik:
            sejak = None
            terbaik = _laporan_sorotan(conn, True, sejak)
        terburuk_1 = _laporan_sorotan(conn, False, sejak)
    if terbaik and terburuk_1 and terbaik["id"] == terburuk_1["id"]:
        terburuk_1 = None  # hanya satu laporan
    return {
        **ringkas,
        **skor,
        "harian": harian,
        "terburuk": terburuk,
        "sorotan": {
            "hari_ini": sejak is not None,
            "terbaik": terbaik,
            "terburuk": terburuk_1,
        },
    }


# ---------- pengguna ----------
# Profil sendiri hanya lewat /v1/me (identitas dari JWT). /v1/users/{id} = versi publik.

PENGGUNA_SQL = (
    "SELECT id, full_name, username, bio, avatar_url, role, total_reports, total_points, badge, show_name, "
    "show_avatar, notif_status, notif_mingguan, created_at, "
    "rank() OVER (ORDER BY total_points DESC, total_reports DESC) AS peringkat "
    "FROM users WHERE full_name IS NOT NULL "
)
PRIVAT = ("notif_status", "notif_mingguan", "role")


def _publik(u: dict) -> dict:
    """Versi yang boleh dilihat orang lain: hormati pilihan anonim, tanpa preferensi & peran."""
    u = {k: v for k, v in u.items() if k not in PRIVAT}
    if not u["show_name"]:
        u.update(full_name=None, username=None, bio=None, avatar_url=None)
    elif not u["show_avatar"]:
        u["avatar_url"] = None
    return u


@app.get("/v1/users/leaderboard")
def papan_peringkat(limit: int = Query(20, ge=1, le=100)):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        rows = conn.execute(PENGGUNA_SQL + "ORDER BY peringkat, created_at LIMIT %s", (limit,)).fetchall()
    # id disembunyikan untuk pengguna anonim agar tidak bisa ditelusuri ke profilnya
    return [{**_publik(u), "id": u["id"] if u["show_name"] else None} for u in rows]


def _profil(user_id: uuid.UUID) -> dict:
    """Profil lengkap + statistik (untuk pemiliknya sendiri)."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        u = conn.execute(
            "SELECT p.*, u.email FROM (" + PENGGUNA_SQL.replace("WHERE full_name IS NOT NULL ", "") + ") p "
            "JOIN users u ON u.id = p.id WHERE p.id = %s",
            (user_id,),
        ).fetchone()
        if not u:
            raise HTTPException(404, "Pengguna tidak ditemukan")
        u.update(conn.execute(
            "SELECT count(DISTINCT segment_id) AS ruas_dilaporkan, "
            "count(*) FILTER (WHERE created_at >= date_trunc('month', now() AT TIME ZONE %(z)s) "
            "                 AT TIME ZONE %(z)s) AS laporan_bulan_ini, "
            "count(*) FILTER (WHERE status = 'verifikasi') AS menunggu_verifikasi "
            "FROM reports WHERE user_id = %(u)s AND status <> 'failed'",
            {"u": user_id, "z": ZONA},
        ).fetchone())
        # akurasi = temuan laporannya yang dibenarkan relawan / semua yang sudah ditinjau
        benar, ditinjau = conn.execute(
            "SELECT count(*) FILTER (WHERE v.keputusan = 'benar') AS benar, count(*) AS ditinjau "
            "FROM verifications v "
            "JOIN findings f ON f.id = v.finding_id JOIN images i ON i.id = f.image_id "
            "JOIN reports r ON r.id = i.report_id WHERE r.user_id = %s",
            (user_id,),
        ).fetchone().values()
        u["akurasi"] = round(100 * benar / ditinjau) if ditinjau else None
        u["temuan_ditinjau"] = ditinjau
    return u


@app.get("/v1/me")
def saya_profil(saya: Saya = Depends(wajib_login)):
    return _profil(saya.id)


USERNAME = r"^[a-z0-9._]{3,20}$"


class UbahPengguna(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=80)
    username: str | None = Field(None, pattern=USERNAME)
    bio: str | None = Field(None, max_length=160)
    show_name: bool | None = None
    show_avatar: bool | None = None
    notif_status: bool | None = None
    notif_mingguan: bool | None = None


@app.patch("/v1/me")
def ubah_profil(body: UbahPengguna, request: Request, saya: Saya = Depends(wajib_login)):
    ubah = body.model_dump(exclude_unset=True)
    if "bio" in ubah:
        ubah["bio"] = (ubah["bio"] or "").strip() or None
    if not ubah:
        raise HTTPException(422, "Tidak ada yang diubah")
    kolom = sql.SQL(", ").join(sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder(k)) for k in ubah)
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute(sql.SQL("UPDATE users SET {} WHERE id = %(id)s").format(kolom), {**ubah, "id": saya.id})
            audit(conn, request, saya.id, "profil.ubah", kolom=sorted(ubah))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Username sudah dipakai") from None
    return _profil(saya.id)


MAX_AVATAR = 3 * 1024 * 1024


@app.post("/v1/me/avatar")
def unggah_avatar(request: Request, foto: UploadFile = File(...), saya: Saya = Depends(wajib_login)):
    """Foto profil: divalidasi & di-encode ulang (EXIF/GPS terbuang), dipotong persegi 256 px."""
    data = foto.file.read(MAX_AVATAR + 1)
    validasi_foto(foto, data, MAX_AVATAR)
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(415, "Foto harus JPEG atau PNG") from None
    img = ImageOps.fit(img, (256, 256))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    url = f"/api/v1/users/{saya.id}/avatar?v={int(time.time())}"  # ?v memecah cache browser
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("UPDATE users SET avatar_url = %s WHERE id = %s", (url, saya.id))
        s3().put_object(S3_BUCKET, f"avatar/{saya.id}.jpg", io.BytesIO(buf.getvalue()), buf.tell(),
                        content_type="image/jpeg")
        audit(conn, request, saya.id, "profil.avatar")
    return {"avatar_url": url}


@app.get("/v1/me/notifikasi")
def notifikasi_saya(limit: int = Query(30, ge=1, le=100), saya: Saya = Depends(wajib_login)):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        items = conn.execute(
            "SELECT id, jenis, judul, isi, report_id, dibaca, dibuat FROM notifikasi WHERE user_id = %s "
            "ORDER BY dibuat DESC LIMIT %s", (saya.id, limit)).fetchall()
        (belum,) = conn.execute("SELECT count(*) AS n FROM notifikasi WHERE user_id = %s AND NOT dibaca",
                                (saya.id,)).fetchone().values()
    return {"belum_dibaca": belum, "items": items}


class BacaNotif(BaseModel):
    ids: list[int] | None = Field(None, max_length=100)  # None = tandai semua


@app.post("/v1/me/notifikasi/baca", status_code=204)
def baca_notifikasi(body: BacaNotif, saya: Saya = Depends(wajib_login)):
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("UPDATE notifikasi SET dibaca = true WHERE user_id = %s AND NOT dibaca "
                     "AND (%s::bigint[] IS NULL OR id = ANY(%s))", (saya.id, body.ids, body.ids))
    return Response(status_code=204)


@app.get("/v1/me/reports")
def laporan_saya(limit: int = Query(100, ge=1, le=500), saya: Saya = Depends(wajib_login)):
    return _daftar_laporan(limit, user_id=saya.id)


@app.get("/v1/users/{user_id}")
def profil_publik(user_id: uuid.UUID):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        u = conn.execute("SELECT * FROM (" + PENGGUNA_SQL + ") p WHERE id = %s", (user_id,)).fetchone()
    if not u or not u["show_name"]:
        raise HTTPException(404, "Pengguna tidak ditemukan")  # pengguna anonim tidak punya profil publik
    return _publik(u)


@app.get("/v1/users/{user_id}/avatar")
def avatar_pengguna(user_id: uuid.UUID):
    with psycopg.connect(DATABASE_URL) as conn:
        boleh = conn.execute("SELECT show_avatar FROM users WHERE id = %s", (user_id,)).fetchone()
    if not boleh or not boleh[0]:
        raise HTTPException(404, "Foto profil tidak tersedia")
    try:
        resp = s3().get_object(S3_BUCKET, f"avatar/{user_id}.jpg")
    except S3Error:
        raise HTTPException(404, "Foto profil tidak tersedia") from None
    try:
        return Response(resp.read(), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
    finally:
        resp.close()
        resp.release_conn()


# ---------- verifikasi relawan ----------


@app.get("/v1/verifikasi")
def antrean_verifikasi(limit: int = Query(50, ge=1, le=200), saya: Saya = Depends(butuh_peran(*RELAWAN_KE_ATAS))):
    """Laporan yang menunggu verifikasi, terlama dulu; laporan milik sendiri tidak ditampilkan."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            LAPORAN_SQL + "WHERE r.status = 'verifikasi' AND r.user_id IS DISTINCT FROM %s "
            "ORDER BY r.created_at LIMIT %s",
            (saya.id, limit),
        ).fetchall()


class Verifikasi(BaseModel):
    keputusan: Literal["setuju", "tolak"]
    # kondisi final menurut relawan (menggantikan tanda pelapor); kosong = pertahankan temuan yang ada
    kondisi: list[str] | None = None
    catatan: str | None = Field(None, max_length=300)


@app.post("/v1/reports/{report_id}/verifikasi")
def verifikasi_laporan(
    report_id: uuid.UUID, body: Verifikasi, request: Request, saya: Saya = Depends(butuh_peran(*RELAWAN_KE_ATAS))
):
    if body.kondisi and set(body.kondisi) - KONDISI_PELAPOR:
        raise HTTPException(422, "Kondisi tidak dikenal")
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute("SELECT user_id, status FROM reports WHERE id = %s", (report_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Laporan tidak ditemukan")
        if row[0] == saya.id:
            raise HTTPException(403, "Tidak bisa memverifikasi laporan sendiri")
        if row[1] != "verifikasi":
            raise HTTPException(409, "Laporan ini tidak sedang menunggu verifikasi")
        # catat keputusan per temuan (dipakai untuk "akurasi laporan" pelapor)
        conn.execute(
            "INSERT INTO verifications (finding_id, user_id, keputusan, label_koreksi) "
            "SELECT f.id, %s, %s, %s FROM findings f JOIN images i ON i.id = f.image_id WHERE i.report_id = %s",
            (saya.id, "benar" if body.keputusan == "setuju" else "salah", body.catatan, report_id),
        )
        audit(conn, request, saya.id, "laporan.verifikasi", str(report_id), keputusan=body.keputusan,
              kondisi=body.kondisi)
    # penilaian ulang (skor, penilaian, status, skor ruas, poin) dihitung worker yang memegang rumus skor
    try:
        hasil = celery.send_task(
            "verifikasi_laporan", args=[str(report_id), body.keputusan, body.kondisi]
        ).get(timeout=20)
    except Exception:  # noqa: BLE001 - worker mati/timeout
        raise HTTPException(503, "Verifikasi tercatat, tetapi penilaian ulang belum selesai. Coba muat ulang.") from None
    return hasil


# ---------- admin ----------


@app.get("/v1/admin/audit")
def log_audit(limit: int = Query(100, ge=1, le=500), saya: Saya = Depends(butuh_peran(*ADMIN_KE_ATAS))):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT a.id, a.aksi, a.target, a.ip, a.perangkat, a.detail, a.waktu, u.email "
            "FROM audit_log a LEFT JOIN users u ON u.id = a.user_id ORDER BY a.waktu DESC LIMIT %s",
            (limit,),
        ).fetchall()


@app.get("/v1/admin/users")
def daftar_pengguna(saya: Saya = Depends(butuh_peran(*ADMIN_KE_ATAS))):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT id, email, full_name, role, total_reports, created_at FROM users ORDER BY created_at"
        ).fetchall()


class UbahPeran(BaseModel):
    role: Literal[PERAN]  # type: ignore[valid-type]


@app.patch("/v1/admin/users/{user_id}/role")
def ubah_peran(user_id: uuid.UUID, body: UbahPeran, request: Request,
               saya: Saya = Depends(butuh_peran("super_admin"))):
    if user_id == saya.id:
        raise HTTPException(409, "Tidak bisa mengubah peran sendiri")
    with psycopg.connect(DATABASE_URL) as conn:
        if not conn.execute("UPDATE users SET role = %s WHERE id = %s", (body.role, user_id)).rowcount:
            raise HTTPException(404, "Pengguna tidak ditemukan")
        audit(conn, request, saya.id, "admin.ubah_peran", str(user_id), role=body.role)
    return {"id": user_id, "role": body.role}
