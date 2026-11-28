"""Tes integrasi: butuh PostGIS + MinIO (`make infra`), env ke localhost (Makefile mengisinya)."""

import io
import os
import time
import uuid
from types import SimpleNamespace

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient
from PIL import Image

os.environ.setdefault("DATABASE_URL", "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita")
os.environ.setdefault("S3_ENDPOINT", "localhost:9000")

from app import auth, main  # noqa: E402

try:
    psycopg.connect(main.DATABASE_URL, connect_timeout=2).close()
    main.s3()
except Exception:  # noqa: BLE001 - apa pun yang gagal di sini berarti layanan uji tidak ada
    pytest.skip("PostGIS / MinIO tidak terjangkau", allow_module_level=True)

PW = "kata-sandi-uji-123"


def sql(q, args=()):
    with psycopg.connect(main.DATABASE_URL) as conn:
        cur = conn.execute(q, args)
        return cur.fetchall() if cur.description else None


@pytest.fixture(autouse=True)
def bersihkan_peristiwa():
    """Peristiwa monitoring yang dibuat tes tidak boleh tertinggal di dashboard admin."""
    (awal,) = sql("SELECT coalesce(max(id), 0) FROM peristiwa_sistem")[0]
    yield
    sql("DELETE FROM peristiwa_sistem WHERE id > %s", (awal,))


@pytest.fixture(autouse=True)
def bersihkan_batas():
    # rate limit login/register per IP berlaku lintas tes (IP TestClient sama)
    sql("DELETE FROM percobaan_login WHERE ip = 'testclient'")
    sql("DELETE FROM audit_log WHERE ip = 'testclient' AND aksi = 'auth.register'")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main.celery, "send_task", lambda *a, **k: SimpleNamespace(id="job-uji"))
    return TestClient(main.app)


@pytest.fixture
def buat_akun():
    dibuat = []

    def _buat(role="citizen", nama="Uji Pelapor"):
        email = f"uji-{uuid.uuid4().hex[:10]}@jalurkita.test"
        (uid,) = sql(
            "INSERT INTO users (role, email, password_hash, full_name) VALUES (%s, %s, %s, %s) RETURNING id",
            (role, email, auth.hash_password(PW), nama),
        )[0]
        dibuat.append(uid)
        return SimpleNamespace(id=uid, email=email)

    yield _buat
    for uid in dibuat:
        sql("DELETE FROM reports WHERE user_id = %s", (uid,))
        sql("DELETE FROM users WHERE id = %s", (uid,))


