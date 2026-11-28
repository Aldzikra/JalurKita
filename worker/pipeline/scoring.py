"""Skor aksesibilitas per foto (laporan) dan per ruas, untuk tiap profil pengguna.

Skor foto = jumlah 5 komponen yang bisa dijelaskan (Explainable AI):
    Lebar jalur 30 · Hambatan 25 · Kondisi permukaan 20 · Fasilitas aksesibilitas 15 · Keamanan 10
    nilai_k(p) = maks_k × exp( − Σ_{t ∈ k} w_p(t) × s × c / SKALA_KOMPONEN )
Aturan aspek kritis (satu masalah berat tidak boleh "tertutupi" aspek lain yang bagus):
    komponen < 35 % dari maks = kritis, < 12 % = terblokir
    1 kritis atau kondisi sulit diakses berat → skor maks. 49 (Sulit Diakses)
    ≥ 2 kritis atau 1 terblokir             → skor maks. 24 (Tidak Layak Digunakan)
Skor ruas = rata-rata skor 5 laporan berskor terbaru (fungsi SQL `hitung_skor_ruas`).
Penilaian: Aman ≥ 75 > Perlu Perhatian ≥ 50 > Sulit Diakses ≥ 25 > Tidak Layak Digunakan.

w = bobot jenis temuan per profil, s = keparahan 1..3, c = confidence 0..1.

Riwayat perubahan:
- 2026-11-28 (review fase 2): rumus lama exp(-Σ / (L/100)) membagi penalti dengan panjang ruas
  OSM (sering 10–30 m) sehingga skor hitam-putih 0/100; diganti skor per foto, ruas = rata-rata
  laporan terbaru. Profil `umum`; bobot `konstruksi` dan `sampah` (sebelumnya 0).
- 2026-11-28 (review fase 3): penilaian 4 tingkat; kondisi sulit diakses membatasi skor ≤ 49.
  Bobot `curb_tinggi` untuk `umum` 1 → 2.
- 2026-11-28 (review fase 5, XAI): skor tunggal exp(−Σ/12) diganti jumlah 5 komponen agar
  kontribusi tiap aspek terlihat (mis. "Hambatan 18/25") dan skor akhir = jumlahnya, bukan
  penjelasan tempelan. Aturan aspek kritis menjaga kalibrasi kasus seed: trotoar tertutup PKL
  atau tanpa jalur bebas tetap Tidak Layak, satu motor parkir ringan tetap Aman.
Bobot tetap perkiraan awal dan WAJIB divalidasi dengan komunitas disabilitas.
"""

import math
from dataclasses import dataclass

PROFIL = ("umum", "kursi_roda", "tunanetra", "lansia")
SKALA_KOMPONEN = 5.0
BATAS_SULIT = 49.0
BATAS_TIDAK_LAYAK = 24.0
RASIO_KRITIS = 0.35
RASIO_BLOKIR = 0.12

# komponen: (label, maks, kelas yang mengurangi komponen ini)
KOMPONEN: dict[str, tuple[str, int, set[str]]] = {
    "lebar": ("Lebar jalur", 30, {"lebar_sempit", "trotoar_terputus"}),
    "hambatan": ("Hambatan", 25, {"motor_parkir", "pkl", "sampah"}),
    "permukaan": ("Kondisi permukaan", 20, {"lubang_rusak"}),
    "fasilitas": ("Fasilitas aksesibilitas", 15, {"curb_ramp_tidak_ada", "curb_tinggi", "guiding_block"}),
    "keamanan": ("Keamanan", 10, {"konstruksi", "penghalang_permanen"}),
}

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


def _penalti(t: Temuan, profil: str) -> float:
    if t.kelas in TANPA_PENALTI:
        return 0.0
    return BOBOT.get(t.kelas, {}).get(profil, 0) * t.keparahan * t.confidence


def komponen(temuan: list[Temuan], profil: str) -> dict[str, float]:
    """Nilai tiap komponen (0..maks) untuk satu profil."""
    return {
        k: round(maks * math.exp(-sum(_penalti(t, profil) for t in temuan if t.kelas in kelas) / SKALA_KOMPONEN), 1)
        for k, (_, maks, kelas) in KOMPONEN.items()
    }


def _batas(nilai: dict[str, float], temuan: list[Temuan], profil: str) -> tuple[float, str | None]:
    """Batas atas skor dari aturan aspek kritis + alasannya."""
    rasio = {k: nilai[k] / KOMPONEN[k][1] for k in nilai}
    kritis = [k for k, r in rasio.items() if r < RASIO_KRITIS]
    blokir = [k for k, r in rasio.items() if r < RASIO_BLOKIR]
    if blokir or len(kritis) >= 2:
        nama = ", ".join(KOMPONEN[k][0].lower() for k in (blokir or kritis))
        return BATAS_TIDAK_LAYAK, f"{nama} {'terblokir' if blokir else 'kritis'}"
    if kritis:
        return BATAS_SULIT, f"{KOMPONEN[kritis[0]][0].lower()} kritis"
    if any(menyulitkan(t, profil) for t in temuan):
        return BATAS_SULIT, "ada kondisi sulit diakses"
    return 100.0, None


