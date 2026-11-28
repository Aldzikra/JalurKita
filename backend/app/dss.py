"""Decision Support System untuk pemda: dashboard prioritas, export, tindak lanjut, monitoring.

Prioritas ruas = (100 − skor) × (1 + ln(1 + laporan + konfirmasi)): makin buruk skornya dan makin
banyak warga yang melaporkan/mengonfirmasi, makin tinggi prioritas perbaikannya.
"""

import csv
import io
import os
import time
from datetime import date
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from app.auth import ADMIN_KE_ATAS, Saya, audit, butuh_peran

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita")
ZONA = "Asia/Jakarta"
TTL_CACHE = 10  # detik; dashboard dipoll klien, cukup segar untuk demo "langsung berubah"
LAPORAN_AKTIF = "r.status IN ('done', 'verifikasi')"

router = APIRouter(prefix="/v1", tags=["dashboard"])
Profil = Literal["umum", "kursi_roda", "tunanetra", "lansia"]
_cache: dict[str, tuple[float, dict]] = {}


def cache(kunci: str, buat):
    """Cache TTL di memori proses (per worker uvicorn). ponytail: pindah ke Redis bila API >1 replika."""
    ada = _cache.get(kunci)
    if ada and time.monotonic() - ada[0] < TTL_CACHE:
        return ada[1]
    nilai = buat()
    _cache[kunci] = (time.monotonic(), nilai)
    return nilai


def kosongkan_cache() -> None:
    _cache.clear()