def masuk(client, akun) -> dict:
    r = client.post("/v1/auth/login", json={"email": akun.email, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def foto_jpeg(warna=(200, 100, 50), pola=False) -> bytes:
    img = Image.new("RGB", (320, 240), warna)
    if pola:  # gambar dengan struktur agar dHash bermakna
        for x in range(0, 320, 40):
            img.paste((20, 20, 20), (x, 0, x + 20, 240))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    return buf.getvalue()


def foto_unik() -> bytes:
    """Noise acak: dHash berbeda tiap panggilan, jadi tidak pernah dianggap duplikat foto lain."""
    buf = io.BytesIO()
    Image.frombytes("L", (64, 48), os.urandom(64 * 48)).save(buf, "JPEG")
    return buf.getvalue()


def titik_acak() -> dict:
    """Koordinat unik di laut selatan Jawa agar kiriman antar-tes tidak dianggap duplikat."""
    import random

    return {"lat": round(-9 - random.random(), 6), "lon": round(110 + random.random(), 6)}


def kirim(client, headers=None, foto=None, nama="a.jpg", mime="image/jpeg", **form):
    return client.post(
        "/v1/reports",
        files={"foto": (nama, foto if foto is not None else foto_unik(), mime)},
        data={**titik_acak(), **form},
        headers=headers or {},
    )


@pytest.fixture
def ruas_bertemuan(buat_akun):
    """Ruas + laporan milik akun uji + temuan + skor sintetis di sekitar (106.8005, -6.2)."""
    akun = buat_akun()
    (seg,) = sql(
        "INSERT INTO segments (kota, nama, geom, panjang_m) VALUES "
        "('uji', 'Jl. Uji', ST_GeomFromText('LINESTRING(106.8 -6.2, 106.801 -6.2)', 4326), 110) RETURNING id"
    )[0]
    (rid,) = sql(
        "INSERT INTO reports (sumber, status, segment_id, user_id, accessibility_score, ai_summary, geom) "
        "VALUES ('warga', 'done', %s, %s, 42, 'Ringkasan uji', ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326)) "
        "RETURNING id",
        (seg, akun.id),
    )[0]
    foto = f"anon/{rid}.jpg"
    main.s3().put_object(main.S3_BUCKET, foto, io.BytesIO(b"jpeg-anon"), 9)
    (img,) = sql(
        "INSERT INTO images (report_id, storage_path, blurred) VALUES (%s, %s, true) RETURNING id",
        (rid, f"s3://{main.S3_BUCKET}/{foto}"),
    )[0]
    sql(
        "INSERT INTO findings (image_id, segment_id, kelas, bbox, confidence, geom) VALUES "
        "(%s, %s, 'pkl', '{0,0,1,1}', 0.9, ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326))",
        (img, seg),
    )
    sql(
        "INSERT INTO segment_scores (segment_id, profil, skor, kategori) VALUES "
        "(%s, 'kursi_roda', 62.5, 'perhatian'), (%s, 'lansia', 80, 'aman')",
        (seg, seg),
    )
    yield SimpleNamespace(seg=seg, rid=str(rid), akun=akun)
    main.s3().remove_object(main.S3_BUCKET, foto)
    sql("DELETE FROM reports WHERE id = %s", (rid,))
    sql("DELETE FROM segment_scores WHERE segment_id = %s", (seg,))
    sql("DELETE FROM segments WHERE id = %s", (seg,))


def hapus_laporan_uji(rid):
    main.s3().remove_object(main.S3_BUCKET, f"mentah/{rid}")
    sql("DELETE FROM reports WHERE id = %s", (rid,))


# ---------- laporan ----------


def test_laporan_tersimpan_dengan_geom_lon_lat(client):
    r = kirim(client, sumber="dashcam", lat=-6.25, lon=106.85)  # (lat, lon) di form → (lon, lat) di PostGIS
    assert r.status_code == 202, r.text
    rid = r.json()["report_id"]
    try:
        _cek_geom(rid)
    finally:
        hapus_laporan_uji(rid)


def _cek_geom(rid):
    row = sql(
        "SELECT r.sumber, r.status, round(ST_X(r.geom)::numeric, 1)::float, round(ST_Y(r.geom)::numeric, 1)::float, "
        "ST_SRID(r.geom), i.storage_path, i.blurred, r.user_id "
        "FROM reports r JOIN images i ON i.report_id = r.id WHERE r.id = %s",
        (rid,),
    )[0]
    assert row[:5] == ("dashcam", "queued", 106.9, -6.3, 4326)  # 106.85 / -6.25 dibulatkan 1 desimal
    assert row[5] == f"s3://{main.S3_BUCKET}/mentah/{rid}" and row[6] is False
    assert row[7] is None  # tanpa token = anonim
    assert main.s3().get_object(main.S3_BUCKET, f"mentah/{rid}").read()[:2] == b"\xff\xd8"


def test_pelapor_hanya_dari_jwt_bukan_dari_form(client, buat_akun):
    saya, orang_lain = buat_akun(), buat_akun()
    # user_id dari browser diabaikan; identitas dari token
    r = kirim(client, masuk(client, saya), user_id=str(orang_lain.id))
    assert r.status_code == 202, r.text
    assert sql("SELECT user_id FROM reports WHERE id = %s", (r.json()["report_id"],))[0][0] == saya.id
    hapus_laporan_uji(r.json()["report_id"])


def test_input_salah_ditolak(client):
    assert kirim(client, lat=95).status_code == 422
    assert kirim(client, sumber="drone").status_code == 422
    assert kirim(client, kondisi="terbang").status_code == 422


def test_findings_dalam_bbox(client, ruas_bertemuan):
    r = client.get("/v1/findings", params={"bbox": "106.79,-6.21,106.81,-6.19"})
    t = [f for f in r.json() if f["segment_id"] == ruas_bertemuan.seg]
    assert len(t) == 1 and t[0]["kelas"] == "pkl" and t[0]["lon"] == 106.8005
    assert client.get("/v1/findings", params={"bbox": "1,2,3"}).status_code == 422
    assert client.get("/v1/findings", params={"bbox": "5,0,1,1"}).status_code == 422


def test_segments_geojson_dengan_skor(client, ruas_bertemuan):
    bbox = "106.79,-6.21,106.81,-6.19"
    fc = client.get("/v1/segments", params={"bbox": bbox, "profil": "lansia"}).json()
    f = next(f for f in fc["features"] if f["id"] == ruas_bertemuan.seg)
    assert f["properties"]["skor"] == 80 and f["properties"]["kategori"] == "aman"
    fc = client.get("/v1/segments", params={"bbox": bbox, "profil": "tunanetra"}).json()
    assert all(f["id"] != ruas_bertemuan.seg for f in fc["features"])
    fc = client.get("/v1/segments", params={"bbox": bbox, "profil": "tunanetra", "semua": True}).json()
    assert next(f for f in fc["features"] if f["id"] == ruas_bertemuan.seg)["properties"]["skor"] is None


def test_laporan_terbaru_dan_foto(client, ruas_bertemuan):
    lap = next(r for r in client.get("/v1/reports", params={"limit": 500}).json() if r["id"] == ruas_bertemuan.rid)
    assert lap["nama"] == "Jl. Uji" and lap["accessibility_score"] == 42 and lap["kelas"] == ["pkl"]
    assert lap["reporter_name"] == "Uji Pelapor"
    r = client.get(f"/v1/reports/{lap['id']}/foto")
    assert r.status_code == 200 and r.content == b"jpeg-anon"
    assert client.get(f"/v1/reports/{uuid.uuid4()}/foto").status_code == 404


def test_foto_mentah_tidak_dilayani(client):
    rid = kirim(client).json()["report_id"]
    assert client.get(f"/v1/reports/{rid}/foto").status_code == 404
    hapus_laporan_uji(rid)


def test_statistik(client, ruas_bertemuan):
    st = client.get("/v1/stats").json()
    assert st["total"] >= 1 and len(st["harian"]) == 7 and st["perhatian"] >= 1
    assert any(t["segment_id"] == ruas_bertemuan.seg for t in st["terburuk"])


def test_kirim_dengan_nama_jalan_dan_kondisi(client, monkeypatch):
    dikirim = {}
    monkeypatch.setattr(main.celery, "send_task", lambda nama, args: dikirim.update(args=args) or SimpleNamespace(id="j"))
    r = kirim(client, road_name="  Jln. Dago ", kondisi=["pkl", "sampah"], lat=-6.3, lon=106.9)
    assert r.status_code == 202, r.text
    assert dikirim["args"][2] == ["pkl", "sampah"]
    assert sql("SELECT road_name FROM reports WHERE id = %s", (r.json()["report_id"],))[0][0] == "Jln. Dago"
    hapus_laporan_uji(r.json()["report_id"])


def test_antrean_mati_laporan_ditandai_gagal(client, monkeypatch):
    def gagal(*a, **k):
        raise ConnectionError("redis mati")

    monkeypatch.setattr(main.celery, "send_task", gagal)
    titik = titik_acak()
    r = kirim(client, **titik)
    assert r.status_code == 503
    # hanya laporan buatan tes ini (cocok koordinat), jangan pernah "laporan terbaru" sembarang
    ((rid, status),) = sql(
        "SELECT id, status FROM reports WHERE ST_Equals(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
        (titik["lon"], titik["lat"]),
    )
    assert status == "failed"
    sql("DELETE FROM reports WHERE id = %s", (rid,))


def test_laporan_dalam_bbox(client, ruas_bertemuan):
    dalam = client.get("/v1/reports", params={"bbox": "106.79,-6.21,106.81,-6.19", "limit": 500}).json()
    assert any(r["id"] == ruas_bertemuan.rid for r in dalam)
    assert all(r["id"] != ruas_bertemuan.rid for r in client.get("/v1/reports", params={"bbox": "0,0,1,1"}).json())


# ---------- duplikat ----------


def test_duplikat_lokasi_waktu_jadi_konfirmasi(client, ruas_bertemuan, buat_akun):
    pemilik = masuk(client, ruas_bertemuan.akun)
    jumlah = sql("SELECT count(*) FROM reports")[0][0]
    # pemilik mengirim ulang (~5 m): 409, tidak ada laporan baru, tidak dihitung konfirmasi
    r = kirim(client, pemilik, lat=-6.20004, lon=106.8005)
    assert r.status_code == 409 and r.json()["report_id"] == ruas_bertemuan.rid
    assert "Laporan serupa telah dikirim sebelumnya" in r.json()["detail"]
    assert sql("SELECT count(*) FROM reports")[0][0] == jumlah
    assert client.get(f"/v1/reports/{ruas_bertemuan.rid}").json()["konfirmasi"] == 0
    # warga lain: tercatat sekali sebagai konfirmasi
    lain = masuk(client, buat_akun())
    kirim(client, lain, lat=-6.20004, lon=106.8005)
    kirim(client, lain, lat=-6.20004, lon=106.8005)
    assert client.get(f"/v1/reports/{ruas_bertemuan.rid}").json()["konfirmasi"] == 1


def test_duplikat_waktu_dan_radius(ruas_bertemuan):
    with psycopg.connect(main.DATABASE_URL) as conn:
        conn.execute("UPDATE reports SET created_at = now() - interval '31 minutes' WHERE id = %s",
                     (ruas_bertemuan.rid,))
        assert main.laporan_serupa(conn, 106.8005, -6.2) is None  # lewat 30 menit
        conn.execute("UPDATE reports SET created_at = now() WHERE id = %s", (ruas_bertemuan.rid,))
        assert main.laporan_serupa(conn, 106.8005, -6.2) is not None
        assert main.laporan_serupa(conn, 106.8008, -6.2) is None  # ~33 m


def test_duplikat_foto_sama_walau_lewat_30_menit(client):
    """Foto identik dikirim ulang 50 m dari laporan lama (sudah 2 jam) → tetap duplikat (dHash)."""
    foto = foto_jpeg(pola=True)
    r = kirim(client, foto=foto, lat=-6.4, lon=107.0)
    assert r.status_code == 202, r.text
    rid = r.json()["report_id"]
    assert sql("SELECT phash FROM reports WHERE id = %s", (rid,))[0][0] is not None
    sql("UPDATE reports SET created_at = now() - interval '2 hours' WHERE id = %s", (rid,))
    try:
        assert kirim(client, foto=foto, lat=-6.4, lon=107.00045).status_code == 409  # ~50 m, foto sama
        lain = kirim(client, foto=foto_jpeg((10, 200, 90)), lat=-6.4, lon=107.00045)  # foto beda
        assert lain.status_code == 202
        hapus_laporan_uji(lain.json()["report_id"])
    finally:
        hapus_laporan_uji(rid)


def test_phash_stabil_dan_peka():
    a = main.phash(foto_jpeg(pola=True))
    b = main.phash(foto_jpeg(pola=True))
    c = main.phash(foto_jpeg((10, 200, 90)))
    assert a == b and a != c and main.phash(b"bukan gambar") is None


# ---------- detail, hapus, verifikasi ----------


def test_detail_hak_aksi_dari_jwt(client, ruas_bertemuan, buat_akun):
    rid = ruas_bertemuan.rid
    d = client.get(f"/v1/reports/{rid}").json()
    assert d["temuan"][0]["kelas"] == "pkl" and d["bisa_hapus"] is False and d["milik_saya"] is False
    assert client.get(f"/v1/reports/{rid}", headers=masuk(client, ruas_bertemuan.akun)).json()["bisa_hapus"] is True
    assert client.get(f"/v1/reports/{rid}", headers=masuk(client, buat_akun("admin"))).json()["bisa_hapus"] is True
    assert client.get(f"/v1/reports/{rid}", headers=masuk(client, buat_akun())).json()["bisa_hapus"] is False
    assert client.get(f"/v1/reports/{uuid.uuid4()}").status_code == 404


def test_hapus_laporan_butuh_pemilik(client, ruas_bertemuan, buat_akun):
    rid = ruas_bertemuan.rid
    assert client.delete(f"/v1/reports/{rid}").status_code == 401
    assert client.delete(f"/v1/reports/{rid}", headers=masuk(client, buat_akun())).status_code == 404
    assert client.delete(f"/v1/reports/{rid}", headers=masuk(client, ruas_bertemuan.akun)).status_code == 204
    assert client.get(f"/v1/reports/{rid}").status_code == 404
    assert sql("SELECT count(*) FROM segment_scores WHERE segment_id = %s", (ruas_bertemuan.seg,))[0][0] == 0
    assert sql("SELECT aksi FROM audit_log WHERE target = %s", (rid,)) == [("laporan.hapus",)]


def test_admin_boleh_menghapus_laporan_orang_lain(client, ruas_bertemuan, buat_akun):
    assert client.delete(f"/v1/reports/{ruas_bertemuan.rid}", headers=masuk(client, buat_akun("admin"))).status_code == 204


def test_verifikasi_hanya_relawan_dan_bukan_milik_sendiri(client, ruas_bertemuan, buat_akun, monkeypatch):
    rid = ruas_bertemuan.rid
    sql("UPDATE reports SET status = 'verifikasi' WHERE id = %s", (rid,))
    dipanggil = {}

    def kirim_tugas(nama, args):
        dipanggil.update(nama=nama, args=args)
        return SimpleNamespace(get=lambda timeout: {"report_id": rid, "status": "done"})

    monkeypatch.setattr(main.celery, "send_task", kirim_tugas)
    body = {"keputusan": "setuju", "kondisi": ["curb_tinggi"]}
    assert client.post(f"/v1/reports/{rid}/verifikasi", json=body).status_code == 401
    assert client.post(f"/v1/reports/{rid}/verifikasi", json=body, headers=masuk(client, buat_akun())).status_code == 403
    relawan = masuk(client, buat_akun("volunteer"))
    assert any(r["id"] == rid for r in client.get("/v1/verifikasi", headers=relawan).json())
    r = client.post(f"/v1/reports/{rid}/verifikasi", json=body, headers=relawan)
    assert r.status_code == 200, r.text
    assert dipanggil == {"nama": "verifikasi_laporan", "args": [rid, "setuju", ["curb_tinggi"]]}
    assert sql("SELECT keputusan FROM verifications v JOIN findings f ON f.id = v.finding_id "
               "JOIN images i ON i.id = f.image_id WHERE i.report_id = %s", (rid,)) == [("benar",)]
    # pemilik (walau relawan) tidak boleh memverifikasi laporannya sendiri
    sql("UPDATE users SET role = 'volunteer' WHERE id = %s", (ruas_bertemuan.akun.id,))
    sendiri = client.post(f"/v1/reports/{rid}/verifikasi", json=body, headers=masuk(client, ruas_bertemuan.akun))
    assert sendiri.status_code == 403


# ---------- auth ----------


def test_register_login_me(client):
    email = f"daftar-{uuid.uuid4().hex[:8]}@jalurkita.test"
    r = client.post("/v1/auth/register", json={"email": email.upper(), "password": PW, "full_name": "Warga Baru"})
    assert r.status_code == 201, r.text
    assert "jk_refresh" in r.cookies and "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()
    me = client.get("/v1/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()
    assert me["email"] == email and me["role"] == "citizen" and me["full_name"] == "Warga Baru"
    (hash_,) = sql("SELECT password_hash FROM users WHERE email = %s", (email,))[0]
    assert hash_.startswith("$argon2id$") and PW not in hash_
    assert client.post("/v1/auth/register", json={"email": email, "password": PW, "full_name": "X Y"}).status_code == 409
    assert client.post("/v1/auth/register", json={"email": "a@b.co", "password": "pendek", "full_name": "X Y"}).status_code == 422
    sql("DELETE FROM users WHERE email = %s", (email,))


def test_login_salah_dan_penguncian_brute_force(client, buat_akun):
    akun = buat_akun()
    for _ in range(auth.MAKS_GAGAL_EMAIL):
        r = client.post("/v1/auth/login", json={"email": akun.email, "password": "salah-salah"})
        assert r.status_code == 401 and r.json()["detail"] == "Email atau kata sandi salah"
    # sudah 5 gagal: bahkan kata sandi benar ditolak sementara
    r = client.post("/v1/auth/login", json={"email": akun.email, "password": PW})
    assert r.status_code == 429 and "Retry-After" in r.headers
    # email tak terdaftar mendapat pesan yang sama (tidak membocorkan akun)
    r = client.post("/v1/auth/login", json={"email": "tidak-ada@jalurkita.test", "password": "x"})
    assert r.status_code == 401 and r.json()["detail"] == "Email atau kata sandi salah"
    assert ("auth.login_gagal",) in sql("SELECT aksi FROM audit_log WHERE user_id = %s", (akun.id,))


def test_endpoint_privat_tanpa_token_ditolak(client):
    for metode, url in [("get", "/v1/me"), ("patch", "/v1/me"), ("post", "/v1/me/avatar"), ("get", "/v1/me/reports"),
                        ("get", "/v1/auth/sessions"), ("post", "/v1/auth/logout-all"), ("get", "/v1/verifikasi"),
                        ("get", "/v1/admin/audit")]:
        assert getattr(client, metode)(url).status_code == 401, url


def test_validasi_jwt_signature_exp_issuer(client, buat_akun):
    akun = buat_akun()
    sah = masuk(client, akun)["Authorization"][7:]
    klaim = jwt.decode(sah, auth.SECRET, algorithms=["HS256"], issuer=auth.ISSUER)
    palsu = {
        "signature": jwt.encode(klaim, "kunci-lain-" * 4, algorithm="HS256"),
        "kedaluwarsa": jwt.encode({**klaim, "exp": int(time.time()) - 5}, auth.SECRET, algorithm="HS256"),
        "issuer": jwt.encode({**klaim, "iss": "penyerang"}, auth.SECRET, algorithm="HS256"),
        "alg none": jwt.encode(klaim, None, algorithm="none"),
        "bukan access": jwt.encode({**klaim, "typ": "refresh"}, auth.SECRET, algorithm="HS256"),
    }
    for nama, t in palsu.items():
        assert client.get("/v1/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401, nama
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {sah}"}).status_code == 200


def test_refresh_rotasi_dan_deteksi_token_dicuri(client, buat_akun):
    akun = buat_akun()
    masuk(client, akun)
    lama = client.cookies.get("jk_refresh")
    r = client.post("/v1/auth/refresh")
    assert r.status_code == 200 and client.cookies.get("jk_refresh") != lama  # dirotasi
    baru = client.cookies.get("jk_refresh")
    # token lama dipakai lagi setelah masa grasi → dianggap dicuri, sesi dicabut
    sql("UPDATE sesi SET terakhir_dipakai = now() - interval '1 minute' WHERE user_id = %s", (akun.id,))
    pencuri = TestClient(main.app, cookies={"jk_refresh": lama})
    assert pencuri.post("/v1/auth/refresh").status_code == 401
    korban = TestClient(main.app, cookies={"jk_refresh": baru})
    assert korban.post("/v1/auth/refresh").status_code == 401  # sesi ikut dicabut
    assert ("auth.refresh_dipakai_ulang",) in sql("SELECT aksi FROM audit_log WHERE user_id = %s", (akun.id,))


def test_refresh_bersamaan_dalam_masa_grasi_tidak_mencabut(client, buat_akun):
    masuk(client, buat_akun())
    lama = client.cookies.get("jk_refresh")
    assert client.post("/v1/auth/refresh").status_code == 200
    tab_lain = TestClient(main.app, cookies={"jk_refresh": lama})
    assert tab_lain.post("/v1/auth/refresh").status_code == 200  # < 10 detik: aman
    assert client.post("/v1/auth/refresh").status_code == 200


def test_logout_mencabut_access_token(client, buat_akun):
    h = masuk(client, buat_akun())
    assert client.get("/v1/me", headers=h).status_code == 200
    assert client.post("/v1/auth/logout").status_code == 204
    assert client.get("/v1/me", headers=h).status_code == 401  # langsung tidak berlaku
    assert client.post("/v1/auth/refresh").status_code == 401


def test_sesi_per_perangkat_dan_logout_semua(client, buat_akun):
    akun = buat_akun()
    hp = TestClient(main.app, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile"})
    laptop = TestClient(main.app, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Firefox/133.0"})
    h_hp, h_laptop = masuk(hp, akun), masuk(laptop, akun)
    sesi = hp.get("/v1/auth/sessions", headers=h_hp).json()
    assert {s["perangkat"] for s in sesi} == {"Chrome di Android", "Firefox di Windows"}
    assert [s["perangkat_ini"] for s in sesi if s["perangkat"] == "Chrome di Android"] == [True]
    # cabut sesi laptop dari HP
    id_laptop = next(s["id"] for s in sesi if s["perangkat"] == "Firefox di Windows")
    assert hp.delete(f"/v1/auth/sessions/{id_laptop}", headers=h_hp).status_code == 204
    assert laptop.get("/v1/me", headers=h_laptop).status_code == 401
    # logout semua
    assert hp.post("/v1/auth/logout-all", headers=h_hp).status_code == 204
    assert hp.get("/v1/me", headers=h_hp).status_code == 401


def test_rbac_admin(client, buat_akun):
    warga, admin, super_ = buat_akun(), buat_akun("admin"), buat_akun("super_admin")
    h_warga, h_admin, h_super = masuk(client, warga), masuk(client, admin), masuk(client, super_)
    assert client.get("/v1/admin/audit", headers=h_warga).status_code == 403
    assert client.get("/v1/admin/audit", headers=h_admin).status_code == 200
    body = {"role": "volunteer"}
    assert client.patch(f"/v1/admin/users/{warga.id}/role", json=body, headers=h_admin).status_code == 403
    assert client.patch(f"/v1/admin/users/{warga.id}/role", json=body, headers=h_super).status_code == 200
    assert client.patch(f"/v1/admin/users/{super_.id}/role", json=body, headers=h_super).status_code == 409
    # peran baru langsung berlaku tanpa login ulang (dibaca dari DB, bukan dari token lama)
    assert client.get("/v1/verifikasi", headers=h_warga).status_code == 200


def test_lupa_password_tidak_membocorkan_akun(client, buat_akun):
    a = client.post("/v1/auth/forgot-password", json={"email": buat_akun().email})
    b = client.post("/v1/auth/forgot-password", json={"email": "tidak-ada@jalurkita.test"})
    assert a.status_code == b.status_code == 202 and a.json() == b.json()


# ---------- profil (/v1/me) ----------


def test_ubah_profil_dan_privasi(client, ruas_bertemuan):
    h = masuk(client, ruas_bertemuan.akun)
    r = client.patch("/v1/me", headers=h, json={"username": "uji.pelapor", "bio": "  Suka jalan kaki  ",
                                                 "show_avatar": False, "notif_mingguan": True})
    assert r.status_code == 200, r.text
    p = client.get("/v1/me", headers=h).json()
    assert p["username"] == "uji.pelapor" and p["bio"] == "Suka jalan kaki" and p["notif_mingguan"] is True
    assert p["laporan_bulan_ini"] == 1 and p["akurasi"] is None
    lap = next(r for r in client.get("/v1/me/reports", headers=h).json())
    assert lap["reporter_name"] == "Uji Pelapor" and lap["reporter_avatar"] is None
    assert client.patch("/v1/me", headers=h, json={"username": "X!"}).status_code == 422
    assert client.patch("/v1/me", headers=h, json={}).status_code == 422
    # endpoint lama yang menerima id dari browser sudah tidak ada
    assert client.patch(f"/v1/users/{ruas_bertemuan.akun.id}", json={"bio": "x"}).status_code == 405
    assert ("profil.ubah",) in sql("SELECT aksi FROM audit_log WHERE user_id = %s", (ruas_bertemuan.akun.id,))


def test_username_unik(client, buat_akun):
    a, b = buat_akun(), buat_akun()
    assert client.patch("/v1/me", headers=masuk(client, a), json={"username": f"u{a.id.hex[:8]}"}).status_code == 200
    assert client.patch("/v1/me", headers=masuk(client, b), json={"username": f"u{a.id.hex[:8]}"}).status_code == 409


def test_avatar_dienkode_ulang_tanpa_exif(client, buat_akun):
    akun = buat_akun()
    h = masuk(client, akun)
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x8825] = {2: (6, 12, 0)}  # GPSInfo palsu
    Image.new("RGB", (600, 400), (200, 100, 50)).save(buf, "JPEG", exif=exif)
    r = client.post("/v1/me/avatar", headers=h, files={"foto": ("a.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text
    img = Image.open(io.BytesIO(client.get(f"/v1/users/{akun.id}/avatar").content))
    assert img.size == (256, 256) and not img.getexif()
    assert client.post("/v1/me/avatar", headers=h, files={"foto": ("a.txt", b"bukan", "text/plain")}).status_code == 415
    main.s3().remove_object(main.S3_BUCKET, f"avatar/{akun.id}.jpg")


def test_papan_peringkat_menghormati_anonim(client, ruas_bertemuan):
    h = masuk(client, ruas_bertemuan.akun)
    client.patch("/v1/me", headers=h, json={"show_name": False})
    papan = client.get("/v1/users/leaderboard", params={"limit": 100}).json()
    assert all(u["id"] != ruas_bertemuan.akun.id for u in papan)
    assert all("notif_status" not in u and "role" not in u for u in papan)
    lap = next(r for r in client.get("/v1/reports", params={"limit": 500}).json() if r["id"] == ruas_bertemuan.rid)
    assert lap["reporter_name"] is None and lap["reporter_id"] is None
    assert client.get(f"/v1/users/{ruas_bertemuan.akun.id}").status_code == 404


# ---------- keamanan ----------


def test_header_keamanan_dan_cors(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    ok = client.options("/v1/me", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    jahat = client.options("/v1/me", headers={"Origin": "https://jahat.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in jahat.headers


def test_audit_unggah_dan_login(client, buat_akun):
    akun = buat_akun()
    r = kirim(client, masuk(client, akun), lat=-6.33, lon=106.93)
    aksi = {a for (a,) in sql("SELECT aksi FROM audit_log WHERE user_id = %s", (akun.id,))}
    assert {"auth.login", "laporan.unggah"} <= aksi
    hapus_laporan_uji(r.json()["report_id"])


def test_laporan_ditolak_hanya_terlihat_pemilik(client, ruas_bertemuan, buat_akun):
    rid = ruas_bertemuan.rid
    sql("UPDATE reports SET status = 'ditolak' WHERE id = %s", (rid,))
    assert client.get(f"/v1/reports/{rid}").status_code == 404
    assert client.get(f"/v1/reports/{rid}", headers=masuk(client, buat_akun())).status_code == 404
    assert client.get(f"/v1/reports/{rid}", headers=masuk(client, ruas_bertemuan.akun)).status_code == 200
    assert all(r["id"] != rid for r in client.get("/v1/reports", params={"limit": 500}).json())
    sendiri = client.get("/v1/me/reports", headers=masuk(client, ruas_bertemuan.akun)).json()
    assert [r["status"] for r in sendiri if r["id"] == rid] == ["ditolak"]


def test_upload_ditolak_bila_isi_mime_atau_ekstensi_tidak_cocok(client):
    assert kirim(client, foto=b"\xff\xd8bukan-foto").status_code == 415  # magic bytes palsu
    assert kirim(client, foto=b"").status_code == 422
    assert kirim(client, nama="a.php").status_code == 415  # ekstensi tidak cocok dengan isi JPEG
    assert kirim(client, mime="text/html").status_code == 415
    png = io.BytesIO()
    Image.new("RGB", (8, 8)).save(png, "PNG")
    assert kirim(client, foto=png.getvalue(), nama="a.jpg", mime="image/png").status_code == 415
    besar = kirim(client, foto=b"\xff" * (main.MAX_BYTES + 1))
    assert besar.status_code == 413
    assert sql("SELECT count(*) FROM peristiwa_sistem WHERE jenis = 'upload_gagal' "
               "AND waktu > now() - interval '1 minute'")[0][0] >= 5


def test_rute_privat_butuh_jwt(client):
    """Semua rute yang mengubah data atau membaca data pribadi menolak request tanpa token."""
    publik = {("GET", "/health"), ("GET", "/v1/reports"), ("GET", "/v1/reports/{report_id}"),
              ("GET", "/v1/reports/{report_id}/foto"), ("GET", "/v1/stats"), ("GET", "/v1/dashboard"),
              ("GET", "/v1/users/leaderboard"), ("GET", "/v1/users/{user_id}"), ("GET", "/v1/users/{user_id}/avatar"),
              ("GET", "/v1/segments"), ("GET", "/v1/segments/{segment_id}/score"), ("GET", "/v1/findings"),
              ("GET", "/v1/jobs/{job_id}"), ("POST", "/v1/reports"),  # laporan anonim diizinkan
              ("POST", "/v1/auth/register"), ("POST", "/v1/auth/login"), ("POST", "/v1/auth/refresh"),
              ("POST", "/v1/auth/logout"), ("POST", "/v1/auth/forgot-password"), ("POST", "/v1/auth/reset-password")}
    contoh = {"report_id": uuid.uuid4(), "user_id": uuid.uuid4(), "segment_id": 1, "sesi_id": uuid.uuid4(), "job_id": "x"}
    for r in main.app.routes:
        for m in getattr(r, "methods", set()) - {"HEAD", "OPTIONS"}:
            if (m, r.path) in publik or not r.path.startswith("/v1"):
                continue
            res = client.request(m, r.path.format(**contoh), json={})
            assert res.status_code == 401, f"{m} {r.path} → {res.status_code}"


def test_request_id_dan_galat_500_tidak_bocor(client, monkeypatch):
    assert client.get("/health", headers={"X-Request-ID": "abc123"}).headers["x-request-id"] == "abc123"
    monkeypatch.setattr(main.dss, "_dashboard", lambda p: 1 / 0)
    main.dss.kosongkan_cache()
    r = TestClient(main.app, raise_server_exceptions=False).get("/v1/dashboard?profil=lansia")
    assert r.status_code == 500 and "ZeroDivision" not in r.text and r.json()["request_id"]
    assert sql("SELECT count(*) FROM peristiwa_sistem WHERE jenis = 'server_error' AND request_id = %s",
               (r.json()["request_id"],))[0][0] == 1


def test_dashboard_prioritas_dan_tindak_lanjut_mengirim_notifikasi(client, ruas_bertemuan, buat_akun):
    main.dss.kosongkan_cache()
    d = client.get("/v1/dashboard?profil=umum").json()
    assert set(d["persen_penilaian"]) == {"aman", "perhatian", "sulit", "tidak_layak"}
    assert len(d["tren_mingguan"]) == 12 and len(d["tren_bulanan"]) == 12
    seg = ruas_bertemuan.seg
    pelapor = ruas_bertemuan.akun
    sql("UPDATE users SET notif_status = true WHERE id = %s", (pelapor.id,))
    admin = buat_akun("admin")
    h = masuk(client, admin)
    assert client.post(f"/v1/admin/segments/{seg}/tindak-lanjut", json={"catatan": "x"}, headers=h).status_code == 422
    r = client.post(f"/v1/admin/segments/{seg}/tindak-lanjut", json={"catatan": "Dijadwalkan perbaikan"}, headers=h)
    assert r.status_code == 200 and r.json()["laporan"] >= 1
    hp = masuk(client, pelapor)
    n = client.get("/v1/me/notifikasi", headers=hp).json()
    assert n["belum_dibaca"] >= 1 and n["items"][0]["jenis"] == "ditindaklanjuti"
    assert client.post("/v1/me/notifikasi/baca", json={}, headers=hp).status_code == 204
    assert client.get("/v1/me/notifikasi", headers=hp).json()["belum_dibaca"] == 0
    # warga biasa tidak boleh menandai tindak lanjut
    assert client.post(f"/v1/admin/segments/{seg}/tindak-lanjut", json={"catatan": "abc"},
                       headers=hp).status_code == 403


def test_export_csv_aman_dari_formula_injection(client, buat_akun):
    pelapor = buat_akun()
    (rid,) = sql("INSERT INTO reports (sumber, status, user_id, ai_summary, road_name, geom) VALUES "
                 "('warga', 'done', %s, '=HYPERLINK(\"http://jahat\")', '+Jl. Uji', "
                 "ST_SetSRID(ST_MakePoint(110.5, -9.5), 4326)) RETURNING id", (pelapor.id,))[0]
    assert client.get("/v1/admin/export/laporan.csv").status_code == 401
    assert client.get("/v1/admin/export/laporan.csv", headers=masuk(client, pelapor)).status_code == 403
    r = client.get("/v1/admin/export/laporan.csv", headers=masuk(client, buat_akun("admin")))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    baris = next(b for b in r.text.splitlines() if str(rid) in b)
    assert "'=HYPERLINK" in baris and "'+Jl. Uji" in baris


def test_argon2id_parameter_eksplisit():
    h = auth.hash_password("rahasia-panjang")
    assert h.startswith("$argon2id$") and "m=65536,t=3,p=4" in h


def test_thumbnail_dibuat_sekali_untuk_laporan_lama(client, ruas_bertemuan):
    rid = ruas_bertemuan.rid
    besar = io.BytesIO()
    Image.new("RGB", (1600, 1200), (90, 90, 90)).save(besar, "JPEG")
    main.s3().put_object(main.S3_BUCKET, f"anon/{rid}.jpg", io.BytesIO(besar.getvalue()), besar.tell())
    try:
        r = client.get(f"/v1/reports/{rid}/foto?ukuran=kecil")
        assert r.status_code == 200 and max(Image.open(io.BytesIO(r.content)).size) == 480
        assert main.s3().stat_object(main.S3_BUCKET, f"thumb/{rid}.jpg").size == len(r.content)
    finally:
        main.s3().remove_object(main.S3_BUCKET, f"thumb/{rid}.jpg")