def skor_foto(temuan: list[Temuan], profil: str) -> float:
    if profil not in PROFIL:
        raise ValueError(f"profil tidak dikenal: {profil}")
    nilai = komponen(temuan, profil)
    batas, _ = _batas(nilai, temuan, profil)
    return round(min(sum(nilai.values()), batas), 1)


def skor_semua_profil(temuan: list[Temuan]) -> dict[str, float]:
    return {p: skor_foto(temuan, p) for p in PROFIL}


def profil_terburuk(temuan: list[Temuan], skor: dict[str, float]) -> str:
    """Profil dengan skor terendah; bila seri (sama-sama terpotong batas), yang jumlah komponennya terendah."""
    return min(skor, key=lambda p: (skor[p], sum(komponen(temuan, p).values())))


def penilaian(temuan: list[Temuan], skor: dict[str, float]) -> tuple[str, str]:
    """(kategori, alasan singkat) untuk profil yang paling dirugikan, dalam bahasa sehari-hari."""
    terburuk = profil_terburuk(temuan, skor)
    kat = kategori(skor[terburuk])
    if kat == "aman":
        ada = [NAMA_KELAS[t.kelas] for t in temuan if t.kelas in TANPA_PENALTI]
        return kat, "Jalur bebas dan dapat dilalui semua kelompok pengguna" + (
            f"; tersedia {', '.join(dict.fromkeys(ada))}." if ada else "."
        )
    nilai = komponen(temuan, terburuk)
    # aspek dengan kehilangan poin terbesar lebih dulu, beserta penyebabnya
    aspek = sorted(nilai, key=lambda k: KOMPONEN[k][1] - nilai[k], reverse=True)
    bagian = []
    for k in aspek[:2]:
        if KOMPONEN[k][1] - nilai[k] < 1:
            continue
        sebab = dict.fromkeys(NAMA_KELAS.get(t.kelas, t.kelas) for t in temuan if t.kelas in KOMPONEN[k][2]
                              and _penalti(t, terburuk) > 0)
        bagian.append(f"{KOMPONEN[k][0].lower()} {nilai[k]:g}/{KOMPONEN[k][1]} ({', '.join(sebab)})".replace(".", ","))
    _, alasan_batas = _batas(nilai, temuan, terburuk)
    return kat, (
        f"{KATEGORI[kat]}: {'; '.join(bagian) or 'ada kondisi sulit diakses'}. "
        + (f"Skor dibatasi karena {alasan_batas}. " if alasan_batas else "")
        + f"Paling berat bagi {NAMA_PROFIL[terburuk]} (skor {round(skor[terburuk])})."
    )


def rincian(temuan: list[Temuan]) -> dict:
    """Penjelasan skor: nilai komponen per profil, batas aspek kritis, dan penalti tiap temuan."""
    per_profil = {}
    for p in PROFIL:
        nilai = komponen(temuan, p)
        batas, alasan = _batas(nilai, temuan, p)
        per_profil[p] = {"komponen": nilai, "jumlah": round(sum(nilai.values()), 1),
                         "batas": batas if alasan else None, "alasan_batas": alasan, "skor": skor_foto(temuan, p)}
    return {
        "versi": 2,
        "komponen": {k: {"label": lbl, "maks": maks} for k, (lbl, maks, _) in KOMPONEN.items()},
        "profil": per_profil,
        "temuan": [
            {
                "kelas": t.kelas,
                "keparahan": t.keparahan,
                "confidence": round(t.confidence, 2),
                "komponen": next((k for k, (_, _, kls) in KOMPONEN.items() if t.kelas in kls), None),
                "penalti": {p: round(_penalti(t, p), 2) for p in PROFIL},
            }
            for t in temuan
        ],
    }

def skor_umum_dari_profil(temuan: list[Temuan]) -> float:
    """Rerata skor dari tiga profil utama (kursi roda, tunanetra, lansia).
    Mengabaikan profil 'umum' yang merupakan profil umum.
    Ini FUNGSI UTAMA yang digunakan sebagai skor laporan."""
    profil_utama = ["kursi_roda", "tunanetra", "lansia"]
    skor = skor_semua_profil(temuan)
    valid = [skor[p] for p in profil_utama if p in skor]
    if not valid:
        return 0.0
    return round(sum(valid) / len(valid), 1)

# Fungsi bantuan untuk mendapatkan skor dari laporan
def ambil_skor_dari_laporan(laporan: dict) -> float:
    """Ambil temuan dari data laporan dan hitung skor umum."""
    temuan = laporan.get("temuan", [])
    return skor_umum_dari_profil(temuan)
