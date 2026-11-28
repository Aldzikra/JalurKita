"""Hitung ulang skor, penilaian, dan status semua laporan, lalu skor ruas dan poin pengguna.

Jalankan setelah mengubah bobot/rumus di worker/pipeline/scoring.py:  make rescore

Memakai aturan yang sama dengan worker (`tasks.status_akhir`, `scoring.penilaian`). Laporan
tanpa temuan hanya dianggap "bersih" bila berasal dari seed berlabel manual (sumber =
streetview); laporan warga tanpa temuan masuk "menunggu verifikasi" tanpa skor.
"""

import os
import sys
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
import tasks  # noqa: E402
from pipeline import gemini  # noqa: E402
from pipeline.scoring import KATEGORI, NAMA_KELAS, NAMA_PROFIL, Temuan, penilaian, profil_terburuk, rincian, skor_semua_profil  # noqa: E402,E501

MENUNGGU = "Menunggu penilaian: model deteksi belum aktif dan pelapor tidak menandai kondisi trotoar."
PENJELASAN = "--penjelasan" in sys.argv  # buat ulang penjelasan dengan Gemini (butuh GEMINI_API_KEY)


def main() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        laporan = conn.execute(
            "SELECT r.id, r.sumber, COALESCE(json_agg(json_build_object('kelas', f.kelas, 'keparahan', f.keparahan, "
            "'confidence', f.confidence, 'terverifikasi', f.terverifikasi, 'sumber', f.sumber)) "
            "FILTER (WHERE f.id IS NOT NULL), '[]') "
            "FROM reports r JOIN images i ON i.report_id = r.id LEFT JOIN findings f ON f.image_id = i.id "
            "WHERE r.status IN ('done', 'verifikasi') GROUP BY r.id"
        ).fetchall()
        hitung = {"done": 0, "verifikasi": 0}
        for rid, sumber, temuan in laporan:
            bisa_dinilai = bool(temuan) or sumber == "streetview"
            status = tasks.status_akhir(temuan, bisa_dinilai)
            hitung[status] += 1
            if bisa_dinilai:
                t = [Temuan(x["kelas"], x["keparahan"], x["confidence"]) for x in temuan]
                skor = skor_semua_profil(t)
                kat, alasan = penilaian(t, skor)
                rinci = rincian(t)
                penjelasan = None
                if PENJELASAN:
                    terburuk = profil_terburuk(t, skor)
                    p = rinci["profil"][terburuk]
                    penjelasan = gemini.penjelasan({
                        "skor_akhir": round(skor[terburuk]), "penilaian": KATEGORI[kat],
                        "kelompok_paling_terdampak": NAMA_PROFIL[terburuk],
                        "komponen": {rinci["komponen"][k]["label"]: f"{v:g}/{rinci['komponen'][k]['maks']}"
                                     for k, v in p["komponen"].items()},
                        "pembatas_skor": p["alasan_batas"],
                        "kondisi_terdeteksi": sorted({NAMA_KELAS.get(x.kelas, x.kelas) for x in t}),
                    })
                # penjelasan lama dipertahankan bila rincian skor tidak berubah; berubah → dibuat ulang / dikosongkan
                conn.execute(
                    "UPDATE reports SET status = %(st)s, skor_profil = %(sp)s, accessibility_score = %(skor)s, "
                    "penilaian = %(kat)s, alasan = %(alasan)s, rincian_skor = %(rinci)s, "
                    "penjelasan = coalesce(%(penj)s, CASE WHEN rincian_skor = %(rinci)s THEN penjelasan END) "
                    "WHERE id = %(id)s",
                    {"st": status, "sp": Jsonb(skor), "skor": min(skor.values()), "kat": kat, "alasan": alasan,
                     "rinci": Jsonb(rinci), "penj": penjelasan, "id": rid},
                )
            else:
                conn.execute(
                    "UPDATE reports SET status = %s, skor_profil = NULL, accessibility_score = NULL, "
                    "penilaian = NULL, alasan = NULL, ai_summary = %s WHERE id = %s",
                    (status, MENUNGGU, rid),
                )
        conn.execute("SELECT hitung_skor_ruas(id) FROM segments WHERE id IN "
                     "(SELECT segment_id FROM reports UNION SELECT segment_id FROM segment_scores)")
        conn.execute("SELECT hitung_poin_pengguna(id) FROM users")
    print(f"{len(laporan)} laporan dihitung ulang: {hitung['done']} selesai, {hitung['verifikasi']} menunggu verifikasi.")


if __name__ == "__main__":
    main()
