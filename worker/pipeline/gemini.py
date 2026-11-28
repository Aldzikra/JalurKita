"""Klien Gemini (Google Generative Language API) untuk deteksi kondisi trotoar & penjelasan.

Privasi: yang dikirim hanya foto yang SUDAH dianonimkan (wajah & plat diburamkan) dan diperkecil
ke 768 px, plus angka skor untuk teks penjelasan. GPS, nama jalan, dan identitas pelapor tidak
pernah dikirim. Kunci API dibaca dari env GEMINI_API_KEY dan tidak pernah dicatat di log.

Bila kunci kosong atau API gagal (kuota, 5xx, timeout), fungsi mengembalikan None dan worker
memakai jalur lama (YOLO bila ada, tanda pelapor, atau antrean verifikasi relawan).
"""

import base64
import json
import logging
import os
import time
import urllib.error
import urllib.request

import cv2
import numpy as np

log = logging.getLogger("jalurkita.gemini")

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
SISI_MAKS = 768  # px; cukup untuk mengenali kondisi, jauh lebih cepat & hemat token
KELAS = [
    "motor_parkir", "pkl", "lubang_rusak", "guiding_block", "lebar_sempit", "sampah", "konstruksi", "curb_ramp",
    "curb_tinggi", "curb_ramp_tidak_ada", "trotoar_terputus", "penghalang_permanen",
]

PROMPT_DETEKSI = """Kamu auditor aksesibilitas trotoar di Indonesia. Foto ini sudah dianonimkan (wajah & plat diburamkan).
Identifikasi kondisi trotoar yang memengaruhi pejalan kaki umum, pengguna kursi roda, tunanetra, dan lansia.
Hanya laporkan yang benar-benar terlihat di trotoar/jalur pejalan kaki (bukan di badan jalan), dengan kelas:
- motor_parkir: motor parkir di atas trotoar
- pkl: lapak/gerobak/tenda pedagang di trotoar
- lubang_rusak: lubang, paving lepas/retak, permukaan rusak
- guiding_block: ubin pemandu tunanetra (kuning) terlihat
- lebar_sempit: jalur bebas tersisa < ~0,9 m
- sampah: tumpukan sampah di jalur
- konstruksi: pembatas/material konstruksi di jalur
- curb_ramp: ada landaian (ramp) kursi roda
- curb_tinggi: trotoar terlalu tinggi / beda elevasi ekstrem tanpa ramp
- curb_ramp_tidak_ada: tidak ada akses kursi roda di titik naik/turun
- trotoar_terputus: jalur atau guiding block terputus tiba-tiba
- penghalang_permanen: tiang/pot/pohon/bangunan yang memaksa pejalan turun ke jalan
keparahan: 1 ringan, 2 sedang, 3 berat (jalur hampir tertutup). keyakinan 0-1, jujur; turunkan bila ragu.
kotak: [ymin, xmin, ymax, xmax] skala 0-1000. alasan: satu kalimat pendek.
trotoar_terlihat=false bila foto tidak menampilkan trotoar. lebar_bebas_m: perkiraan lebar jalur bebas tersempit (meter) atau null.
ringkasan: maksimal 2 kalimat Bahasa Indonesia sederhana untuk warga."""

SKEMA_DETEKSI = {
    "type": "OBJECT",
    "properties": {
        "trotoar_terlihat": {"type": "BOOLEAN"},
        "kondisi": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "kelas": {"type": "STRING", "enum": KELAS},
                    "keparahan": {"type": "INTEGER"},
                    "keyakinan": {"type": "NUMBER"},
                    "kotak": {"type": "ARRAY", "items": {"type": "INTEGER"}},
                    "alasan": {"type": "STRING"},
                },
                "required": ["kelas", "keparahan", "keyakinan", "kotak", "alasan"],
            },
        },
        "lebar_bebas_m": {"type": "NUMBER", "nullable": True},
        "ringkasan": {"type": "STRING"},
    },
    "required": ["trotoar_terlihat", "kondisi", "ringkasan"],
}

PROMPT_PENJELASAN = """Jelaskan hasil penilaian aksesibilitas trotoar berikut kepada warga awam dalam 2-3 kalimat
Bahasa Indonesia sederhana. Sebutkan aspek yang paling menurunkan skor dan kelompok pengguna yang paling
terdampak. Jangan menambah fakta di luar data. Tulis teks biasa tanpa markdown, poin, atau judul. Data (JSON):
"""


class GagalGemini(Exception):
    pass


