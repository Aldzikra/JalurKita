"""Tes integrasi: butuh PostGIS + MinIO (`docker compose up -d db minio`), env ke localhost."""

import io
import os
from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL", "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita"
)
os.environ.setdefault("S3_ENDPOINT", "localhost:9000")

from app import main

try:
    psycopg.connect(main.DATABASE_URL, connect_timeout=2).close()
    main.s3()
except Exception:  # noqa: BLE001 - apa pun yang gagal di sini berarti layanan uji tidak ada
    pytest.skip("PostGIS / MinIO tidak terjangkau", allow_module_level=True)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        main.celery, "send_task", lambda *a, **k: SimpleNamespace(id="job-uji")
    )
    return TestClient(main.app)


def kirim(client, **form):
    return client.post(
        "/v1/reports",
        files={"foto": ("a.jpg", b"\xff\xd8bukan-foto", "image/jpeg")},
        data={"lat": -6.2, "lon": 106.8, **form},
    )


def test_laporan_tersimpan_dengan_geom_lon_lat(client):
    r = kirim(client, sumber="dashcam")
    assert r.status_code == 202, r.text
    rid = r.json()["report_id"]
    with psycopg.connect(main.DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT r.sumber, r.status, ST_X(r.geom), ST_Y(r.geom), ST_SRID(r.geom), i.storage_path, i.blurred "
            "FROM reports r JOIN images i ON i.report_id = r.id WHERE r.id = %s",
            (rid,),
        ).fetchone()
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))
    assert row[:5] == ("dashcam", "queued", 106.8, -6.2, 4326)
    assert row[5] == f"s3://{main.S3_BUCKET}/mentah/{rid}" and row[6] is False
    obj = main.s3().get_object(main.S3_BUCKET, f"mentah/{rid}")
    assert obj.read() == b"\xff\xd8bukan-foto"
    main.s3().remove_object(main.S3_BUCKET, f"mentah/{rid}")


def test_input_salah_ditolak(client):
    assert kirim(client, lat=95).status_code == 422
    assert kirim(client, sumber="drone").status_code == 422


@pytest.fixture
def ruas_bertemuan():
    """Satu ruas + laporan + temuan + skor sintetis di sekitar (106.8, -6.2)."""
    with psycopg.connect(main.DATABASE_URL) as conn:
        seg = conn.execute(
            "INSERT INTO segments (kota, nama, geom, panjang_m) VALUES "
            "('uji', 'Jl. Uji', ST_GeomFromText('LINESTRING(106.8 -6.2, 106.801 -6.2)', 4326), 110) "
            "RETURNING id"
        ).fetchone()[0]
        uid = conn.execute(
            "INSERT INTO users (role, email, full_name, avatar_url) VALUES "
            "('warga', %s, 'Uji Pelapor', '/avatars/uji.svg') RETURNING id",
            (f"uji-{seg}@jalurkita.test",),
        ).fetchone()[0]
        rid = conn.execute(
            "INSERT INTO reports (sumber, status, segment_id, user_id, accessibility_score, ai_summary, geom) "
            "VALUES ('warga', 'done', %s, %s, 42, 'Ringkasan uji', "
            "ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326)) RETURNING id",
            (seg, uid),
        ).fetchone()[0]
        foto = f"anon/{rid}.jpg"
        main.s3().put_object(main.S3_BUCKET, foto, io.BytesIO(b"jpeg-anon"), 9)
        img = conn.execute(
            "INSERT INTO images (report_id, storage_path, blurred) VALUES (%s, %s, true) "
            "RETURNING id",
            (rid, f"s3://{main.S3_BUCKET}/{foto}"),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO findings (image_id, segment_id, kelas, bbox, confidence, geom) VALUES "
            "(%s, %s, 'pkl', '{0,0,1,1}', 0.9, ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326))",
            (img, seg),
        )
        conn.execute(
            "INSERT INTO segment_scores (segment_id, profil, skor, kategori) VALUES "
            "(%s, 'kursi_roda', 62.5, 'perhatian'), (%s, 'lansia', 80, 'aman')",
            (seg, seg),
        )
    yield seg
    main.s3().remove_object(main.S3_BUCKET, foto)
    with psycopg.connect(main.DATABASE_URL) as conn:
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))
        conn.execute("DELETE FROM segment_scores WHERE segment_id = %s", (seg,))
        conn.execute("DELETE FROM segments WHERE id = %s", (seg,))
        conn.execute("DELETE FROM users WHERE id = %s", (uid,))


