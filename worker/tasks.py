import io
import os
from functools import cache

import cv2
import numpy as np
import psycopg
from celery import Celery
from minio import Minio
from pipeline.cv import proses_gambar
from pipeline.scoring import PROFIL, Temuan, kategori, skor_ruas

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita"
)
RADIUS_RUAS_M = 15
LEBAR_MIN_M = 0.9  # Permen PUPR; < 0,6 m = pemblokir kursi roda
LEBAR_BLOKIR_M = 0.6

app = Celery(
    "jalurkita",
    broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://redis:6379/0"),
)


@cache
def s3() -> Minio:
    return Minio(
        os.getenv("S3_ENDPOINT", "minio:9000"),
        access_key=os.getenv("S3_ACCESS_KEY", "jalurkita"),
        secret_key=os.getenv("S3_SECRET_KEY", "jalurkita123"),
        secure=os.getenv("S3_SECURE", "false") == "true",
    )


def cocokkan_ruas(conn: psycopg.Connection, lon: float, lat: float) -> int | None:
    """Ruas terdekat dalam radius 15 m, atau None."""
    # ponytail: cast geography tidak memakai indeks GiST geometry; tambah indeks
    # ekspresi ((geom::geography)) lewat migrasi bila tabel segments besar
    row = conn.execute(
        "WITH p AS (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography g) "
        "SELECT s.id FROM segments s, p WHERE ST_DWithin(s.geom::geography, p.g, %(r)s) "
        "ORDER BY ST_Distance(s.geom::geography, p.g) LIMIT 1",
        {"lon": lon, "lat": lat, "r": RADIUS_RUAS_M},
    ).fetchone()
    return row[0] if row else None


def temuan_dari_hasil(hasil: dict, ukuran_img: tuple[int, int]) -> list[dict]:
    """Deteksi + temuan turunan `lebar_sempit` (hanya bila skala bukan estimasi)."""
    temuan = [
        {
            "kelas": d["kelas"],
            "bbox": list(d["bbox"]),
            "confidence": d["confidence"],
            "keparahan": 1,
        }
        for d in hasil["deteksi"]
    ]
    lebar = hasil["lebar_bebas_m"]
    if not hasil["estimasi"] and lebar < LEBAR_MIN_M:
        h, w = ukuran_img
        temuan.append(
            {
                "kelas": "lebar_sempit",
                "bbox": [0, 0, w, h],
                "confidence": 1.0,
                "keparahan": 3 if lebar < LEBAR_BLOKIR_M else 2,
            }
        )
    return temuan


def hitung_ulang_skor(conn: psycopg.Connection, segment_id: int) -> None:
    (panjang,) = conn.execute(
        "SELECT panjang_m FROM segments WHERE id = %s", (segment_id,)
    ).fetchone()
    # ponytail: semua temuan ruas dijumlah tanpa dedup / peluruhan waktu; foto berulang
    # atas halangan yang sama menumpuk penalti. Tambah dedup saat tiket (T14) ada.
    # guiding_block dilewati: model belum membedakan utuh vs rusak, jadi ubin utuh
    # akan dihukum. Masukkan lagi setelah kelas dipisah.
    temuan = [
        Temuan(k, s, c)
        for k, s, c in conn.execute(
            "SELECT kelas, keparahan, confidence FROM findings WHERE segment_id = %s AND kelas <> 'guiding_block'",
            (segment_id,),
        )
    ]
    for profil in PROFIL:
        skor = skor_ruas(temuan, panjang, profil)
        conn.execute(
            "INSERT INTO segment_scores (segment_id, profil, skor, kategori) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (segment_id, profil) DO UPDATE "
            "SET skor = EXCLUDED.skor, kategori = EXCLUDED.kategori, dihitung_pada = now()",
            (segment_id, profil, skor, kategori(skor)),
        )


def _status(report_id: str, status: str) -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "UPDATE reports SET status = %s WHERE id = %s", (status, report_id)
        )


@app.task(name="proses_laporan")
def proses_laporan(report_id: str, storage_path: str) -> dict:
    bucket, key = storage_path.removeprefix("s3://").split("/", 1)
    _status(report_id, "processing")
    try:
        resp = s3().get_object(bucket, key)
        try:
            data = resp.read()
        finally:
            resp.close()
            resp.release_conn()
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"gambar tidak terbaca: {storage_path}")
        anon, hasil = proses_gambar(img)
        del img, data
        ok, buf = cv2.imencode(
            ".jpg", anon, [cv2.IMWRITE_JPEG_QUALITY, 90]
        )  # encode ulang: EXIF hilang
        anon_key = f"anon/{report_id}.jpg"
        if not ok:
            raise ValueError("gagal encode gambar teranonimisasi")
        s3().put_object(
            bucket,
            anon_key,
            io.BytesIO(buf.tobytes()),
            len(buf),
            content_type="image/jpeg",
        )
        with psycopg.connect(DATABASE_URL) as conn:
            image_id, lon, lat = conn.execute(
                "UPDATE images i SET storage_path = %s, blurred = true FROM reports r "
                "WHERE i.report_id = r.id AND r.id = %s RETURNING i.id, ST_X(r.geom), ST_Y(r.geom)",
                (f"s3://{bucket}/{anon_key}", report_id),
            ).fetchone()
            segment_id = cocokkan_ruas(conn, lon, lat)
            temuan = temuan_dari_hasil(hasil, anon.shape[:2])
            for t in temuan:
                conn.execute(
                    "INSERT INTO findings (image_id, segment_id, kelas, bbox, confidence, keparahan, lebar_bebas_m, geom) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                    (
                        image_id,
                        segment_id,
                        t["kelas"],
                        t["bbox"],
                        t["confidence"],
                        t["keparahan"],
                        hasil["lebar_bebas_m"],
                        lon,
                        lat,
                    ),
                )
            if segment_id is not None:  # tanpa temuan pun ruas dianggap sudah diaudit
                hitung_ulang_skor(conn, segment_id)
            conn.execute(
                "UPDATE reports SET status = 'done', segment_id = %s WHERE id = %s",
                (segment_id, report_id),
            )
    except Exception:
        _status(report_id, "failed")
        raise
    finally:
        s3().remove_object(
            bucket, key
        )  # gambar asli tidak pernah tersisa, sukses maupun gagal
    return {
        "report_id": report_id,
        "segment_id": segment_id,
        "jumlah_temuan": len(temuan),
        **hasil,
    }