def _dashboard(profil: str) -> dict:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        ringkas = conn.execute(
            "SELECT count(*) FILTER (WHERE status <> 'failed') AS total, "
            "count(*) FILTER (WHERE status = 'verifikasi') AS verifikasi, "
            "count(*) FILTER (WHERE (created_at AT TIME ZONE %(z)s)::date = (now() AT TIME ZONE %(z)s)::date "
            "                 AND status <> 'failed') AS hari_ini, "
            "count(*) FILTER (WHERE tindak_lanjut_pada IS NOT NULL) AS ditindaklanjuti, "
            "round(avg(accessibility_score) FILTER (WHERE status IN ('done', 'verifikasi'))::numeric, 1)::float "
            "AS rata_skor FROM reports",
            {"z": ZONA},
        ).fetchone()
        # sebaran penilaian laporan (skor profil yang paling dirugikan)
        sebaran = {r["penilaian"]: r["n"] for r in conn.execute(
            "SELECT penilaian, count(*) AS n FROM reports r WHERE " + LAPORAN_AKTIF + " AND penilaian IS NOT NULL "
            "GROUP BY 1"
        ).fetchall()}
        dinilai = sum(sebaran.values())
        persen = {k: round(100 * sebaran.get(k, 0) / dinilai, 1) if dinilai else 0.0
                  for k in ("aman", "perhatian", "sulit", "tidak_layak")}
        ruas = conn.execute(
            "SELECT count(*) AS ruas_diaudit, "
            "count(*) FILTER (WHERE kategori IN ('sulit', 'tidak_layak')) AS ruas_kritis "
            "FROM segment_scores WHERE profil = %s",
            (profil,),
        ).fetchone()
        prioritas = conn.execute(
            "WITH lap AS ("
            "  SELECT r.segment_id, count(*) AS laporan, "
            "    (SELECT count(*) FROM konfirmasi_laporan k JOIN reports r2 ON r2.id = k.report_id "
            "     WHERE r2.segment_id = r.segment_id) AS konfirmasi, "
            "    (array_agg(r.id ORDER BY r.created_at DESC) FILTER (WHERE i.blurred))[1] AS report_id, "
            "    (array_agg(r.road_name ORDER BY r.created_at DESC) FILTER (WHERE r.road_name IS NOT NULL))[1] AS nama_lapor, "
            "    (array_agg(r.ai_summary ORDER BY r.created_at DESC) FILTER (WHERE r.penilaian IS NOT NULL))[1] AS ringkasan, "
            "    max(r.tindak_lanjut_pada) AS tindak_lanjut_pada, max(r.created_at) AS terakhir "
            "  FROM reports r JOIN images i ON i.report_id = r.id WHERE " + LAPORAN_AKTIF + " AND r.segment_id IS NOT NULL "
            "  GROUP BY r.segment_id) "
            "SELECT sc.segment_id, coalesce(lap.nama_lapor, s.nama) AS nama, s.kota, sc.skor, sc.kategori, "
            "  lap.laporan, lap.konfirmasi, lap.report_id, lap.ringkasan, lap.tindak_lanjut_pada, lap.terakhir, "
            "  ST_X(ST_Centroid(s.geom)) AS lon, ST_Y(ST_Centroid(s.geom)) AS lat, "
            "  round(((100 - sc.skor) * (1 + ln(1 + lap.laporan + lap.konfirmasi)))::numeric, 1)::float AS prioritas, "
            "  (SELECT array_agg(k ORDER BY n DESC) FROM (SELECT f.kelas AS k, count(*) AS n FROM findings f "
            "     WHERE f.segment_id = sc.segment_id AND f.kelas NOT IN ('guiding_block', 'curb_ramp') "
            "     GROUP BY 1 LIMIT 3) x) AS hambatan "
            "FROM segment_scores sc JOIN segments s ON s.id = sc.segment_id JOIN lap ON lap.segment_id = sc.segment_id "
            "WHERE sc.profil = %s AND sc.skor < 75 ORDER BY prioritas DESC, sc.skor LIMIT 10",
            (profil,),
        ).fetchall()
        hambatan = conn.execute(
            "SELECT f.kelas, count(*) AS jumlah FROM findings f JOIN images i ON i.id = f.image_id "
            "JOIN reports r ON r.id = i.report_id WHERE " + LAPORAN_AKTIF + " "
            "AND f.kelas NOT IN ('guiding_block', 'curb_ramp') GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        mingguan = conn.execute(
            "SELECT w::date AS periode, count(r.id) AS laporan, "
            "round(avg(r.accessibility_score)::numeric, 1)::float AS rata_skor "
            "FROM generate_series(date_trunc('week', now() AT TIME ZONE %(z)s) - interval '11 weeks', "
            "                     date_trunc('week', now() AT TIME ZONE %(z)s), '1 week') w "
            "LEFT JOIN reports r ON date_trunc('week', r.created_at AT TIME ZONE %(z)s) = w "
            "AND r.status IN ('done', 'verifikasi') GROUP BY w ORDER BY w",
            {"z": ZONA},
        ).fetchall()
        bulanan = conn.execute(
            "SELECT m::date AS periode, count(r.id) AS laporan, "
            "round(avg(r.accessibility_score)::numeric, 1)::float AS rata_skor "
            "FROM generate_series(date_trunc('month', now() AT TIME ZONE %(z)s) - interval '11 months', "
            "                     date_trunc('month', now() AT TIME ZONE %(z)s), '1 month') m "
            "LEFT JOIN reports r ON date_trunc('month', r.created_at AT TIME ZONE %(z)s) = m "
            "AND r.status IN ('done', 'verifikasi') GROUP BY m ORDER BY m",
            {"z": ZONA},
        ).fetchall()
        # data OSM yang diimpor belum memuat batas kecamatan; ringkasan per kota/wilayah impor
        wilayah = conn.execute(
            "SELECT coalesce(s.kota, 'Tanpa ruas') AS wilayah, count(DISTINCT r.id) AS laporan, "
            "round(avg(r.accessibility_score)::numeric, 1)::float AS rata_skor, "
            "count(*) FILTER (WHERE r.penilaian IN ('sulit', 'tidak_layak')) AS kritis "
            "FROM reports r LEFT JOIN segments s ON s.id = r.segment_id WHERE " + LAPORAN_AKTIF + " "
            "GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    return {
        **ringkas, **ruas, "dinilai": dinilai, "jumlah_penilaian": sebaran, "persen_penilaian": persen,
        "prioritas": prioritas, "hambatan": hambatan, "tren_mingguan": mingguan, "tren_bulanan": bulanan,
        "wilayah": wilayah, "per_kecamatan_tersedia": False, "dihitung": time.time(),
    }


@router.get("/dashboard")
def dashboard(profil: Profil = "kursi_roda"):
    """Ringkasan untuk pengambilan keputusan pemda (publik: transparansi data agregat)."""
    return cache(f"dashboard:{profil}", lambda: _dashboard(profil))


# ---------- tindak lanjut ----------


class TindakLanjut(BaseModel):
    catatan: str = Field(min_length=3, max_length=300)


@router.post("/admin/segments/{segment_id}/tindak-lanjut")
def tindak_lanjut_ruas(segment_id: int, body: TindakLanjut, request: Request,
                       saya: Saya = Depends(butuh_peran(*ADMIN_KE_ATAS))):
    """Tandai semua laporan aktif di ruas ini sudah ditindaklanjuti; pelapor mendapat notifikasi."""
    with psycopg.connect(DATABASE_URL) as conn:
        ids = [r[0] for r in conn.execute(
            "UPDATE reports r SET tindak_lanjut_pada = now(), tindak_lanjut_catatan = %s, tindak_lanjut_oleh = %s "
            "WHERE r.segment_id = %s AND " + LAPORAN_AKTIF + " RETURNING r.id",
            (body.catatan.strip(), saya.id, segment_id),
        ).fetchall()]
        if not ids:
            raise HTTPException(404, "Tidak ada laporan aktif di ruas ini")
        conn.execute(
            "INSERT INTO notifikasi (user_id, jenis, judul, isi, report_id) "
            "SELECT DISTINCT ON (r.user_id) r.user_id, 'ditindaklanjuti', 'Laporanmu ditindaklanjuti pemda', %s, r.id "
            "FROM reports r JOIN users u ON u.id = r.user_id WHERE r.id = ANY(%s) AND u.notif_status",
            (body.catatan.strip(), ids),
        )
        audit(conn, request, saya.id, "admin.tindak_lanjut", f"segment:{segment_id}", laporan=len(ids))
    kosongkan_cache()
    return {"segment_id": segment_id, "laporan": len(ids)}