def test_findings_dalam_bbox(client, ruas_bertemuan):
    r = client.get("/v1/findings", params={"bbox": "106.79,-6.21,106.81,-6.19"})
    assert r.status_code == 200
    t = [f for f in r.json() if f["segment_id"] == ruas_bertemuan]
    assert len(t) == 1 and t[0]["kelas"] == "pkl" and t[0]["lon"] == 106.8005
    assert all(
        f["kelas"] == "pkl"
        for f in client.get(
            "/v1/findings", params={"bbox": "106.79,-6.21,106.81,-6.19", "kelas": "pkl"}
        ).json()
    )
    luar = client.get("/v1/findings", params={"bbox": "0,0,1,1"}).json()
    assert all(f["segment_id"] != ruas_bertemuan for f in luar)
    assert client.get("/v1/findings", params={"bbox": "1,2,3"}).status_code == 422
    assert client.get("/v1/findings", params={"bbox": "5,0,1,1"}).status_code == 422


def test_segments_geojson_dengan_skor(client, ruas_bertemuan):
    fc = client.get(
        "/v1/segments", params={"bbox": "106.79,-6.21,106.81,-6.19", "profil": "lansia"}
    ).json()
    f = next(f for f in fc["features"] if f["id"] == ruas_bertemuan)
    assert f["geometry"]["coordinates"][0] == [106.8, -6.2]
    assert f["properties"]["skor"] == 80 and f["properties"]["kategori"] == "aman"
    # default hanya ruas yang sudah diaudit untuk profil itu; semua=true ikut ruas tanpa skor
    bbox = "106.79,-6.21,106.81,-6.19"
    fc = client.get("/v1/segments", params={"bbox": bbox, "profil": "tunanetra"}).json()
    assert all(f["id"] != ruas_bertemuan for f in fc["features"])
    fc = client.get("/v1/segments", params={"bbox": bbox, "profil": "tunanetra", "semua": True}).json()
    assert next(f for f in fc["features"] if f["id"] == ruas_bertemuan)["properties"]["skor"] is None


def test_skor_ruas(client, ruas_bertemuan):
    j = client.get(f"/v1/segments/{ruas_bertemuan}/score").json()
    assert [s["profil"] for s in j["skor"]] == ["kursi_roda", "lansia"]
    assert j["temuan"] == [{"kelas": "pkl", "jumlah": 1}]
    j = client.get(
        f"/v1/segments/{ruas_bertemuan}/score", params={"profil": "kursi_roda"}
    ).json()
    assert j["skor"][0]["skor"] == 62.5 and len(j["skor"]) == 1
    assert (
        client.get(
            f"/v1/segments/{ruas_bertemuan}/score", params={"profil": "anak"}
        ).status_code
        == 422
    )
    assert client.get("/v1/segments/999999999/score").status_code == 404


def test_laporan_terbaru_dan_foto(client, ruas_bertemuan):
    rows = client.get("/v1/reports", params={"limit": 50}).json()
    lap = next(r for r in rows if r["segment_id"] == ruas_bertemuan)
    assert lap["nama"] == "Jl. Uji" and lap["accessibility_score"] == 42 and lap["kelas"] == ["pkl"]
    assert lap["reporter_name"] == "Uji Pelapor" and lap["ai_summary"] == "Ringkasan uji"
    assert lap["ada_foto"] is True and lap["status"] == "done"
    r = client.get(f"/v1/reports/{lap['id']}/foto")
    assert r.status_code == 200 and r.content == b"jpeg-anon"
    assert r.headers["content-type"] == "image/jpeg"
    assert (
        client.get("/v1/reports/00000000-0000-0000-0000-000000000000/foto").status_code
        == 404
    )
    assert client.get("/v1/reports", params={"limit": 0}).status_code == 422


