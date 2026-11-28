"""Tes integrasi worker: butuh PostGIS + MinIO (`docker compose up -d db minio`), env ke localhost."""
import os as _os

_os.environ.pop("GEMINI_API_KEY", None)  # tes tidak pernah memanggil Gemini sungguhan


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


@pytest.fixture(autouse=True)
def bersihkan_peristiwa():
    with psycopg.connect(tasks.DATABASE_URL) as c:
        (awal,) = c.execute("SELECT coalesce(max(id), 0) FROM peristiwa_sistem").fetchone()
    yield
    with psycopg.connect(tasks.DATABASE_URL) as c:
        c.execute("DELETE FROM peristiwa_sistem WHERE id > %s", (awal,))


def jalankan_laporan(monkeypatch, tmp_path, kondisi, deteksi, user_id=None):
    """Buat ruas + laporan sintetis, jalankan proses_laporan, kembalikan (rid, seg, hasil)."""
    monkeypatch.setattr(cv, "MODEL_DIR", str(tmp_path))  # tanpa model detector
    monkeypatch.setattr(cv, "deteksi_objek", lambda img: deteksi)
    rid = str(uuid.uuid4())
    key = f"mentah/{rid}"
    with psycopg.connect(tasks.DATABASE_URL) as c:
        seg = buat_ruas(c)
        c.execute(
            "INSERT INTO reports (id, sumber, user_id, geom) "
            "VALUES (%s, 'warga', %s, ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326))",
            (rid, user_id),
        )
        c.execute("INSERT INTO images (report_id, storage_path) VALUES (%s, %s)", (rid, f"s3://{BUCKET}/{key}"))
    img = np.random.default_rng(2).integers(0, 256, (48, 64, 3), dtype=np.uint8)
    data = cv2.imencode(".png", img)[1].tobytes()
    tasks.s3().put_object(BUCKET, key, io.BytesIO(data), len(data))
    return rid, seg, key, img, tasks.proses_laporan(rid, f"s3://{BUCKET}/{key}", kondisi)


def bersihkan(rid, seg):
    tasks.s3().remove_object(BUCKET, f"anon/{rid}.jpg")
    tasks.s3().remove_object(BUCKET, f"thumb/{rid}.jpg")
    with psycopg.connect(tasks.DATABASE_URL) as c:
        c.execute("DELETE FROM reports WHERE id = %s", (rid,))
        c.execute("DELETE FROM segment_scores WHERE segment_id = %s", (seg,))
        c.execute("DELETE FROM findings WHERE segment_id = %s", (seg,))
        c.execute("DELETE FROM segments WHERE id = %s", (seg,))


def test_proses_laporan_end_to_end(monkeypatch, tmp_path):
    rid, seg, key, img, hasil = jalankan_laporan(
        monkeypatch, tmp_path, ["sampah", "motor_parkir"], [cv.Deteksi("motor_parkir", (1, 2, 30, 40), 0.8)]
    )
    try:
        # label pelapor "motor_parkir" tidak menggandakan deteksi model
        assert hasil["segment_id"] == seg and hasil["jumlah_temuan"] == 2
        with pytest.raises(S3Error):
            tasks.s3().stat_object(BUCKET, key)  # asli sudah dihapus
        anon = tasks.s3().get_object(BUCKET, f"anon/{rid}.jpg").read()
        assert cv2.imdecode(np.frombuffer(anon, np.uint8), cv2.IMREAD_COLOR).std() < img.std() / 2
        with psycopg.connect(tasks.DATABASE_URL) as c:
            status, s, sp, utama = c.execute(
                "SELECT status, segment_id, skor_profil, accessibility_score FROM reports WHERE id = %s", (rid,)
            ).fetchone()
            assert (status, s) == ("verifikasi", seg)  # ada label pelapor → ditinjau relawan
            assert set(sp) == {"umum", "kursi_roda", "tunanetra", "lansia"} and utama == min(sp.values())
            assert c.execute(
                "SELECT storage_path, blurred FROM images WHERE report_id = %s", (rid,)
            ).fetchone() == (f"s3://{BUCKET}/anon/{rid}.jpg", True)
            assert sorted(
                c.execute(
                    "SELECT kelas, round(confidence::numeric, 1)::float FROM findings f JOIN images i ON i.id = f.image_id "
                    "WHERE i.report_id = %s",
                    (rid,),
                ).fetchall()
            ) == [("motor_parkir", 0.8), ("sampah", 0.6)]
            skor = dict(c.execute("SELECT profil, skor FROM segment_scores WHERE segment_id = %s", (seg,)).fetchall())
            assert skor == {k: pytest.approx(v, abs=0.06) for k, v in sp.items()}  # 1 laporan: ruas = laporan
            assert skor["tunanetra"] < skor["lansia"] < 100
    finally:
        bersihkan(rid, seg)