# ---------- export ----------

KOLOM_CSV = ["id", "tanggal", "jalan", "kota", "lat", "lon", "status", "skor_aksesibilitas", "penilaian",
             "kondisi", "ringkasan_ai", "konfirmasi", "ditindaklanjuti", "foto"]


def _aman_csv(v) -> str:
    """Cegah CSV/formula injection di Excel/Sheets: sel diawali = + - @ diberi apostrof."""
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


@router.get("/admin/export/laporan.csv")
def export_csv(request: Request, dari: date | None = None, sampai: date | None = None,
               saya: Saya = Depends(butuh_peran(*ADMIN_KE_ATAS))):
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT r.id, (r.created_at AT TIME ZONE %(z)s)::timestamp(0), coalesce(r.road_name, s.nama), s.kota, "
            "round(ST_Y(r.geom)::numeric, 6), round(ST_X(r.geom)::numeric, 6), r.status, r.accessibility_score, "
            "r.penilaian, (SELECT string_agg(DISTINCT f.kelas, ';') FROM findings f JOIN images i ON i.id = f.image_id "
            "WHERE i.report_id = r.id), r.ai_summary, "
            "(SELECT count(*) FROM konfirmasi_laporan k WHERE k.report_id = r.id), r.tindak_lanjut_pada IS NOT NULL "
            "FROM reports r LEFT JOIN segments s ON s.id = r.segment_id "
            "WHERE r.status NOT IN ('failed', 'ditolak') "
            "AND (%(dari)s::date IS NULL OR r.created_at >= %(dari)s::date) "
            "AND (%(sampai)s::date IS NULL OR r.created_at < %(sampai)s::date + 1) ORDER BY r.created_at DESC",
            {"z": ZONA, "dari": dari, "sampai": sampai},
        ).fetchall()
        audit(conn, request, saya.id, "admin.export_csv", jumlah=len(rows))
    asal = str(request.base_url).rstrip("/")
    buf = io.StringIO()
    buf.write("﻿")  # BOM agar Excel membaca UTF-8
    w = csv.writer(buf)
    w.writerow(KOLOM_CSV)
    for r in rows:
        w.writerow([_aman_csv(v) for v in r] + [f"{asal}/v1/reports/{r[0]}/foto"])
    nama = f"laporan-jalurkita-{date.today().isoformat()}.csv"
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nama}"', "Cache-Control": "no-store"})


# ---------- monitoring ----------


@router.get("/admin/monitoring")
def monitoring(saya: Saya = Depends(butuh_peran(*ADMIN_KE_ATAS))):
    """Ringkasan kesehatan 24 jam terakhir + peristiwa terbaru (tanpa data sensitif)."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        hitung = conn.execute(
            "SELECT "
            "(SELECT count(*) FROM peristiwa_sistem WHERE jenis = 'server_error' AND waktu > now() - interval '24 hours') AS server_error, "
            "(SELECT count(*) FROM peristiwa_sistem WHERE jenis = 'ai_gagal' AND waktu > now() - interval '24 hours') AS ai_gagal, "
            "(SELECT count(*) FROM peristiwa_sistem WHERE jenis = 'upload_gagal' AND waktu > now() - interval '24 hours') AS upload_gagal, "
            "(SELECT count(*) FROM peristiwa_sistem WHERE jenis = 'worker_gagal' AND waktu > now() - interval '24 hours') AS worker_gagal, "
            "(SELECT count(*) FROM percobaan_login WHERE NOT berhasil AND waktu > now() - interval '24 hours') AS login_gagal, "
            "(SELECT count(*) FROM reports WHERE status IN ('queued', 'processing') "
            "   AND created_at < now() - interval '5 minutes') AS laporan_macet, "
            "(SELECT count(*) FROM reports WHERE status = 'verifikasi') AS antrean_verifikasi"
        ).fetchone()
        terbaru = conn.execute(
            "SELECT id, jenis, pesan, request_id, detail, waktu FROM peristiwa_sistem ORDER BY waktu DESC LIMIT 50"
        ).fetchall()
    return {**hitung, "peristiwa": terbaru}

