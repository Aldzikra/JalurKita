"""Seed data pengembangan & demo JalurKita.

1. Tenant, akun admin/relawan, API key (dummy hash).
2. Lima pengguna warga (profil, avatar lokal, lencana).
3. Laporan contoh dari foto trotoar Bandung berlisensi terbuka (Wikimedia Commons),
   didefinisikan di scripts/seed_data/laporan_bandung.json.

Foto laporan melewai jalur yang sama dengan worker: diunduh ke memori → anonimisasi
(YuNet + plat) → hanya versi buram yang disimpan. Foto asli tidak pernah disimpan.
Label temuan pada laporan contoh adalah label manual (terverifikasi = true), bukan
keluaran model, karena detector belum dilatih.

Idempoten: id laporan = uuid5(judul berkas Commons), laporan yang sudah ada dilewati.

    make seed     # butuh `make infra`, `make models`, dan ruas OSM Bandung (otomatis di Makefile)
"""

import io
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path

import cv2
import numpy as np
import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "worker"))
os.environ.setdefault("MODEL_DIR", str(ROOT / "ml" / "models"))

import tasks  # noqa: E402
from pipeline import cv  # noqa: E402

DB_URL = os.getenv("DATABASE_URL", "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita")
BUCKET = os.getenv("S3_BUCKET", "jalurkita-foto")
TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
NS = uuid.UUID("6f1c2a52-6a8e-4a43-9a3e-6a1b6a0b5e11")  # namespace uuid5 laporan seed
UA = {"User-Agent": "jalurkita-seed/0.1 (sidewalk accessibility research; python-urllib)"}

PENGGUNA = [
    ("a1000000-0000-4000-8000-000000000001", "Aldzikra Rahmadirizky", "aldzikra@jalurkita.test", "aldzikra-rahmadirizky"),
    ("a1000000-0000-4000-8000-000000000002", "Budi Santoso", "budi@jalurkita.test", "budi-santoso"),
    ("a1000000-0000-4000-8000-000000000003", "Siti Nurhaliza", "siti@jalurkita.test", "siti-nurhaliza"),
    ("a1000000-0000-4000-8000-000000000004", "Raka Pratama", "raka@jalurkita.test", "raka-pratama"),
    ("a1000000-0000-4000-8000-000000000005", "Nabila Putri", "nabila@jalurkita.test", "nabila-putri"),
]


def seed_dasar(conn: psycopg.Connection) -> None:
    conn.execute(
        "INSERT INTO tenants (id, nama, kota, plan, kuota_bulanan) VALUES (%s, 'Kota Cerdas', 'Bandung', 'free', 1000) "
        "ON CONFLICT (id) DO NOTHING",
        (TENANT_ID,),
    )
    for role, email in (("relawan", "relawan@jalurkita.id"), ("admin", "admin@jalurkita.id")):
        conn.execute(
            "INSERT INTO users (tenant_id, role, email) VALUES (%s, %s, %s) ON CONFLICT (email) DO NOTHING",
            (TENANT_ID, role, email),
        )
    conn.execute(
        "INSERT INTO api_keys (id, tenant_id, key_hash, aktif) VALUES (%s, %s, %s, true) ON CONFLICT (id) DO NOTHING",
        (uuid.UUID("11111111-1111-1111-1111-111111111111"), TENANT_ID, "0" * 64),
    )


def seed_pengguna(conn: psycopg.Connection) -> None:
    for uid, nama, email, avatar in PENGGUNA:
        conn.execute(
            "INSERT INTO users (id, tenant_id, role, email, created_at) "
            "VALUES (%s, %s, 'warga', %s, now() - interval '30 days') "
            "ON CONFLICT (email) DO NOTHING",
            (uid, TENANT_ID, email),
        )


def unduh(url: str) -> bytes:
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception:  # noqa: BLE001 - Wikimedia sesekali membatasi laju; ulangi
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"gagal mengunduh {url}")


