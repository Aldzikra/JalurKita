import io
import os
from functools import cache

import cv2
import numpy as np
import psycopg
from celery import Celery
from minio import Minio
from pipeline.cv import proses_gambar
from pipeline.scoring import NAMA_KELAS, TANPA_PENALTI, Temuan, penilaian, skor_semua_profil
from psycopg.types.json import Jsonb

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
    """Skor ruas = rata-rata 5 laporan berskor terbaru (fungsi SQL, migrasi 003)."""
    conn.execute("SELECT hitung_skor_ruas(%s)", (segment_id,))


# Poin & lencana dihitung fungsi SQL hitung_poin_pengguna (migrasi 003): +10/laporan, +5/temuan.
# Kondisi yang boleh ditandai pelapor (label manual, diverifikasi relawan nanti).
KONDISI_PELAPOR = {"motor_parkir", "pkl", "lubang_rusak", "lebar_sempit", "sampah", "konstruksi", "guiding_block",
                   "curb_ramp", "curb_tinggi", "curb_ramp_tidak_ada", "trotoar_terputus", "penghalang_permanen"}
CONF_VERIFIKASI = 0.5  # deteksi AI di bawah ini masuk antrean verifikasi relawan (F-07)
CONF_PELAPOR = 0.6  # label pelapor dibobot lebih rendah daripada temuan terverifikasi
LABEL = NAMA_KELAS  # nama tampilan kelas, satu sumber di pipeline/scoring.py


def skor_laporan(temuan: list[dict]) -> dict[str, float]:
    """Skor foto per profil (lihat pipeline/scoring.py)."""
    return skor_semua_profil([Temuan(t["kelas"], t["keparahan"], t["confidence"]) for t in temuan])


def temuan_pelapor(kondisi: list[str], ukuran_img: tuple[int, int], sudah: set[str]) -> list[dict]:
    """Kondisi yang ditandai pelapor → temuan berkeyakinan rendah (tidak menggandakan deteksi model)."""
    h, w = ukuran_img
    return [
        {"kelas": k, "bbox": [0, 0, w, h], "confidence": CONF_PELAPOR, "keparahan": 2, "sumber": "pelapor"}
        for k in dict.fromkeys(kondisi)
        if k in KONDISI_PELAPOR and k not in sudah
    ]


def ringkasan(temuan: list[dict], lebar_m: float, estimasi: bool) -> str:
    """Ringkasan templat (tanpa LLM): halangan dulu, lalu fasilitas yang ada, lalu lebar bebas."""

    def daftar(kelas: list[str]) -> str:
        jumlah: dict[str, int] = {}
        for k in kelas:
            jumlah[k] = jumlah.get(k, 0) + 1
        bagian = [f"{n} {LABEL.get(k, k.replace('_', ' '))}" for k, n in jumlah.items()]
        return ", ".join(bagian[:-1]) + " dan " + bagian[-1] if len(bagian) > 1 else bagian[0]

    halangan = [t["kelas"] for t in temuan if t["kelas"] not in TANPA_PENALTI]
    fasilitas = [t["kelas"] for t in temuan if t["kelas"] in TANPA_PENALTI]
    teks = f"Terdeteksi {daftar(halangan)}." if halangan else "Tidak ada halangan terdeteksi."
    if fasilitas:
        teks += f" Fasilitas: {daftar(fasilitas)}."
    if not estimasi:
        teks += f" Lebar bebas sekitar {f'{lebar_m:.1f}'.replace('.', ',')} m."
    return teks


def status_akhir(temuan: list[dict], bisa_dinilai: bool) -> str:
    """'verifikasi' bila belum bisa dinilai, ada label pelapor, atau deteksi AI berkeyakinan rendah."""
    perlu_tinjau = not bisa_dinilai or any(
        t.get("sumber") == "pelapor" or (not t.get("terverifikasi") and t["confidence"] < CONF_VERIFIKASI)
        for t in temuan
    )
    return "verifikasi" if perlu_tinjau else "done"


def simpan_hasil(
    conn: psycopg.Connection,
    report_id: str,
    image_id: str,
    lon: float,
    lat: float,
    temuan: list[dict],
    lebar_m: float | None,
    estimasi: bool,
    ringkasan_ai: str | None = None,
    bisa_dinilai: bool = True,
) -> int | None:
    """Map-matching, simpan findings, skor & penilaian laporan, skor ruas, status, poin pelapor.

    `bisa_dinilai=False` (detector belum ada dan pelapor tidak menandai kondisi): laporan masuk
    antrean verifikasi TANPA skor, supaya "tidak ada yang terdeteksi" tidak dibaca sebagai trotoar sempurna.
    """
    segment_id = cocokkan_ruas(conn, lon, lat)
    for t in temuan:
        conn.execute(
            "INSERT INTO findings (image_id, segment_id, kelas, bbox, confidence, keparahan, lebar_bebas_m, "
            "terverifikasi, sumber, geom) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            (image_id, segment_id, t["kelas"], t["bbox"], t["confidence"], t["keparahan"], lebar_m,
             t.get("terverifikasi", False), t.get("sumber", "relawan" if t.get("terverifikasi") else "ai"), lon, lat),
        )
    skor = skor_laporan(temuan) if bisa_dinilai else None
    if bisa_dinilai:
        teks = ringkasan_ai or ringkasan(temuan, lebar_m or 0, estimasi)
        kat, alasan = penilaian([Temuan(t["kelas"], t["keparahan"], t["confidence"]) for t in temuan], skor)
    else:
        teks = "Menunggu penilaian: model deteksi belum aktif dan pelapor tidak menandai kondisi trotoar."
        kat, alasan = None, None
    status = status_akhir(temuan, bisa_dinilai)
    (user_id,) = conn.execute(
        "UPDATE reports r SET status = %(st)s, segment_id = %(seg)s, "
        "road_name = COALESCE(r.road_name, (SELECT nama FROM segments WHERE id = %(seg)s)), "
        "skor_profil = %(sp)s, accessibility_score = %(skor)s, ai_summary = %(sum)s, "
        "penilaian = %(kat)s, alasan = %(alasan)s, lebar_bebas_m = %(lebar)s, lebar_estimasi = %(est)s "
        "WHERE id = %(id)s RETURNING user_id",
        {"seg": segment_id, "id": report_id, "sum": teks, "sp": Jsonb(skor) if skor else None,
         "st": status, "kat": kat, "alasan": alasan, "lebar": lebar_m, "est": estimasi,
         # skor utama = profil yang paling dirugikan, agar trotoar sulit bagi disabilitas tidak tampil hijau
         "skor": min(skor.values()) if skor else None},
    ).fetchone()
    if segment_id is not None:
        hitung_ulang_skor(conn, segment_id)
    if user_id:
        conn.execute("SELECT hitung_poin_pengguna(%s)", (user_id,))
    return segment_id


def _status(report_id: str, status: str) -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "UPDATE reports SET status = %s WHERE id = %s", (status, report_id)
        )


@app.task(name="proses_laporan")
def proses_laporan(report_id: str, storage_path: str, kondisi: list[str] | None = None) -> dict:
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
            temuan = temuan_dari_hasil(hasil, anon.shape[:2])
            temuan += temuan_pelapor(kondisi or [], anon.shape[:2], {t["kelas"] for t in temuan})
            segment_id = simpan_hasil(
                conn, report_id, image_id, lon, lat, temuan, hasil["lebar_bebas_m"], hasil["estimasi"],
                bisa_dinilai=hasil["model_deteksi"] or bool(kondisi),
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
