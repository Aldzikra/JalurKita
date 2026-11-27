"""Tes integrasi worker: butuh PostGIS + MinIO (`docker compose up -d db minio`), env ke localhost."""

import io
import os
import uuid

import cv2
import numpy as np
import psycopg
import pytest
from minio.error import S3Error

os.environ.setdefault(
    "DATABASE_URL", "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita"
)
os.environ.setdefault("S3_ENDPOINT", "localhost:9000")

import tasks
from pipeline import cv

BUCKET = "jalurkita-foto"

try:
    psycopg.connect(tasks.DATABASE_URL, connect_timeout=2).close()
    if not tasks.s3().bucket_exists(BUCKET):
        tasks.s3().make_bucket(BUCKET)
except Exception:  # noqa: BLE001 - apa pun yang gagal di sini berarti layanan uji tidak ada
    pytest.skip("PostGIS / MinIO tidak terjangkau", allow_module_level=True)

# ruas sintetis di sekitar (106.8, -6.2): 0,0001° ≈ 11 m
RUAS = "LINESTRING(106.8 -6.2, 106.801 -6.2)"


@pytest.fixture
def conn():
    with psycopg.connect(tasks.DATABASE_URL) as c:
        yield c
        c.rollback()


def buat_ruas(conn, wkt=RUAS, panjang=110.0) -> int:
    return conn.execute(
        "INSERT INTO segments (kota, geom, panjang_m) VALUES ('uji', ST_GeomFromText(%s, 4326), %s) RETURNING id",
        (wkt, panjang),
    ).fetchone()[0]


def test_map_matching_radius_15m(conn):
    dekat = buat_ruas(conn)
    jauh = buat_ruas(
        conn, "LINESTRING(106.8 -6.2001, 106.801 -6.2001)"
    )  # ~11 m ke selatan
    assert tasks.cocokkan_ruas(conn, 106.8005, -6.20001) == dekat  # ~1 m dari `dekat`
    assert (
        tasks.cocokkan_ruas(conn, 106.8005, -6.20009) == jauh
    )  # lebih dekat ke `jauh`
    assert tasks.cocokkan_ruas(conn, 106.8005, -6.2003) is None  # ~22 m dari `jauh`
    assert tasks.cocokkan_ruas(conn, 106.8005, -6.19990) == dekat  # ~11 m ke utara
    assert tasks.cocokkan_ruas(conn, 106.8005, -6.19980) is None  # ~22 m dari dekat


def test_lebar_sempit_hanya_bila_skala_terukur():
    hasil = {"deteksi": [], "lebar_bebas_m": 0.5, "estimasi": True}
    assert tasks.temuan_dari_hasil(hasil, (10, 20)) == []
    t = tasks.temuan_dari_hasil({**hasil, "estimasi": False}, (10, 20))
    assert t == [
        {
            "kelas": "lebar_sempit",
            "bbox": [0, 0, 20, 10],
            "confidence": 1.0,
            "keparahan": 3,
        }
    ]


