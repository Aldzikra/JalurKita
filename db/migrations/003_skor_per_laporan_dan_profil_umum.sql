-- Skor per laporan untuk tiap profil + profil `umum` (pejalan kaki tanpa keterbatasan).
-- Skor ruas dan poin pengguna dihitung ulang oleh fungsi di DB agar worker (laporan baru)
-- dan backend (hapus laporan) memakai satu logika yang sama. Idempoten.

ALTER TABLE reports ADD COLUMN IF NOT EXISTS skor_profil JSONB;  -- {"umum": 71.7, "kursi_roda": 60.7, ...}

ALTER TABLE segment_scores DROP CONSTRAINT IF EXISTS segment_scores_profil_check;
ALTER TABLE segment_scores ADD CONSTRAINT segment_scores_profil_check
  CHECK (profil IN ('umum', 'kursi_roda', 'tunanetra', 'lansia'));

-- Skor ruas = rata-rata skor 5 laporan berskor terbaru di ruas itu, per profil.
-- Ruas tanpa laporan berskor dihapus dari segment_scores (= belum diaudit).
-- Ambang kategori sama dengan scoring.kategori(): hijau >= 75, kuning >= 50.
CREATE OR REPLACE FUNCTION hitung_skor_ruas(seg BIGINT) RETURNS void LANGUAGE sql AS $$
  DELETE FROM segment_scores WHERE segment_id = seg;
  INSERT INTO segment_scores (segment_id, profil, skor, kategori)
  SELECT seg, p.key, round(avg(p.value::numeric), 1),
         CASE WHEN avg(p.value::numeric) >= 75 THEN 'hijau'
              WHEN avg(p.value::numeric) >= 50 THEN 'kuning' ELSE 'merah' END
  FROM (SELECT skor_profil FROM reports
        WHERE segment_id = seg AND skor_profil IS NOT NULL AND status = 'done'
        ORDER BY created_at DESC LIMIT 5) r,
       jsonb_each_text(r.skor_profil) p
  GROUP BY p.key;
$$;

-- Poin: +10 per laporan selesai, +5 per temuan (sama dengan "Cara mendapatkan poin").
-- Lencana: Pejalan < 500 <= Penjaga Trotoar < 2000 <= Duta Aksesibilitas.
CREATE OR REPLACE FUNCTION hitung_poin_pengguna(uid UUID) RETURNS void LANGUAGE sql AS $$
  WITH t AS (
    SELECT count(*) AS laporan,
           coalesce(sum(10 + 5 * (SELECT count(*) FROM findings f JOIN images i ON i.id = f.image_id
                                  WHERE i.report_id = r.id)), 0) AS poin
    FROM reports r WHERE r.user_id = uid AND r.status = 'done'
  )
  UPDATE users SET total_reports = t.laporan, total_points = t.poin,
    badge = CASE WHEN t.poin >= 2000 THEN 'Duta Aksesibilitas'
                 WHEN t.poin >= 500 THEN 'Penjaga Trotoar' ELSE 'Pejalan' END
  FROM t WHERE users.id = uid;
$$;
