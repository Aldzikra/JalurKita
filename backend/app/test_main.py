"""Tes integrasi: butuh PostGIS (`docker compose up -d db`), DATABASE_URL ke localhost."""
import os
from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita")

from app import main  # noqa: E402

try:
    psycopg.connect(main.DATABASE_URL, connect_timeout=2).close()
except psycopg.OperationalError:
    pytest.skip("PostGIS tidak terjangkau", allow_module_level=True)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main.celery, "send_task", lambda *a, **k: SimpleNamespace(id="job-uji"))
    return TestClient(main.app)


def kirim(client, **form):
    return client.post("/v1/reports", files={"foto": ("a.jpg", b"\xff\xd8bukan-foto", "image/jpeg")},
                       data={"lat": -6.2, "lon": 106.8, **form})


def test_laporan_tersimpan_dengan_geom_lon_lat(client):
    r = kirim(client, sumber="dashcam")
    assert r.status_code == 202, r.text
    rid = r.json()["report_id"]
    with psycopg.connect(main.DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT r.sumber, r.status, ST_X(r.geom), ST_Y(r.geom), ST_SRID(r.geom), i.storage_path, i.blurred "
            "FROM reports r JOIN images i ON i.report_id = r.id WHERE r.id = %s", (rid,)).fetchone()
        conn.execute("DELETE FROM reports WHERE id = %s", (rid,))
    assert row[:5] == ("dashcam", "queued", 106.8, -6.2, 4326)
    assert row[5].startswith(str(main.UPLOAD_DIR)) and row[6] is False


def test_input_salah_ditolak(client):
    assert kirim(client, lat=95).status_code == 422
    assert kirim(client, sumber="drone").status_code == 422
