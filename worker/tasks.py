import io
import logging
import os
from functools import cache

import cv2
import numpy as np
import psycopg
from celery import Celery, signals
from minio import Minio
from pipeline import cv, gemini, pantau
from pipeline.cv import proses_gambar
from pipeline.scoring import (
    KATEGORI,
    NAMA_KELAS,
    NAMA_PROFIL,
    TANPA_PENALTI,
    Temuan,
    penilaian,
    profil_terburuk,
    rincian,
    skor_semua_profil,
)
from psycopg.types.json import Jsonb

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita"
)
log = logging.getLogger("jalurkita.worker")
RADIUS_RUAS_M = 15
SISI_THUMB = 480  # px, untuk kartu feed / peta (foto penuh hanya di halaman detail)
LEBAR_MIN_M = 0.9  # Permen PUPR; < 0,6 m = pemblokir kursi roda
LEBAR_BLOKIR_M = 0.6

@signals.setup_logging.connect
def _log_json(**_):
    """Log worker berformat JSON, sama dengan API (Celery tidak lagi memasang handler sendiri)."""
    pantau.pasang_log("worker")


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
    # memakai indeks ekspresi segments_geog_idx ((geom::geography)), migrasi 006
    row = conn.execute(
        "WITH p AS (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography g) "
        "SELECT s.id FROM segments s, p WHERE ST_DWithin(s.geom::geography, p.g, %(r)s) "
        "ORDER BY ST_Distance(s.geom::geography, p.g) LIMIT 1",
        {"lon": lon, "lat": lat, "r": RADIUS_RUAS_M},
    ).fetchone()
    return row[0] if row else None


def temuan_dari_hasil(hasil: dict, ukuran_img: tuple[int, int]) -> list[dict]:
    """Deteksi (YOLO/Gemini) + temuan turunan `lebar_sempit` (hanya bila lebar terukur, bukan estimasi)."""
    temuan = [
        {
            "kelas": d["kelas"],
            "bbox": list(d["bbox"]),
            "confidence": d["confidence"],
            "keparahan": d.get("keparahan", 1),
            "alasan": d.get("alasan"),
        }
        for d in hasil["deteksi"]
    ]
    lebar = hasil["lebar_bebas_m"]
    if not hasil["estimasi"] and lebar is not None and lebar < LEBAR_MIN_M and "lebar_sempit" not in {
        t["kelas"] for t in temuan
    }:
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
CONF_TERVERIFIKASI = 1.0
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
    if not estimasi and lebar_m:
        teks += f" Lebar bebas sekitar {f'{lebar_m:.1f}'.replace('.', ',')} m."
    return teks


JUDUL_NOTIF = {
    "analisis_selesai": "Laporan selesai dianalisis",
    "perlu_verifikasi": "Laporan menunggu verifikasi relawan",
    "diverifikasi": "Laporan telah diverifikasi",
    "ditolak": "Laporan ditolak relawan",
}


def beri_notif(conn: psycopg.Connection, report_id: str, jenis: str, isi: str) -> None:
    """Notifikasi status laporan ke pelapor (hanya bila preferensi notif_status aktif)."""
    conn.execute(
        "INSERT INTO notifikasi (user_id, jenis, judul, isi, report_id) "
        "SELECT r.user_id, %s, %s, %s, r.id FROM reports r JOIN users u ON u.id = r.user_id "
        "WHERE r.id = %s AND u.notif_status",
        (jenis, JUDUL_NOTIF[jenis], isi, report_id),
    )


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
    model_ai: str | None = None,
) -> int | None:
    """Map-matching, simpan findings, skor & penilaian laporan, skor ruas, status, poin pelapor.

    `bisa_dinilai=False` (detector belum ada dan pelapor tidak menandai kondisi): laporan masuk
    antrean verifikasi TANPA skor, supaya "tidak ada yang terdeteksi" tidak dibaca sebagai trotoar sempurna.
    """
    segment_id = cocokkan_ruas(conn, lon, lat)
    for t in temuan:
        conn.execute(
            "INSERT INTO findings (image_id, segment_id, kelas, bbox, confidence, keparahan, lebar_bebas_m, "
            "terverifikasi, sumber, alasan, geom) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            (image_id, segment_id, t["kelas"], t["bbox"], t["confidence"], t["keparahan"], lebar_m,
             t.get("terverifikasi", False), t.get("sumber", "relawan" if t.get("terverifikasi") else "ai"),
             t.get("alasan"), lon, lat),
        )
    tulis_penilaian(conn, report_id, segment_id, temuan, lebar_m, estimasi, ringkasan_ai, bisa_dinilai,
                    model_ai=model_ai)
    return segment_id