def test_foto_mentah_tidak_dilayani(client):
    r = kirim(client)
    assert client.get(f"/v1/reports/{r.json()['report_id']}/foto").status_code == 404
    rid = r.json()["report_id"]
    main.s3().remove_object(main.S3_BUCKET, f"mentah/{rid}")
    with psycopg.connect(main.DATABASE_URL) as conn:
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))


def test_statistik(client, ruas_bertemuan):
    st = client.get("/v1/stats").json()
    assert st["total"] >= 1 and st["hari_ini"] >= 1 and st["selesai"] >= 1
    assert len(st["harian"]) == 7 and st["harian"][-1]["jumlah"] >= 1
    assert st["ruas_diaudit"] >= 1 and st["perhatian"] >= 1
    assert any(
        t["segment_id"] == ruas_bertemuan and t["laporan"] == 1 for t in st["terburuk"]
    )
    assert st["sorotan"]["hari_ini"] is True and st["sorotan"]["terbaik"] is not None
    for b in (st["sorotan"]["terbaik"], st["sorotan"]["terburuk"]):
        assert b is None or {"id", "accessibility_score", "reporter_name", "ai_summary"} <= b.keys()


def test_pengguna_profil_peringkat_dan_anonim(client, ruas_bertemuan):
    email = f"uji-{ruas_bertemuan}@jalurkita.test"
    uid = client.get("/v1/users/lookup", params={"email": email.upper()}).json()["id"]
    assert client.get("/v1/users/lookup", params={"email": "tidak@ada.test"}).status_code == 404
    prof = client.get(f"/v1/users/{uid}").json()
    assert prof["full_name"] == "Uji Pelapor" and prof["ruas_dilaporkan"] == 1 and prof["peringkat"] >= 1
    assert any(u["id"] == uid for u in client.get("/v1/users/leaderboard", params={"limit": 100}).json())

    # memilih anonim: nama, avatar, dan id disembunyikan di laporan & papan peringkat
    assert client.patch(f"/v1/users/{uid}", json={"show_name": False}).status_code == 200
    lap = next(r for r in client.get("/v1/reports", params={"user_id": uid}).json())
    assert lap["reporter_name"] is None and lap["reporter_avatar"] is None and lap["reporter_id"] is None
    papan = client.get("/v1/users/leaderboard", params={"limit": 100}).json()
    assert all(u["id"] != uid for u in papan)
    assert client.get("/v1/users/00000000-0000-0000-0000-000000000000").status_code == 404


def test_laporan_dengan_user_tidak_dikenal_ditolak(client):
    r = kirim(client, user_id="00000000-0000-0000-0000-000000000000")
    assert r.status_code == 422


def id_pelapor_uji(ruas):
    with psycopg.connect(main.DATABASE_URL) as conn:
        return str(conn.execute(
            "SELECT id FROM users WHERE email = %s", (f"uji-{ruas}@jalurkita.test",)
        ).fetchone()[0])


def test_detail_laporan_dan_hak_hapus(client, ruas_bertemuan):
    uid = id_pelapor_uji(ruas_bertemuan)
    rid = client.get("/v1/reports", params={"user_id": uid}).json()[0]["id"]
    d = client.get(f"/v1/reports/{rid}").json()
    assert d["nama"] == "Jl. Uji" and d["temuan"][0]["kelas"] == "pkl" and d["bisa_hapus"] is False
    assert [s["profil"] for s in d["skor_ruas"]] == ["kursi_roda", "lansia"]
    assert client.get(f"/v1/reports/{rid}", params={"viewer": uid}).json()["bisa_hapus"] is True
    assert client.get("/v1/reports/00000000-0000-0000-0000-000000000000").status_code == 404


