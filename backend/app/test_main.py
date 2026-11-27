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
        rid = conn.execute(
            "INSERT INTO reports (sumber, status, segment_id, geom) VALUES "
            "('warga', 'done', %s, ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326)) RETURNING id",
            (seg,),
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
            "(%s, 'kursi_roda', 62.5, 'kuning'), (%s, 'lansia', 80, 'hijau')",
            (seg, seg),
        )
    yield seg
    main.s3().remove_object(main.S3_BUCKET, foto)
    with psycopg.connect(main.DATABASE_URL) as conn:
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))
        conn.execute("DELETE FROM segment_scores WHERE segment_id = %s", (seg,))
        conn.execute("DELETE FROM segments WHERE id = %s", (seg,))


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
    assert f["properties"]["skor"] == 80 and f["properties"]["kategori"] == "hijau"
    fc = client.get(
        "/v1/segments",
        params={"bbox": "106.79,-6.21,106.81,-6.19", "profil": "tunanetra"},
    ).json()
    assert (
        next(f for f in fc["features"] if f["id"] == ruas_bertemuan)["properties"][
            "skor"
        ]
        is None
    )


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
    assert lap["nama"] == "Jl. Uji" and lap["skor"] == 62.5 and lap["kelas"] == ["pkl"]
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
    assert st["ruas_diaudit"] >= 1 and st["kuning"] >= 1
    assert any(
        t["segment_id"] == ruas_bertemuan and t["laporan"] == 1 for t in st["terburuk"]
    )
    assert st["sorotan"]["hari_ini"] is True and st["sorotan"]["terbaik"] is not None
    st = client.get("/v1/stats", params={"profil": "lansia"}).json()
    b = st["sorotan"]["terbaik"]
    if b["segment_id"] == ruas_bertemuan:  # DB uji bisa berisi ruas lain
        assert b["nama"] == "Jl. Uji" and b["kelas"] == ["pkl"] and b["report_id"]