def tulis_penilaian(
    conn: psycopg.Connection,
    report_id: str,
    segment_id: int | None,
    temuan: list[dict],
    lebar_m: float | None,
    estimasi: bool,
    ringkasan_ai: str | None = None,
    bisa_dinilai: bool = True,
    status: str | None = None,
    model_ai: str | None = None,
    notif: str | None = None,
) -> None:
    """Skor, penilaian, rincian, penjelasan, ringkasan, status laporan; lalu skor ruas, poin, notifikasi."""
    t_obj = [Temuan(t["kelas"], t["keparahan"], t["confidence"]) for t in temuan]
    skor = skor_semua_profil(t_obj) if bisa_dinilai else None
    rinci = rincian(t_obj) if skor else None
    penjelasan = None
    if bisa_dinilai:
        teks = ringkasan_ai or ringkasan(temuan, lebar_m or 0, estimasi)
        kat, alasan = penilaian(t_obj, skor)
        terburuk = profil_terburuk(t_obj, skor)
        p = rinci["profil"][terburuk]
        # hanya angka & nama kondisi yang dikirim ke Gemini (tanpa foto, lokasi, atau identitas)
        penjelasan = gemini.penjelasan({
            "skor_akhir": round(skor[terburuk]),
            "penilaian": KATEGORI[kat],
            "kelompok_paling_terdampak": NAMA_PROFIL[terburuk],
            "komponen": {rinci["komponen"][k]["label"]: f"{v:g}/{rinci['komponen'][k]['maks']}"
                         for k, v in p["komponen"].items()},
            "pembatas_skor": p["alasan_batas"],
            "kondisi_terdeteksi": sorted({NAMA_KELAS.get(t.kelas, t.kelas) for t in t_obj}),
        })
    elif ringkasan_ai:
        teks = ringkasan_ai
        kat, alasan = None, None
    else:
        teks = "Menunggu penilaian: model deteksi belum aktif dan pelapor tidak menandai kondisi trotoar."
        kat, alasan = None, None
    status = status or status_akhir(temuan, bisa_dinilai)
    (user_id,) = conn.execute(
        "UPDATE reports r SET status = %(st)s, segment_id = %(seg)s, "
        "road_name = COALESCE(r.road_name, (SELECT nama FROM segments WHERE id = %(seg)s)), "
        "skor_profil = %(sp)s, accessibility_score = %(skor)s, ai_summary = %(sum)s, "
        "penilaian = %(kat)s, alasan = %(alasan)s, lebar_bebas_m = %(lebar)s, lebar_estimasi = %(est)s, "
        "rincian_skor = %(rinci)s, penjelasan = %(penj)s, model_ai = COALESCE(%(model)s, r.model_ai) "
        "WHERE id = %(id)s RETURNING user_id",
        {"seg": segment_id, "id": report_id, "sum": teks, "sp": Jsonb(skor) if skor else None,
         "st": status, "kat": kat, "alasan": alasan, "penj": penjelasan, "model": model_ai,
         "lebar": lebar_m, "est": estimasi, "rinci": Jsonb(rinci) if rinci else None,
         # skor utama = profil yang paling dirugikan, agar trotoar sulit bagi disabilitas tidak tampil hijau
         "skor": min(skor.values()) if skor else None},
    ).fetchone()
    if segment_id is not None:
        hitung_ulang_skor(conn, segment_id)
    if user_id:
        conn.execute("SELECT hitung_poin_pengguna(%s)", (user_id,))
        jenis = notif or ("perlu_verifikasi" if status == "verifikasi" else "analisis_selesai")
        isi = (f"Penilaian: {KATEGORI[kat]} (skor {round(min(skor.values()))})." if skor
               else "Laporanmu akan dinilai relawan.")
        beri_notif(conn, report_id, jenis, isi)