def test_tanpa_model_dan_tanpa_label_tidak_dapat_skor_100(monkeypatch, tmp_path):
    rid, seg, _, _, _ = jalankan_laporan(monkeypatch, tmp_path, [], [])
    try:
        with psycopg.connect(tasks.DATABASE_URL) as c:
            status, sp, utama, teks = c.execute(
                "SELECT status, skor_profil, accessibility_score, ai_summary FROM reports WHERE id = %s", (rid,)
            ).fetchone()
            assert status == "verifikasi" and sp is None and utama is None and teks.startswith("Menunggu penilaian")
            assert c.execute("SELECT count(*) FROM segment_scores WHERE segment_id = %s", (seg,)).fetchone()[0] == 0
    finally:
        bersihkan(rid, seg)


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


def test_ringkasan():
    t = [{"kelas": "motor_parkir"}, {"kelas": "motor_parkir"}, {"kelas": "pkl"}]
    assert tasks.ringkasan(t, 1.24, False) == "Terdeteksi 2 motor parkir dan 1 lapak PKL. Lebar bebas sekitar 1,2 m."
    assert tasks.ringkasan([], 3.0, True) == "Tidak ada halangan terdeteksi."
    assert tasks.ringkasan([{"kelas": "guiding_block"}], 0, True) == (
        "Tidak ada halangan terdeteksi. Fasilitas: 1 guiding block."
    )


def test_label_pelapor_disaring_dan_tidak_ganda():
    t = tasks.temuan_pelapor(["pkl", "pkl", "bukan_kelas", "sampah"], (10, 20), {"sampah"})
    assert t == [{"kelas": "pkl", "bbox": [0, 0, 20, 10], "confidence": 0.6, "keparahan": 2, "sumber": "pelapor"}]


def test_status_akhir():
    ai_yakin = {"kelas": "pkl", "confidence": 0.9}
    ai_ragu = {"kelas": "pkl", "confidence": 0.3}
    pelapor = {"kelas": "pkl", "confidence": 0.6, "sumber": "pelapor"}
    relawan = {"kelas": "pkl", "confidence": 1.0, "terverifikasi": True}
    assert tasks.status_akhir([ai_yakin], True) == "done"
    assert tasks.status_akhir([relawan], True) == "done"
    assert tasks.status_akhir([ai_yakin, ai_ragu], True) == "verifikasi"
    assert tasks.status_akhir([pelapor], True) == "verifikasi"
    assert tasks.status_akhir([], False) == "verifikasi"


def test_skor_laporan_abaikan_guiding_block():
    gb = {"kelas": "guiding_block", "keparahan": 1, "confidence": 0.9}
    motor = {"kelas": "motor_parkir", "keparahan": 2, "confidence": 0.9}
    assert tasks.skor_laporan([gb])["tunanetra"] == 100
    assert tasks.skor_laporan([gb, motor])["tunanetra"] < 100