def aktif() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def _panggil(model: str, parts: list, skema: dict | None, berpikir: bool = False) -> dict | str:
    cfg: dict = {"temperature": 0.2}
    if skema:
        cfg |= {"responseMimeType": "application/json", "responseSchema": skema}
    if not berpikir and "3.5" in model:
        cfg["thinkingConfig"] = {"thinkingLevel": "minimal"}  # deteksi tidak butuh penalaran panjang
    req = urllib.request.Request(
        URL.format(model=model),
        data=json.dumps({"contents": [{"role": "user", "parts": parts}], "generationConfig": cfg}).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
    )
    with urllib.request.urlopen(req, timeout=int((os.getenv("GEMINI_TIMEOUT") or "45"))) as r:
        teks = json.load(r)["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(teks) if skema else teks.strip()


def _dengan_cadangan(models: list[str], parts: list, skema: dict | None) -> tuple[dict | str, str]:
    """Coba tiap model; 429/5xx/timeout → coba ulang sekali lalu model berikutnya."""
    galat = None
    for model in dict.fromkeys(m for m in models if m):
        for percobaan in range(2):
            try:
                return _panggil(model, parts, skema), model
            except urllib.error.HTTPError as e:
                galat = f"{model}: HTTP {e.code}"
                if e.code not in (429, 500, 502, 503, 504):
                    break  # 4xx lain (mis. model tak tersedia) → langsung model berikutnya
            except (TimeoutError, urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as e:
                galat = f"{model}: {type(e).__name__}"
            time.sleep(1.5 * (percobaan + 1))
    raise GagalGemini(galat or "tidak ada model")


def deteksi(img: np.ndarray) -> dict | None:
    """Foto teranonimisasi (BGR) → kondisi trotoar dengan bbox piksel di ukuran asli, atau None bila gagal."""
    if not aktif():
        return None
    h, w = img.shape[:2]
    s = min(1.0, SISI_MAKS / max(h, w))
    kecil = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
    ok, buf = cv2.imencode(".jpg", kecil, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return None
    parts = [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.tobytes()).decode()}},
             {"text": PROMPT_DETEKSI}]
    t0 = time.monotonic()
    try:
        hasil, model = _dengan_cadangan(
            [(os.getenv("GEMINI_MODEL") or "gemini-3.5-flash"), (os.getenv("GEMINI_MODEL_CADANGAN") or "gemini-3.5-flash-lite")],
            parts, SKEMA_DETEKSI,
        )
    except GagalGemini as e:
        log.error("gemini_deteksi_gagal", extra={"galat": str(e), "detik": round(time.monotonic() - t0, 1)})
        return None
    kondisi = []
    for k in hasil.get("kondisi", []):
        if k.get("kelas") not in KELAS:
            continue
        ymin, xmin, ymax, xmax = (list(k.get("kotak") or []) + [0, 0, 1000, 1000])[:4]
        kondisi.append({
            "kelas": k["kelas"],
            "bbox": [xmin / 1000 * w, ymin / 1000 * h, xmax / 1000 * w, ymax / 1000 * h],
            "confidence": float(min(1.0, max(0.0, k.get("keyakinan", 0.5)))),
            "keparahan": int(min(3, max(1, k.get("keparahan", 1)))),
            "alasan": str(k.get("alasan", ""))[:300],
        })
    lebar = hasil.get("lebar_bebas_m")
    log.info("gemini_deteksi", extra={"model": model, "jumlah": len(kondisi), "detik": round(time.monotonic() - t0, 1)})
    return {
        "trotoar_terlihat": bool(hasil.get("trotoar_terlihat", True)),
        "deteksi": kondisi,
        "lebar_bebas_m": float(lebar) if isinstance(lebar, (int, float)) and 0 < lebar < 20 else None,
        "ringkasan": str(hasil.get("ringkasan", ""))[:500] or None,
        "model": model,
    }


def penjelasan(data: dict) -> str | None:
    """Penjelasan skor dalam bahasa awam dari angka komponen (tanpa foto). None bila gagal/nonaktif."""
    if not aktif():
        return None
    try:
        teks, _ = _dengan_cadangan(
            [(os.getenv("GEMINI_MODEL_TEKS") or "gemini-3.5-flash-lite"), (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash")],
            [{"text": PROMPT_PENJELASAN + json.dumps(data, ensure_ascii=False)}],
            None,
        )
    except GagalGemini as e:
        log.error("gemini_penjelasan_gagal", extra={"galat": str(e)})
        return None
    return str(teks).replace("**", "").replace("__", "").strip()[:600] or None
