"""Hitung ulang skor semua laporan, ruas, dan poin pengguna dengan rumus scoring.py terbaru.

Jalankan setelah mengubah bobot/rumus:  make rescore

Laporan tanpa temuan hanya dianggap "bersih" (skor 100) bila berasal dari seed berlabel
manual (sumber = streetview). Laporan warga tanpa temuan dikembalikan ke "menunggu penilaian",
karena tanpa model detector "tidak ada temuan" bukan berarti trotoar bagus.
"""

import os
import sys
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
from pipeline.scoring import Temuan, skor_semua_profil  # noqa: E402

MENUNGGU = "Menunggu penilaian: model deteksi belum aktif dan pelapor tidak menandai kondisi trotoar."


def main() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        laporan = conn.execute(
            "SELECT r.id, r.sumber, "
            "COALESCE(array_agg(ARRAY[f.kelas, f.keparahan::text, f.confidence::text]) "
            "FILTER (WHERE f.id IS NOT NULL), '{}') "
            "FROM reports r JOIN images i ON i.report_id = r.id LEFT JOIN findings f ON f.image_id = i.id "
            "WHERE r.status = 'done' GROUP BY r.id"
        ).fetchall()
        dinilai = 0
        for rid, sumber, rows in laporan:
            if rows or sumber == "streetview":
                skor = skor_semua_profil([Temuan(k, int(s), float(c)) for k, s, c in rows])
                conn.execute(
                    "UPDATE reports SET skor_profil = %s, accessibility_score = %s WHERE id = %s",
                    (Jsonb(skor), min(skor.values()), rid),
                )
                dinilai += 1
            else:
                conn.execute(
                    "UPDATE reports SET skor_profil = NULL, accessibility_score = NULL, ai_summary = %s WHERE id = %s",
                    (MENUNGGU, rid),
                )
        conn.execute("SELECT hitung_skor_ruas(id) FROM segments WHERE id IN "
                     "(SELECT segment_id FROM reports UNION SELECT segment_id FROM segment_scores)")
        conn.execute("SELECT hitung_poin_pengguna(id) FROM users")
    print(f"{len(laporan)} laporan dihitung ulang: {dinilai} berskor, {len(laporan) - dinilai} menunggu penilaian.")


if __name__ == "__main__":
    main()