def test_verifikasi_relawan_setuju_dan_tolak(monkeypatch, tmp_path):
    rid, seg, _, _, _ = jalankan_laporan(monkeypatch, tmp_path, ["pkl"], [])
    try:
        with psycopg.connect(tasks.DATABASE_URL) as c:
            assert c.execute("SELECT status FROM reports WHERE id = %s", (rid,)).fetchone() == ("verifikasi",)
        # relawan mengganti tanda pelapor dengan kondisi yang benar: trotoar tinggi tanpa ramp
        hasil = tasks.verifikasi_laporan(rid, "setuju", ["curb_tinggi"])
        assert hasil["status"] == "done" and hasil["penilaian"] == "sulit"
        with psycopg.connect(tasks.DATABASE_URL) as c:
            temuan = c.execute(
                "SELECT kelas, sumber, terverifikasi, confidence FROM findings f JOIN images i ON i.id = f.image_id "
                "WHERE i.report_id = %s", (rid,)).fetchall()
            assert temuan == [("curb_tinggi", "relawan", True, 1.0)]  # tanda pelapor "pkl" diganti
            sp, rinci = c.execute("SELECT skor_profil, rincian_skor FROM reports WHERE id = %s", (rid,)).fetchone()
            assert sp["kursi_roda"] <= 49 and rinci["profil"]["kursi_roda"]["batas"] == 49
            assert rinci["temuan"][0]["penalti"]["kursi_roda"] == 8.0  # bobot 4 × keparahan 2 × 1,0
        assert tasks.verifikasi_laporan(rid, "tolak")["status"] == "ditolak"
        with psycopg.connect(tasks.DATABASE_URL) as c:
            # laporan ditolak tidak lagi ikut skor ruas
            assert c.execute("SELECT count(*) FROM segment_scores WHERE segment_id = %s", (seg,)).fetchone()[0] == 0
    finally:
        bersihkan(rid, seg)


def test_gemini_menambah_deteksi_alasan_dan_notifikasi(monkeypatch, tmp_path):
    akun = None
    with psycopg.connect(tasks.DATABASE_URL) as c:
        (akun,) = c.execute(
            "INSERT INTO users (role, email, full_name, notif_status) VALUES ('citizen', %s, 'Uji Gemini', true) "
            "RETURNING id", (f"gemini-{uuid.uuid4().hex[:6]}@jalurkita.test",)).fetchone()
    monkeypatch.setattr(tasks.cv, "privasi_presisi", lambda: True)
    monkeypatch.setattr(tasks.gemini, "deteksi", lambda img: {
        "trotoar_terlihat": True, "ringkasan": "Motor menutup trotoar.", "lebar_bebas_m": 0.8, "model": "gemini-uji",
        "deteksi": [{"kelas": "motor_parkir", "bbox": [1, 2, 30, 40], "confidence": 0.9, "keparahan": 3,
                     "alasan": "Tiga motor parkir di trotoar."}]})
    monkeypatch.setattr(tasks.gemini, "penjelasan", lambda data: f"Hambatan {data['komponen']['Hambatan']}.")
    rid, seg, _, _, hasil = jalankan_laporan(monkeypatch, tmp_path, [], [], user_id=akun)
    try:
        with psycopg.connect(tasks.DATABASE_URL) as c:
            status, ringkas, penj, model, lebar, est = c.execute(
                "SELECT status, ai_summary, penjelasan, model_ai, lebar_bebas_m, lebar_estimasi FROM reports "
                "WHERE id = %s", (rid,)).fetchone()
            assert status == "done" and ringkas == "Motor menutup trotoar." and model == "gemini-uji"
            assert penj.startswith("Hambatan ") and "/25" in penj
            assert lebar == pytest.approx(0.8) and est is True  # perkiraan AI, bukan ukuran
            assert c.execute("SELECT alasan FROM findings f JOIN images i ON i.id = f.image_id WHERE i.report_id = %s",
                             (rid,)).fetchone() == ("Tiga motor parkir di trotoar.",)
            assert c.execute("SELECT jenis FROM notifikasi WHERE report_id = %s", (rid,)).fetchall() == [
                ("analisis_selesai",)]
            assert tasks.s3().stat_object(BUCKET, f"thumb/{rid}.jpg").size > 0
    finally:
        bersihkan(rid, seg)
        with psycopg.connect(tasks.DATABASE_URL) as c:
            c.execute("DELETE FROM users WHERE id = %s", (akun,))


def test_foto_buram_total_tidak_dikirim_ke_gemini(monkeypatch, tmp_path):
    """Tanpa model wajah/plat seluruh foto diburamkan; mengirimnya ke AI hanya menghasilkan "tidak ada trotoar"."""
    monkeypatch.setattr(tasks.gemini, "deteksi", lambda img: pytest.fail("foto buram total tidak boleh dikirim"))
    rid, seg, _, _, _ = jalankan_laporan(monkeypatch, tmp_path, [], [])
    bersihkan(rid, seg)