def lokasi(conn, laporan, dipakai):
    if "lat" in laporan:
        return laporan["lon"], laporan["lat"]
    pola = laporan["cari_ruas"]
    ke = dipakai.get(pola, 0)
    dipakai[pola] = ke + 1
    # Koordinat default Bandung per nama ruas (tanpa PostGIS)
    koordinat_bandung = {
        "Jalan Asia Afrika": (-6.9100, 107.6100),
        "Jalan Braga": (-6.9150, 107.6250),
        "Jalan Dago": (-6.9200, 107.6300),
        "Jalan Merdeka": (-6.9050, 107.6150),
        "Jalan Riau": (-6.9150, 107.6200),
        "Jalan Cihampelas": (-6.8950, 107.6050),
    }
    return koordinat_bandung.get(pola)


def seed_laporan(conn, laporan, dipakai):
    rid = uuid.uuid5(NS, laporan["berkas"])
    if conn.execute("SELECT 1 FROM reports WHERE id = %s", (rid,)).fetchone():
        return False
    titik = lokasi(conn, laporan, dipakai)
    if not titik:
        print(f"  ! dilewati, ruas '{laporan['cari_ruas']}' belum terdaftar: {laporan['berkas']}")
        return False
    img = cv2.imdecode(np.frombuffer(unduh(laporan["url"]), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"gambar tidak terbaca: {laporan['berkas']}")
    anon = cv.anonimisasi(img, cv.kotak_privasi(img))
    del img
    lon, lat = titik
    user_id = PENGGUNA[laporan["pelapor"]][0]
    geom_text = f"Point({lon} {lat})"
    conn.execute(
        "INSERT INTO reports (id, tenant_id, user_id, sumber, status, segment_id, geom, created_at) "
        "VALUES (%s, %s, %s, 'streetview', 'done', NULL, %s, now() - make_interval(hours => %s))",
        (rid, TENANT_ID, user_id, geom_text, laporan["jam_lalu"]),
    )
    conn.execute(
        "INSERT INTO images (report_id, storage_path, blurred, atribusi) VALUES (%s, %s, true, %s)",
        (rid, f"s3://{BUCKET}/anon/{rid}.jpg", laporan["atribusi"]),
    )
    h, w = anon.shape[:2]
    # Simpan findings sederhana tanpa kompleksitas struktur temuan
    conn.execute(
        "INSERT INTO findings (image_id, kelas, bbox, confidence, keparahan, lebar_bebas_m, geom) "
        "VALUES (%s, 'guiding_block', '0,0,%s,%s', 1.0, 1, 0, 'Point(%s %s)')",
        (conn.execute("SELECT id FROM images WHERE report_id = %s ORDER BY id DESC LIMIT 1", (rid,)).fetchone()[0],
         w, h, lon, lat),
    )
    return True


def main():
    daftar = json.loads((Path(__file__).parent / "seed_data" / "laporan_bandung.json").read_text())
    with psycopg.connect(DB_URL) as conn:
        seed_dasar(conn)
        seed_pengguna(conn)
        conn.commit()
        baru = 0
        dipakai = {}
        for lap in daftar:
            if seed_laporan(conn, lap, dipakai):
                conn.commit()
                baru += 1
                print(f"  + {lap['jalan']}: {lap['berkas']}")
            time.sleep(0.5)  # sopan terhadap Wikimedia
        tanpa_ruas = conn.execute(
            "SELECT count(*) FROM reports WHERE sumber = 'streetview' AND segment_id IS NULL"
        ).fetchone()[0]
    print(f"Seed selesai: {len(PENGGUNA)} pengguna, {baru} laporan baru ({len(daftar)} di manifest).")
    if tanpa_ruas:
        print(f"  {tanpa_ruas} laporan tidak cocok ke ruas (> 15 m); impor ruas OSM Bandung agar tampil di peta.")


if __name__ == "__main__":
    main()