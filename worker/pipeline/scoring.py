"""Skor aksesibilitas per foto (laporan) dan per ruas, untuk tiap profil pengguna.

Skor foto   S(f,p) = 100 * exp( - sum(w_p(t) * s * c) / SKALA )
Skor ruas   S(r,p) = rata-rata S(f,p) dari maksimal 5 laporan terbaru yang berskor pada ruas r
            (dihitung di DB oleh fungsi SQL `hitung_skor_ruas`, migrasi 003)

w = bobot jenis temuan per profil, s = keparahan 1..3, c = confidence 0..1.

Riwayat perubahan (2026-11-28, review fase 2 "skoring masih asal"):
- Rumus lama exp(-Σ / (L/100)) membagi penalti dengan panjang ruas OSM yang sering 10–30 m,
  sehingga satu motor parkir langsung membuat skor 0–5 dan hasilnya hitam-putih 0/100.
  Sekarang skor dihitung per foto dengan SKALA tetap, lalu ruas = rata-rata laporan terbaru
  (foto berulang tidak lagi menumpuk penalti tanpa batas).
- SKALA = 12 dipilih agar: 1 motor parkir ringan ≈ 78 (hijau), PKL berat ≈ 47 (merah),
  lebar bebas < 0,6 m ≈ 29 (merah) untuk kursi roda.
- Profil `umum` (pejalan kaki tanpa keterbatasan) ditambahkan sebagai default peta.
- Bobot `konstruksi` dan `sampah` ditambahkan; sebelumnya bernilai 0 sehingga trotoar
  tertutup konstruksi tetap 100.
Bobot di bawah tetap perkiraan awal dan WAJIB divalidasi dengan komunitas disabilitas.
"""

import math
from dataclasses import dataclass

PROFIL = ("umum", "kursi_roda", "tunanetra", "lansia")
SKALA = 12.0

BOBOT: dict[str, dict[str, float]] = {
    "lebar_sempit":        {"umum": 2, "kursi_roda": 5, "tunanetra": 2, "lansia": 3},
    "curb_ramp_tidak_ada": {"umum": 0, "kursi_roda": 5, "tunanetra": 1, "lansia": 3},
    "guiding_block":       {"umum": 0, "kursi_roda": 1, "tunanetra": 5, "lansia": 1},
    "lubang_rusak":        {"umum": 2, "kursi_roda": 3, "tunanetra": 4, "lansia": 4},
    "motor_parkir":        {"umum": 2, "kursi_roda": 3, "tunanetra": 4, "lansia": 2},
    "pkl":                 {"umum": 2, "kursi_roda": 3, "tunanetra": 4, "lansia": 2},
    "curb_tinggi":         {"umum": 1, "kursi_roda": 4, "tunanetra": 1, "lansia": 3},
    # label manual/relawan; belum menjadi kelas detector (lihat ml/configs/dataset.yaml)
    "konstruksi":          {"umum": 3, "kursi_roda": 4, "tunanetra": 5, "lansia": 3},
    "sampah":              {"umum": 2, "kursi_roda": 2, "tunanetra": 3, "lansia": 2},
}

# Temuan yang menandai fasilitas, bukan masalah. `guiding_block` tetap di BOBOT untuk
# "guiding block rusak/terputus", tetapi model belum membedakan utuh vs rusak, jadi
# dilewati agar ubin yang utuh tidak dihukum.
TANPA_PENALTI = {"guiding_block", "curb_ramp"}


@dataclass
class Temuan:
    kelas: str
    keparahan: int  # 1..3
    confidence: float  # 0..1


def kategori(skor: float) -> str:
    if skor >= 75:
        return "hijau"
    if skor >= 50:
        return "kuning"
    return "merah"


def skor_foto(temuan: list[Temuan], profil: str) -> float:
    if profil not in PROFIL:
        raise ValueError(f"profil tidak dikenal: {profil}")
    penalti = sum(
        BOBOT.get(t.kelas, {}).get(profil, 0) * t.keparahan * t.confidence
        for t in temuan
        if t.kelas not in TANPA_PENALTI
    )
    return round(100 * math.exp(-penalti / SKALA), 1)


def skor_semua_profil(temuan: list[Temuan]) -> dict[str, float]:
    return {p: skor_foto(temuan, p) for p in PROFIL}
