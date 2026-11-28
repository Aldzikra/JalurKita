"""Skor aksesibilitas per foto (laporan) dan per ruas, untuk tiap profil pengguna.

Skor foto   S(f,p) = 100 * exp( - sum(w_p(t) * s * c) / SKALA ), lalu dibatasi maks. 49 untuk
            profil p bila ada kondisi "sulit diakses" yang berat bagi p (bobot >= 4)
Skor ruas   S(r,p) = rata-rata S(f,p) dari maksimal 5 laporan terbaru yang berskor pada ruas r
            (dihitung di DB oleh fungsi SQL `hitung_skor_ruas`)
Penilaian   Aman >= 75 > Perlu Perhatian >= 50 > Sulit Diakses >= 25 > Tidak Layak Digunakan

w = bobot jenis temuan per profil, s = keparahan 1..3, c = confidence 0..1.

Riwayat perubahan:
- 2026-11-28 (review fase 2): rumus lama exp(-Σ / (L/100)) membagi penalti dengan panjang ruas
  OSM (sering 10–30 m) sehingga skor hitam-putih 0/100; diganti skor per foto dengan SKALA
  tetap, ruas = rata-rata laporan terbaru. Profil `umum` ditambahkan. Bobot `konstruksi` dan
  `sampah` ditambahkan (sebelumnya 0, trotoar tertutup konstruksi tetap 100).
- 2026-11-28 (review fase 3): penilaian 4 tingkat menggantikan hijau/kuning/merah; kondisi
  "sulit diakses" (`trotoar_terputus`, `penghalang_permanen`, `curb_tinggi`,
  `curb_ramp_tidak_ada`, `lebar_sempit` berat) membatasi skor profil terdampak maks. 49 karena
  trotoar yang secara fisik tidak bisa dilalui kursi roda tidak boleh tampil "Perlu Perhatian"
  hanya karena penaltinya kecil. Bobot `curb_tinggi` untuk `umum` dinaikkan 1 → 2.
Bobot tetap perkiraan awal dan WAJIB divalidasi dengan komunitas disabilitas.
"""

import math
from dataclasses import dataclass

PROFIL = ("umum", "kursi_roda", "tunanetra", "lansia")
SKALA = 12.0
BATAS_SULIT = 49.0

BOBOT: dict[str, dict[str, float]] = {
    "lebar_sempit":        {"umum": 2, "kursi_roda": 5, "tunanetra": 2, "lansia": 3},
    "curb_ramp_tidak_ada": {"umum": 0, "kursi_roda": 5, "tunanetra": 1, "lansia": 3},
    "guiding_block":       {"umum": 0, "kursi_roda": 1, "tunanetra": 5, "lansia": 1},
    "lubang_rusak":        {"umum": 2, "kursi_roda": 3, "tunanetra": 4, "lansia": 4},
    "motor_parkir":        {"umum": 2, "kursi_roda": 3, "tunanetra": 4, "lansia": 2},
    "pkl":                 {"umum": 2, "kursi_roda": 3, "tunanetra": 4, "lansia": 2},
    "curb_tinggi":         {"umum": 2, "kursi_roda": 4, "tunanetra": 1, "lansia": 3},
    # label pelapor/relawan; belum menjadi kelas detector (lihat ml/configs/dataset.yaml)
    "konstruksi":          {"umum": 3, "kursi_roda": 4, "tunanetra": 5, "lansia": 3},
    "sampah":              {"umum": 2, "kursi_roda": 2, "tunanetra": 3, "lansia": 2},
    "trotoar_terputus":    {"umum": 3, "kursi_roda": 5, "tunanetra": 5, "lansia": 4},
    "penghalang_permanen": {"umum": 3, "kursi_roda": 5, "tunanetra": 4, "lansia": 4},
}

# Fasilitas, bukan masalah. `guiding_block` di BOBOT berarti "rusak/terputus", tetapi model
# belum membedakan utuh vs rusak, jadi dilewati agar ubin yang utuh tidak dihukum.
TANPA_PENALTI = {"guiding_block", "curb_ramp"}

# Kondisi yang membuat trotoar "ada tetapi sulit dipakai".
KELAS_SULIT = {"curb_tinggi", "curb_ramp_tidak_ada", "trotoar_terputus", "penghalang_permanen"}