@app.task(name="verifikasi_laporan")
def verifikasi_laporan(report_id: str, keputusan: str, kondisi: list[str] | None = None) -> dict:
    """Keputusan relawan: 'tolak' menyembunyikan laporan; 'setuju' mengesahkan temuan (kondisi
    pengganti tanda pelapor bila diberikan) lalu menilai ulang dengan confidence penuh → Selesai."""
    with psycopg.connect(DATABASE_URL) as conn:
        image_id, seg, lon, lat, lebar, est = conn.execute(
            "SELECT i.id, r.segment_id, ST_X(r.geom), ST_Y(r.geom), r.lebar_bebas_m, coalesce(r.lebar_estimasi, true) "
            "FROM reports r JOIN images i ON i.report_id = r.id WHERE r.id = %s",
            (report_id,),
        ).fetchone()
        if keputusan == "tolak":
            (uid,) = conn.execute(
                "UPDATE reports SET status = 'ditolak' WHERE id = %s RETURNING user_id", (report_id,)
            ).fetchone()
            if seg:
                hitung_ulang_skor(conn, seg)
            if uid:
                conn.execute("SELECT hitung_poin_pengguna(%s)", (uid,))
                beri_notif(conn, report_id, "ditolak", "Relawan menilai foto ini tidak memenuhi kriteria laporan.")
            return {"report_id": report_id, "status": "ditolak"}
        if kondisi is not None:
            conn.execute("DELETE FROM findings WHERE image_id = %s AND sumber = 'pelapor'", (image_id,))
            for k in dict.fromkeys(kondisi):
                if k in KONDISI_PELAPOR:
                    conn.execute(
                        "INSERT INTO findings (image_id, segment_id, kelas, bbox, confidence, keparahan, "
                        "terverifikasi, sumber, geom) VALUES (%s, %s, %s, '{0,0,0,0}', 1.0, 2, true, 'relawan', "
                        "ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                        (image_id, seg, k, lon, lat),
                    )
        # temuan yang disahkan relawan dihitung dengan confidence penuh
        conn.execute(
            "UPDATE findings SET terverifikasi = true, confidence = greatest(confidence, %s) WHERE image_id = %s",
            (CONF_TERVERIFIKASI, image_id),
        )
        temuan = [
            {"kelas": k, "keparahan": s_, "confidence": c, "terverifikasi": True}
            for k, s_, c in conn.execute(
                "SELECT kelas, keparahan, confidence FROM findings WHERE image_id = %s", (image_id,)
            )
        ]
        tulis_penilaian(conn, report_id, seg, temuan, lebar, est, status="done", notif="diverifikasi")
        row = conn.execute(
            "SELECT accessibility_score, penilaian FROM reports WHERE id = %s", (report_id,)
        ).fetchone()
    return {"report_id": report_id, "status": "done", "accessibility_score": row[0], "penilaian": row[1]}


def simpan_thumbnail(bucket: str, report_id: str, anon: np.ndarray) -> None:
    """Versi kecil foto teranonimisasi untuk kartu feed (hemat bandwidth & LCP)."""
    h, w = anon.shape[:2]
    s = min(1.0, SISI_THUMB / max(h, w))
    kecil = cv2.resize(anon, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else anon
    ok, buf = cv2.imencode(".jpg", kecil, [cv2.IMWRITE_JPEG_QUALITY, 80])
    if ok:
        s3().put_object(bucket, f"thumb/{report_id}.jpg", io.BytesIO(buf.tobytes()), len(buf), content_type="image/jpeg")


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
        # hanya foto TERANONIMISASI yang dikirim; foto yang buram total (model privasi tidak ada) tak berguna untuk AI
        g = gemini.deteksi(anon) if cv.privasi_presisi() else None
        if gemini.aktif() and g is None and not cv.privasi_presisi():
            log.warning("gemini_dilewati_model_privasi_tidak_ada", extra={"report_id": report_id})
        if gemini.aktif() and g is None:
            pantau.catat(DATABASE_URL, "ai_gagal", "Deteksi Gemini gagal; memakai jalur cadangan",
                         report_id=report_id)
        if g:
            sudah = {d["kelas"] for d in hasil["deteksi"]}  # deteksi YOLO (bila ada) didahulukan
            hasil["deteksi"] += [d for d in g["deteksi"] if d["kelas"] not in sudah]
            hasil["model_deteksi"] = True
            hasil["trotoar_terlihat"] = g["trotoar_terlihat"]
            hasil["ringkasan_ai"] = g["ringkasan"]
            hasil["model_ai"] = g["model"]
        if hasil["estimasi"]:
            # skala piksel→meter belum terkalibrasi: pakai perkiraan AI bila ada, jangan angka placeholder
            hasil["lebar_bebas_m"] = g["lebar_bebas_m"] if g else None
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
        simpan_thumbnail(bucket, report_id, anon)
        with psycopg.connect(DATABASE_URL) as conn:
            image_id, lon, lat = conn.execute(
                "UPDATE images i SET storage_path = %s, blurred = true FROM reports r "
                "WHERE i.report_id = r.id AND r.id = %s RETURNING i.id, ST_X(r.geom), ST_Y(r.geom)",
                (f"s3://{bucket}/{anon_key}", report_id),
            ).fetchone()
            temuan = temuan_dari_hasil(hasil, anon.shape[:2])
            temuan += temuan_pelapor(kondisi or [], anon.shape[:2], {t["kelas"] for t in temuan})
            trotoar = hasil.get("trotoar_terlihat", True)
            segment_id = simpan_hasil(
                conn, report_id, image_id, lon, lat, temuan, hasil["lebar_bebas_m"], hasil["estimasi"],
                ringkasan_ai=hasil.get("ringkasan_ai") if trotoar else
                "AI tidak menemukan trotoar di foto ini. Relawan akan memeriksanya.",
                bisa_dinilai=(hasil["model_deteksi"] and trotoar) or bool(kondisi),
                model_ai=hasil.get("model_ai"),
            )
    except Exception:
        _status(report_id, "failed")
        log.exception("laporan_gagal_diproses", extra={"report_id": report_id})
        pantau.catat(DATABASE_URL, "worker_gagal", "Laporan gagal diproses worker", report_id=report_id)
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
