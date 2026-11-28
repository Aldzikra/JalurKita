"""Klien Gemini dengan HTTP tiruan: tidak ada panggilan jaringan sungguhan."""

import io
import json
import urllib.error

import numpy as np
import pytest

from pipeline import gemini


def respons(obj):
    teks = json.dumps(obj) if not isinstance(obj, str) else obj
    body = json.dumps({"candidates": [{"content": {"parts": [{"text": teks}]}}]}).encode()
    return io.BytesIO(body)


@pytest.fixture
def kunci(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-uji")
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)


def test_tanpa_kunci_tidak_memanggil_api(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gemini.urllib.request, "urlopen", lambda *a, **k: pytest.fail("tidak boleh memanggil API"))
    assert gemini.deteksi(np.zeros((10, 10, 3), np.uint8)) is None and gemini.penjelasan({}) is None


def test_deteksi_kotak_ke_piksel_dan_nilai_dibatasi(kunci, monkeypatch):
    dikirim = {}

    def urlopen(req, timeout):
        dikirim["url"], dikirim["body"] = req.full_url, json.loads(req.data)
        dikirim["header"] = dict(req.header_items())
        return respons({"trotoar_terlihat": True, "ringkasan": "Ada motor.", "lebar_bebas_m": 1.2, "kondisi": [
            {"kelas": "motor_parkir", "keparahan": 7, "keyakinan": 1.4, "kotak": [500, 250, 1000, 750], "alasan": "x"},
            {"kelas": "kelas_aneh", "keparahan": 1, "keyakinan": 0.9, "kotak": [0, 0, 1, 1], "alasan": "y"},
        ]})

    monkeypatch.setattr(gemini.urllib.request, "urlopen", urlopen)
    img = np.zeros((2000, 1000, 3), np.uint8)
    h = gemini.deteksi(img)
    assert [d["kelas"] for d in h["deteksi"]] == ["motor_parkir"]  # kelas di luar daftar dibuang
    d = h["deteksi"][0]
    assert d["bbox"] == [250, 1000, 750, 2000] and d["keparahan"] == 3 and d["confidence"] == 1.0
    assert h["lebar_bebas_m"] == 1.2 and h["model"] == "gemini-3.5-flash"
    # foto dikecilkan ke ≤ 768 px & kunci lewat header, bukan URL
    assert "kunci-uji" not in dikirim["url"] and dikirim["header"]["X-goog-api-key"] == "kunci-uji"
    assert dikirim["body"]["generationConfig"]["responseMimeType"] == "application/json"


def test_503_pindah_ke_model_cadangan(kunci, monkeypatch):
    dipanggil = []

    def urlopen(req, timeout):
        dipanggil.append(req.full_url.split("/models/")[1].split(":")[0])
        if "lite" not in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 503, "sibuk", {}, None)
        return respons({"trotoar_terlihat": True, "ringkasan": "ok", "kondisi": []})

    monkeypatch.setattr(gemini.urllib.request, "urlopen", urlopen)
    h = gemini.deteksi(np.zeros((10, 10, 3), np.uint8))
    assert h["model"] == "gemini-3.5-flash-lite"
    assert dipanggil == ["gemini-3.5-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]


def test_semua_gagal_kembali_none(kunci, monkeypatch):
    def urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 500, "rusak", {}, None)

    monkeypatch.setattr(gemini.urllib.request, "urlopen", urlopen)
    assert gemini.deteksi(np.zeros((10, 10, 3), np.uint8)) is None
    assert gemini.penjelasan({"skor": 1}) is None


def test_penjelasan_teks_tanpa_foto(kunci, monkeypatch):
    def urlopen(req, timeout):
        parts = json.loads(req.data)["contents"][0]["parts"]
        assert all("inline_data" not in p for p in parts)  # penjelasan tidak pernah mengirim foto
        return respons("Hambatan paling menurunkan skor.")

    monkeypatch.setattr(gemini.urllib.request, "urlopen", urlopen)
    assert gemini.penjelasan({"skor_akhir": 24}) == "Hambatan paling menurunkan skor."
