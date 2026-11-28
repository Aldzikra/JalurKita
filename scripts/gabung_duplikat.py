"""Gabungkan laporan duplikat yang masuk sebelum deteksi duplikat ada.

Laporan lama tidak punya hash foto (foto asli sudah dihapus), jadi skrip ini lebih ketat dari
API: B duplikat dari A bila jaraknya ≤ 15 m dan dikirim < 5 menit setelahnya (kiriman beruntun).
Laporan dengan nama jalan berbeda atau jeda lebih lama tidak disentuh.
B dihapus (foto buramnya di MinIO ikut dihapus); bila B dari
warga lain / anonim, dicatat sebagai konfirmasi atas A. Skor ruas & poin dihitung ulang.

    make dedup                 # hanya menampilkan rencana (dry-run)
    make dedup TERAPKAN=1      # benar-benar menggabungkan
"""

import os
import sys

import psycopg
from minio import Minio

TERAPKAN = "--terapkan" in sys.argv


def main() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        pasangan = conn.execute(
            "SELECT DISTINCT ON (b.id) b.id, a.id, b.user_id, a.user_id, i.storage_path, b.segment_id, "
            "coalesce(a.road_name, 'tanpa nama'), round(extract(epoch FROM b.created_at - a.created_at)) "
            "FROM reports b JOIN reports a ON a.created_at < b.created_at "
            "AND b.created_at - a.created_at < interval '5 minutes' "
            "AND ST_DWithin(a.geom::geography, b.geom::geography, 15) "
            # nama jalan berbeda = pelapor sengaja melaporkan tempat lain
            "AND coalesce(a.road_name, '') = coalesce(b.road_name, '') "
            "JOIN images i ON i.report_id = b.id "
            "WHERE a.status NOT IN ('failed', 'ditolak') AND b.status NOT IN ('failed', 'ditolak') "
            "ORDER BY b.id, a.created_at"
        ).fetchall()
        # laporan paling awal di tiap kelompok = induk; rantai A←B←C diarahkan ke A
        induk = {b: a for b, a, *_ in pasangan}
        akar = lambda r: akar(induk[r]) if r in induk else r  # noqa: E731
        if not pasangan:
            print("Tidak ada laporan duplikat.")
            return
        for b, a, ub, ua, path, seg, nama, detik in pasangan:
            print(f"{'GABUNG' if TERAPKAN else 'akan digabung'}: {b} → {akar(b)} ({nama}, {detik} detik kemudian)")
        if not TERAPKAN:
            print(f"\n{len(pasangan)} laporan duplikat. Jalankan `make dedup TERAPKAN=1` untuk menggabungkan.")
            return
        s3 = Minio(os.environ["S3_ENDPOINT"], access_key=os.environ["S3_ACCESS_KEY"],
                   secret_key=os.environ["S3_SECRET_KEY"], secure=os.getenv("S3_SECURE", "false") == "true")
        ruas, pelapor = set(), set()
        for b, a, ub, ua, path, seg, *_ in pasangan:
            tujuan = akar(b)
            pemilik_tujuan = conn.execute("SELECT user_id FROM reports WHERE id = %s", (tujuan,)).fetchone()[0]
            if ub is None or ub != pemilik_tujuan:
                conn.execute(
                    "INSERT INTO konfirmasi_laporan (report_id, user_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (tujuan, ub),
                )
            conn.execute("DELETE FROM reports WHERE id = %s", (b,))
            ruas.add(seg)
            pelapor.add(ub)
            bucket, key = path.removeprefix("s3://").split("/", 1)
            s3.remove_object(bucket, key)
        for seg in ruas - {None}:
            conn.execute("SELECT hitung_skor_ruas(%s)", (seg,))
        for uid in pelapor - {None}:
            conn.execute("SELECT hitung_poin_pengguna(%s)", (uid,))
        conn.execute(
            "INSERT INTO audit_log (aksi, detail) VALUES ('admin.gabung_duplikat', jsonb_build_object('jumlah', %s::int))",
            (len(pasangan),),
        )
    print(f"{len(pasangan)} laporan duplikat digabung.")


if __name__ == "__main__":
    main()