def test_proses_laporan_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setattr(cv, "MODEL_DIR", str(tmp_path))  # tanpa model → buram penuh
    monkeypatch.setattr(
        cv,
        "deteksi_objek",
        lambda img: [cv.Deteksi("motor_parkir", (1, 2, 30, 40), 0.8)],
    )
    rid = str(uuid.uuid4())
    key = f"mentah/{rid}"
    with psycopg.connect(tasks.DATABASE_URL) as c:
        seg = buat_ruas(c)
        c.execute(
            "INSERT INTO reports (id, sumber, geom) VALUES (%s, 'warga', ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326))",
            (rid,),
        )
        c.execute(
            "INSERT INTO images (report_id, storage_path) VALUES (%s, %s)",
            (rid, f"s3://{BUCKET}/{key}"),
        )
    img = np.random.default_rng(2).integers(0, 256, (48, 64, 3), dtype=np.uint8)
    data = cv2.imencode(".png", img)[1].tobytes()
    tasks.s3().put_object(BUCKET, key, io.BytesIO(data), len(data))
    try:
        hasil = tasks.proses_laporan(rid, f"s3://{BUCKET}/{key}")
        assert hasil["segment_id"] == seg and hasil["jumlah_temuan"] == 1
        with pytest.raises(S3Error):
            tasks.s3().stat_object(BUCKET, key)  # asli sudah dihapus
        anon = tasks.s3().get_object(BUCKET, f"anon/{rid}.jpg").read()
        assert (
            cv2.imdecode(np.frombuffer(anon, np.uint8), cv2.IMREAD_COLOR).std()
            < img.std() / 2
        )
        with psycopg.connect(tasks.DATABASE_URL) as c:
            assert c.execute(
                "SELECT status, segment_id FROM reports WHERE id = %s", (rid,)
            ).fetchone() == ("done", seg)
            assert c.execute(
                "SELECT storage_path, blurred FROM images WHERE report_id = %s", (rid,)
            ).fetchone() == (f"s3://{BUCKET}/anon/{rid}.jpg", True)
            assert c.execute(
                "SELECT kelas, segment_id FROM findings f JOIN images i ON i.id = f.image_id "
                "WHERE i.report_id = %s",
                (rid,),
            ).fetchall() == [("motor_parkir", seg)]
            skor = dict(
                c.execute(
                    "SELECT profil, skor FROM segment_scores WHERE segment_id = %s",
                    (seg,),
                ).fetchall()
            )
            assert set(skor) == {"kursi_roda", "tunanetra", "lansia"}
            assert (
                skor["tunanetra"] < skor["lansia"] < 100
            )  # bobot motor: tunanetra 4, lansia 2
    finally:
        tasks.s3().remove_object(BUCKET, f"anon/{rid}.jpg")
        with psycopg.connect(tasks.DATABASE_URL) as c:
            c.execute("DELETE FROM reports WHERE id = %s", (rid,))
            c.execute("DELETE FROM segment_scores WHERE segment_id = %s", (seg,))
            c.execute("DELETE FROM findings WHERE segment_id = %s", (seg,))
            c.execute("DELETE FROM segments WHERE id = %s", (seg,))


def test_gambar_rusak_gagal_dan_asli_tetap_dihapus():
    rid = str(uuid.uuid4())
    key = f"mentah/{rid}"
    with psycopg.connect(tasks.DATABASE_URL) as c:
        c.execute(
            "INSERT INTO reports (id, sumber, geom) VALUES (%s, 'warga', ST_SetSRID(ST_MakePoint(0, 0), 4326))",
            (rid,),
        )
    tasks.s3().put_object(BUCKET, key, io.BytesIO(b"bukan gambar"), 12)
    with pytest.raises(ValueError):
        tasks.proses_laporan(rid, f"s3://{BUCKET}/{key}")
    with pytest.raises(S3Error):
        tasks.s3().stat_object(BUCKET, key)
    with psycopg.connect(tasks.DATABASE_URL) as c:
        assert c.execute(
            "SELECT status FROM reports WHERE id = %s", (rid,)
        ).fetchone() == ("failed",)
        c.execute("DELETE FROM reports WHERE id = %s", (rid,))


def test_ringkasan_dan_lencana():
    t = [{"kelas": "motor_parkir"}, {"kelas": "motor_parkir"}, {"kelas": "pkl"}]
    assert tasks.ringkasan(t, 1.24, False) == "Terdeteksi 2 motor parkir dan 1 lapak PKL. Lebar bebas sekitar 1,2 m."
    assert tasks.ringkasan([], 3.0, True) == "Tidak ada halangan terdeteksi."
    assert [tasks.lencana(p) for p in (0, 499, 500, 2000)] == [
        "Pejalan",
        "Pejalan",
        "Penjaga Trotoar",
        "Duta Aksesibilitas",
    ]


def test_skor_laporan_abaikan_guiding_block():
    gb = {"kelas": "guiding_block", "keparahan": 1, "confidence": 0.9}
    motor = {"kelas": "motor_parkir", "keparahan": 2, "confidence": 0.9}
    assert tasks.skor_laporan([gb]) == 100
    assert tasks.skor_laporan([gb, motor]) < 100