def test_hapus_laporan_hanya_pemilik(client, ruas_bertemuan):
    uid = id_pelapor_uji(ruas_bertemuan)
    rid = client.get("/v1/reports", params={"user_id": uid}).json()[0]["id"]
    lain = "00000000-0000-0000-0000-000000000000"
    assert client.delete(f"/v1/reports/{rid}", params={"user_id": lain}).status_code == 404
    assert client.delete(f"/v1/reports/{rid}", params={"user_id": uid}).status_code == 204
    assert client.get(f"/v1/reports/{rid}").status_code == 404
    assert client.get(f"/v1/reports/{rid}/foto").status_code == 404
    with psycopg.connect(main.DATABASE_URL) as conn:
        # satu-satunya laporan ruas hilang → ruas kembali "belum diaudit", poin pelapor dihitung ulang
        assert conn.execute(
            "SELECT count(*) FROM segment_scores WHERE segment_id = %s", (ruas_bertemuan,)
        ).fetchone()[0] == 0
        assert conn.execute("SELECT total_reports FROM users WHERE id = %s", (uid,)).fetchone()[0] == 0


def test_kirim_dengan_nama_jalan_dan_kondisi(client, monkeypatch):
    dikirim = {}
    monkeypatch.setattr(main.celery, "send_task", lambda nama, args: dikirim.update(args=args) or SimpleNamespace(id="j"))
    r = client.post("/v1/reports", files={"foto": ("a.jpg", b"\xff\xd8x", "image/jpeg")},
                    data={"lat": -6.2, "lon": 106.8, "road_name": "  Jln. Dago ", "kondisi": ["pkl", "sampah"]})
    assert r.status_code == 202, r.text
    rid = r.json()["report_id"]
    assert dikirim["args"][2] == ["pkl", "sampah"]
    with psycopg.connect(main.DATABASE_URL) as conn:
        assert conn.execute("SELECT road_name FROM reports WHERE id = %s", (rid,)).fetchone()[0] == "Jln. Dago"
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))
    main.s3().remove_object(main.S3_BUCKET, f"mentah/{rid}")
    assert kirim(client, kondisi="terbang").status_code == 422


def test_antrean_mati_laporan_ditandai_gagal(client, monkeypatch):
    def gagal(*a, **k):
        raise ConnectionError("redis mati")

    monkeypatch.setattr(main.celery, "send_task", gagal)
    r = kirim(client)
    assert r.status_code == 503
    with psycopg.connect(main.DATABASE_URL) as conn:
        rid, status = conn.execute(
            "SELECT id, status FROM reports ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        assert status == "failed"
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))


def test_laporan_dalam_bbox(client, ruas_bertemuan):
    dalam = client.get("/v1/reports", params={"bbox": "106.79,-6.21,106.81,-6.19", "limit": 500}).json()
    assert any(r["nama"] == "Jl. Uji" for r in dalam)
    assert all(r["nama"] != "Jl. Uji" for r in client.get("/v1/reports", params={"bbox": "0,0,1,1"}).json())


def test_laporan_duplikat_jadi_konfirmasi(client, ruas_bertemuan):
    """Laporan kedua ≤ 15 m & < 30 menit tidak membuat laporan baru, foto tidak disimpan."""
    uid = id_pelapor_uji(ruas_bertemuan)
    lama = client.get("/v1/reports", params={"user_id": uid}).json()[0]["id"]
    with psycopg.connect(main.DATABASE_URL) as conn:
        sebelum = conn.execute("SELECT count(*) FROM reports").fetchone()[0]
    # titik laporan fixture (106.8005, -6.2), digeser ~5 m
    r = client.post("/v1/reports", files={"foto": ("a.jpg", b"\xff\xd8x", "image/jpeg")},
                    data={"lat": -6.20004, "lon": 106.8005, "user_id": uid})
    assert r.status_code == 409
    assert r.json()["report_id"] == lama and "Laporan serupa" in r.json()["detail"]
    with psycopg.connect(main.DATABASE_URL) as conn:
        assert conn.execute("SELECT count(*) FROM reports").fetchone()[0] == sebelum
    # pemilik laporan mengirim ulang: tidak dihitung sebagai konfirmasi
    assert client.get(f"/v1/reports/{lama}").json()["konfirmasi"] == 0
    # warga lain (anonim) mengonfirmasi
    client.post("/v1/reports", files={"foto": ("a.jpg", b"\xff\xd8x", "image/jpeg")},
                data={"lat": -6.20004, "lon": 106.8005})
    assert client.get(f"/v1/reports/{lama}").json()["konfirmasi"] == 1


