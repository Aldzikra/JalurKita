"""Skor aksesibilitas per ruas dan profil.

S(r,p) = 100 * exp(-sum(w_p(t) * s * c) / (L / 100))
"""
import math
from dataclasses import dataclass

PROFIL = ("kursi_roda", "tunanetra", "lansia")

# Bobot awal; validasi dengan survei komunitas disabilitas.
BOBOT: dict[str, dict[str, float]] = {
    "lebar_sempit":   {"kursi_roda": 5, "tunanetra": 2, "lansia": 3},
    "curb_ramp_tidak_ada": {"kursi_roda": 5, "tunanetra": 1, "lansia": 3},
    "guiding_block":  {"kursi_roda": 1, "tunanetra": 5, "lansia": 1},
    "lubang_rusak":   {"kursi_roda": 3, "tunanetra": 4, "lansia": 4},
    "motor_parkir":   {"kursi_roda": 3, "tunanetra": 4, "lansia": 2},
    "pkl":            {"kursi_roda": 3, "tunanetra": 4, "lansia": 2},
    "curb_tinggi":    {"kursi_roda": 4, "tunanetra": 1, "lansia": 3},
}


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


def skor_ruas(temuan: list[Temuan], panjang_m: float, profil: str) -> float:
    if profil not in PROFIL:
        raise ValueError(f"profil tidak dikenal: {profil}")
    panjang_m = max(panjang_m, 1.0)
    penalti = sum(
        BOBOT.get(t.kelas, {}).get(profil, 0) * t.keparahan * t.confidence
        for t in temuan
    )
    return round(100 * math.exp(-penalti / (panjang_m / 100)), 1)
