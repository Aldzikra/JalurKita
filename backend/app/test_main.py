"""Tes integrasi: butuh PostGIS + MinIO (`docker compose up -d db minio`), env ke localhost."""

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
            "INSERT INTO segments (kota, geom, panjang_m) VALUES "
            "('uji', ST_GeomFromText('LINESTRING(106.8 -6.2, 106.801 -6.2)', 4326), 110) "
            "RETURNING id"
        ).fetchone()[0]
        rid = conn.execute(
            "INSERT INTO reports (sumber, geom) VALUES "
            "('warga', ST_SetSRID(ST_MakePoint(106.8005, -6.2), 4326)) RETURNING id"
        ).fetchone()[0]
        img = conn.execute(
            "INSERT INTO images (report_id, storage_path, blurred) VALUES (%s, 's3://x/y', true) "
            "RETURNING id",
            (rid,),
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