def test_bukan_duplikat_bila_jauh_atau_lama(client, ruas_bertemuan):
    with psycopg.connect(main.DATABASE_URL) as conn:
        conn.execute("UPDATE reports SET created_at = now() - interval '31 minutes' WHERE segment_id = %s",
                     (ruas_bertemuan,))
    with psycopg.connect(main.DATABASE_URL) as conn:
        assert main.laporan_serupa(conn, 106.8005, -6.2) is None  # sudah lewat 30 menit
        conn.execute("UPDATE reports SET created_at = now() WHERE segment_id = %s", (ruas_bertemuan,))
        assert main.laporan_serupa(conn, 106.8005, -6.2) is not None
        assert main.laporan_serupa(conn, 106.8008, -6.2) is None  # ~33 m


def test_ubah_profil_dan_privasi(client, ruas_bertemuan):
    uid = id_pelapor_uji(ruas_bertemuan)
    r = client.patch(f"/v1/users/{uid}", json={"username": "uji.pelapor", "bio": "  Suka jalan kaki  ",
                                                "show_avatar": False, "notif_mingguan": True})
    assert r.status_code == 200, r.text
    p = client.get(f"/v1/users/{uid}").json()
    assert p["username"] == "uji.pelapor" and p["bio"] == "Suka jalan kaki" and p["notif_mingguan"] is True
    assert p["laporan_bulan_ini"] == 1 and p["akurasi"] is None
    # avatar disembunyikan di laporan publik, notifikasi tidak bocor di papan peringkat
    lap = client.get("/v1/reports", params={"user_id": uid}).json()[0]
    assert lap["reporter_name"] == "Uji Pelapor" and lap["reporter_avatar"] is None
    papan = next(u for u in client.get("/v1/users/leaderboard", params={"limit": 100}).json() if u["id"] == uid)
    assert papan["avatar_url"] is None and "notif_status" not in papan
    assert client.patch(f"/v1/users/{uid}", json={"username": "X!"}).status_code == 422
    assert client.patch(f"/v1/users/{uid}", json={}).status_code == 422


def test_username_unik(client, ruas_bertemuan):
    uid = id_pelapor_uji(ruas_bertemuan)
    with psycopg.connect(main.DATABASE_URL) as conn:
        lain = conn.execute("INSERT INTO users (role, email, username) VALUES ('warga', %s, 'sudah.ada') "
                            "RETURNING id", (f"lain-{ruas_bertemuan}@jalurkita.test",)).fetchone()[0]
    try:
        assert client.patch(f"/v1/users/{uid}", json={"username": "Sudah.Ada"}).status_code == 422  # pola huruf kecil
        assert client.patch(f"/v1/users/{uid}", json={"username": "sudah.ada"}).status_code == 409
    finally:
        with psycopg.connect(main.DATABASE_URL) as conn:
            conn.execute("DELETE FROM users WHERE id = %s", (lain,))


def test_avatar_dienkode_ulang_tanpa_exif(client, ruas_bertemuan):
    from PIL import Image

    uid = id_pelapor_uji(ruas_bertemuan)
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x8825] = {2: (6, 12, 0)}  # GPSInfo palsu
    Image.new("RGB", (600, 400), (200, 100, 50)).save(buf, "JPEG", exif=exif)
    r = client.post(f"/v1/users/{uid}/avatar", files={"foto": ("a.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text
    img = Image.open(io.BytesIO(client.get(f"/v1/users/{uid}/avatar").content))
    assert img.size == (256, 256) and not img.getexif()
    assert client.post(f"/v1/users/{uid}/avatar", files={"foto": ("a.txt", b"bukan", "text/plain")}).status_code == 415
    main.s3().remove_object(main.S3_BUCKET, f"avatar/{uid}.jpg")