NAMA_KELAS = {
    "motor_parkir": "motor parkir",
    "pkl": "lapak PKL",
    "lubang_rusak": "lubang / paving rusak",
    "lebar_sempit": "lebar bebas sempit",
    "guiding_block": "guiding block",
    "sampah": "tumpukan sampah",
    "konstruksi": "penghalang konstruksi",
    "curb_ramp": "ramp kursi roda",
    "curb_tinggi": "trotoar terlalu tinggi / elevasi ekstrem tanpa ramp",
    "curb_ramp_tidak_ada": "tidak ada akses kursi roda",
    "trotoar_terputus": "jalur / guiding block terputus",
    "penghalang_permanen": "penghalang permanen yang memaksa turun ke jalan",
}

KATEGORI = {
    "aman": "Aman",
    "perhatian": "Perlu Perhatian",
    "sulit": "Sulit Diakses",
    "tidak_layak": "Tidak Layak Digunakan",
}
NAMA_PROFIL = {"umum": "pejalan kaki umum", "kursi_roda": "pengguna kursi roda",
               "tunanetra": "tunanetra", "lansia": "lansia"}


@dataclass
class Temuan:
    kelas: str
    keparahan: int  # 1..3
    confidence: float  # 0..1


def kategori(skor: float) -> str:
    """Ambang sama dengan fungsi SQL hitung_skor_ruas dan skorTier() di frontend."""
    if skor >= 75:
        return "aman"
    if skor >= 50:
        return "perhatian"
    if skor >= 25:
        return "sulit"
    return "tidak_layak"


def menyulitkan(t: Temuan, profil: str) -> bool:
    sulit = t.kelas in KELAS_SULIT or (t.kelas == "lebar_sempit" and t.keparahan >= 2)
    return sulit and BOBOT.get(t.kelas, {}).get(profil, 0) >= 4


def skor_foto(temuan: list[Temuan], profil: str) -> float:
    if profil not in PROFIL:
        raise ValueError(f"profil tidak dikenal: {profil}")
    penalti = sum(
        BOBOT.get(t.kelas, {}).get(profil, 0) * t.keparahan * t.confidence
        for t in temuan
        if t.kelas not in TANPA_PENALTI
    )
    skor = round(100 * math.exp(-penalti / SKALA), 1)
    if any(menyulitkan(t, profil) for t in temuan):
        skor = min(skor, BATAS_SULIT)
    return skor


def skor_semua_profil(temuan: list[Temuan]) -> dict[str, float]:
    return {p: skor_foto(temuan, p) for p in PROFIL}


def penilaian(temuan: list[Temuan], skor: dict[str, float]) -> tuple[str, str]:
    """(kategori, alasan singkat) untuk profil yang paling dirugikan."""
    terburuk = min(skor, key=skor.get)
    kat = kategori(skor[terburuk])
    if kat == "aman":
        ada = [NAMA_KELAS[t.kelas] for t in temuan if t.kelas in TANPA_PENALTI]
        return kat, "Jalur bebas dan dapat dilalui semua kelompok pengguna" + (
            f"; tersedia {', '.join(dict.fromkeys(ada))}." if ada else "."
        )
    # urutkan masalah dari penalti terbesar bagi profil terdampak
    masalah = sorted(
        (t for t in temuan if t.kelas not in TANPA_PENALTI),
        key=lambda t: BOBOT.get(t.kelas, {}).get(terburuk, 0) * t.keparahan * t.confidence,
        reverse=True,
    )
    sebab = list(dict.fromkeys(NAMA_KELAS.get(t.kelas, t.kelas.replace("_", " ")) for t in masalah))[:3]
    return kat, (
        f"{KATEGORI[kat]}: {', '.join(sebab)}. "
        f"Paling berat bagi {NAMA_PROFIL[terburuk]} (skor {round(skor[terburuk])})."
    )


def rincian(temuan: list[Temuan]) -> dict:
    """Rincian penalti per temuan per profil + profil yang skornya dibatasi kondisi sulit diakses."""
    return {
        "skala": SKALA,
        "temuan": [
            {
                "kelas": t.kelas,
                "keparahan": t.keparahan,
                "confidence": round(t.confidence, 2),
                "penalti": {
                    p: 0.0 if t.kelas in TANPA_PENALTI else round(BOBOT.get(t.kelas, {}).get(p, 0) * t.keparahan * t.confidence, 2)
                    for p in PROFIL
                },
            }
            for t in temuan
        ],
        "dibatasi_sulit": [p for p in PROFIL if any(menyulitkan(t, p) for t in temuan)],
    }
