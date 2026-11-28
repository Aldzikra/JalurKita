"""Seed data pengembangan & demo JalurKita.

1. Tenant, akun admin/relawan, API key (dummy hash).
2. Lima pengguna warga (profil, avatar lokal, lencana).
3. Laporan contoh dari foto trotoar Bandung berlisensi terbuka (Wikimedia Commons),
   didefinisikan di scripts/seed_data/laporan_bandung.json.

Foto laporan melewati jalur yang sama dengan worker: diunduh ke memori → anonimisasi
(YuNet + plat) → hanya versi buram yang disimpan ke MinIO → `tasks.simpan_hasil`
(map-matching, findings, skor ruas, poin pelapor). Foto asli tidak pernah disimpan.
Label temuan pada laporan contoh adalah label manual (terverifikasi = true), bukan
keluaran model, karena detector belum dilatih.

Butuh PostGIS (container `db`, bukan PostgreSQL sistem) dan MinIO yang berjalan.
Idempoten: id laporan = uuid5(judul berkas Commons), laporan yang sudah ada dilewati.

    make seed     # butuh `make infra`; model & ruas OSM Bandung disiapkan otomatis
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
from argon2 import PasswordHasher  # noqa: E402

hash_password = PasswordHasher().hash  # Argon2id, sama dengan backend
from pipeline import cv  # noqa: E402

DB_URL = os.getenv("DATABASE_URL", "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita")
BUCKET = os.getenv("S3_BUCKET", "jalurkita-foto")
TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
NS = uuid.UUID("6f1c2a52-6a8e-4a43-9a3e-6a1b6a0b5e11")  # namespace uuid5 laporan seed
UA = {"User-Agent": "jalurkita-seed/0.1 (sidewalk accessibility research; python-urllib)"}
JARAK_TEMPEL_M = 150  # titik perkiraan ditempelkan ke ruas trotoar terdekat dalam radius ini

PENGGUNA = [
    # (id tetap agar seed idempoten, nama, email, file avatar, peran)
    ("a1000000-0000-4000-8000-000000000001", "Aldzikra Rahmadirizky", "aldzikra@jalurkita.test", "aldzikra-rahmadirizky",
     "super_admin"),
    ("a1000000-0000-4000-8000-000000000002", "Budi Santoso", "budi@jalurkita.test", "budi-santoso", "volunteer"),
    ("a1000000-0000-4000-8000-000000000003", "Siti Nurhaliza", "siti@jalurkita.test", "siti-nurhaliza", "citizen"),
    ("a1000000-0000-4000-8000-000000000004", "Raka Pratama", "raka@jalurkita.test", "raka-pratama", "citizen"),
    ("a1000000-0000-4000-8000-000000000005", "Nabila Putri", "nabila@jalurkita.test", "nabila-putri", "citizen"),
]
# Kata sandi akun demo (Argon2id di DB). Hanya untuk pengembangan/demo: set SEED_PASSWORD sendiri.
SEED_PASSWORD = os.getenv("SEED_PASSWORD", "demo-jalurkita-2026")


def cek_postgis(conn: psycopg.Connection) -> None:
    """Gagal cepat dengan pesan jelas bila DATABASE_URL menunjuk PostgreSQL tanpa PostGIS."""
    if not conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'postgis'").fetchone():
        raise SystemExit(
            "Database ini tidak punya PostGIS. Kemungkinan DATABASE_URL menunjuk PostgreSQL sistem, "
            "bukan container `db`. Ganti DB_PORT di .env ke port yang bebas lalu `make down && make infra`."
        )


def seed_dasar(conn: psycopg.Connection) -> None:
    conn.execute(
        "INSERT INTO tenants (id, nama, kota, plan, kuota_bulanan) VALUES (%s, 'Kota Cerdas', 'Bandung', 'free', 1000) "
        "ON CONFLICT (id) DO NOTHING",
        (TENANT_ID,),
    )
    for role, email in (("volunteer", "relawan@jalurkita.id"), ("admin", "admin@jalurkita.id")):
        conn.execute(
            "INSERT INTO users (tenant_id, role, email, password_hash) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (email) DO UPDATE SET role = EXCLUDED.role, "
            "password_hash = COALESCE(users.password_hash, EXCLUDED.password_hash)",
            (TENANT_ID, role, email, hash_password(SEED_PASSWORD)),
        )
    conn.execute(
        "INSERT INTO api_keys (id, tenant_id, key_hash, aktif) VALUES (%s, %s, %s, true) ON CONFLICT (id) DO NOTHING",
        (uuid.UUID("11111111-1111-1111-1111-111111111111"), TENANT_ID, "0" * 64),  # hash dummy, bukan kunci nyata
    )


def seed_pengguna(conn: psycopg.Connection) -> None:
    # total_reports / total_points / badge dihitung dari laporan (simpan_hasil), bukan diisi manual
    # kata sandi hanya diisi bila belum ada (tidak menimpa kata sandi yang sudah diganti)
    for uid, nama, email, avatar, peran in PENGGUNA:
        conn.execute(
            "INSERT INTO users (id, tenant_id, role, email, full_name, avatar_url, password_hash, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, now() - interval '30 days') "
            "ON CONFLICT (email) DO UPDATE SET full_name = EXCLUDED.full_name, role = EXCLUDED.role, "
            "avatar_url = COALESCE(users.avatar_url, EXCLUDED.avatar_url), "
            "password_hash = COALESCE(users.password_hash, EXCLUDED.password_hash)",
            (uid, TENANT_ID, peran, email, nama, f"/avatars/{avatar}.svg", hash_password(SEED_PASSWORD)),
        )


def unduh(url: str) -> bytes:
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception:  # noqa: BLE001 - Wikimedia sesekali membatasi laju; ulangi
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"gagal mengunduh {url}")


def lokasi(conn: psycopg.Connection, laporan: dict) -> tuple[float, float]:
    """Titik di ruas trotoar terdekat (≤ 150 m) dari koordinat manifest; tanpa ruas: koordinat apa adanya.

    Di pusat Bandung OSM memetakan trotoar sebagai footway terpisah tanpa nama, jadi pencarian
    berdasarkan nama jalan tidak bisa dipakai.
    """
    row = conn.execute(
        "WITH t AS (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326) g) "
        "SELECT ST_X(ST_ClosestPoint(s.geom, t.g)), ST_Y(ST_ClosestPoint(s.geom, t.g)) FROM segments s, t "
        "WHERE ST_DWithin(s.geom::geography, t.g::geography, %(r)s) ORDER BY s.geom <-> t.g LIMIT 1",
        {"lon": laporan["lon"], "lat": laporan["lat"], "r": JARAK_TEMPEL_M},
    ).fetchone()
    return row if row else (laporan["lon"], laporan["lat"])


def seed_laporan(conn: psycopg.Connection, laporan: dict) -> bool:
    rid = uuid.uuid5(NS, laporan["berkas"])
    if conn.execute("SELECT 1 FROM reports WHERE id = %s", (rid,)).fetchone():
        return False
    img = cv2.imdecode(np.frombuffer(unduh(laporan["url"]), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"gambar tidak terbaca: {laporan['berkas']}")
    # sama dengan worker: anonimisasi dulu, gambar asli hanya hidup di memori
    anon = cv.anonimisasi(img, cv.kotak_privasi(img))
    del img
    ok, buf = cv2.imencode(".jpg", anon, [cv2.IMWRITE_JPEG_QUALITY, 88])  # encode ulang: EXIF hilang
    if not ok:
        raise ValueError("gagal encode")
    key = f"anon/{rid}.jpg"
    tasks.s3().put_object(BUCKET, key, io.BytesIO(buf.tobytes()), len(buf), content_type="image/jpeg")

    lon, lat = lokasi(conn, laporan)
    conn.execute(
        "INSERT INTO reports (id, tenant_id, user_id, sumber, status, road_name, geom, created_at) "
        "VALUES (%s, %s, %s, 'streetview', 'processing', %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), "
        "now() - make_interval(hours => %s))",
        (rid, TENANT_ID, PENGGUNA[laporan["pelapor"]][0], laporan["jalan"], lon, lat, laporan["jam_lalu"]),
    )
    (image_id,) = conn.execute(
        "INSERT INTO images (report_id, storage_path, blurred, atribusi) VALUES (%s, %s, true, %s) RETURNING id",
        (rid, f"s3://{BUCKET}/{key}", laporan["atribusi"]),
    ).fetchone()
    h, w = anon.shape[:2]
    temuan = [
        {"kelas": k, "keparahan": s, "confidence": 1.0, "bbox": [0, 0, w, h], "terverifikasi": True}
        for k, s in laporan["temuan"]
    ]
    # ringkasan dari templat yang sama dengan worker; `catatan` manifest hanya untuk peninjau
    tasks.simpan_hasil(conn, rid, image_id, lon, lat, temuan, laporan.get("lebar_m"), laporan.get("lebar_m") is None)
    return True


def main() -> None:
    daftar = json.loads((Path(__file__).parent / "seed_data" / "laporan_bandung.json").read_text())
    with psycopg.connect(DB_URL) as conn:
        cek_postgis(conn)
        if not tasks.s3().bucket_exists(BUCKET):
            tasks.s3().make_bucket(BUCKET)
        seed_dasar(conn)
        seed_pengguna(conn)
        conn.commit()
        baru = 0
        for lap in daftar:
            if seed_laporan(conn, lap):
                conn.commit()  # per laporan: gagal di tengah tidak membatalkan yang sudah masuk
                baru += 1
                print(f"  + {lap['jalan']}: {lap['berkas']}")
                time.sleep(0.5)  # sopan terhadap Wikimedia
        tanpa_ruas = conn.execute(
            "SELECT count(*) FROM reports WHERE sumber = 'streetview' AND segment_id IS NULL"
        ).fetchone()[0]
    print(f"Seed selesai: {len(PENGGUNA)} pengguna, {baru} laporan baru ({len(daftar)} di manifest).")
    print(f"Akun demo (kata sandi: {'$SEED_PASSWORD' if os.getenv('SEED_PASSWORD') else SEED_PASSWORD}):")
    for _, nama, email, _, peran in PENGGUNA:
        print(f"  {email:28} {peran:12} {nama}")
    if tanpa_ruas:
        print(f"  {tanpa_ruas} laporan tidak cocok ke ruas (> 15 m); impor ruas OSM Bandung agar tampil di peta.")


if __name__ == "__main__":
    main()
