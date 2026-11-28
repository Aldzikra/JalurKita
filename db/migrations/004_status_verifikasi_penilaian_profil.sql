-- Review fase 3: status "menunggu verifikasi", penilaian 4 tingkat + alasan, konfirmasi
-- laporan duplikat, dan profil pengguna yang bisa diubah. Idempoten.

-- 1. Status: queued (menunggu analisis) → processing (dianalisis AI)
--    → verifikasi (confidence rendah / label pelapor / belum bisa dinilai) → done
ALTER TABLE reports DROP CONSTRAINT IF EXISTS reports_status_check;
ALTER TABLE reports ADD CONSTRAINT reports_status_check
  CHECK (status IN ('queued', 'processing', 'verifikasi', 'done', 'failed'));

-- 2. Penilaian: aman | perhatian | sulit | tidak_layak, + alasan singkat
ALTER TABLE reports ADD COLUMN IF NOT EXISTS penilaian TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS alasan TEXT;

-- 3. Laporan duplikat (radius & waktu berdekatan) tidak membuat laporan baru, tetapi dicatat
--    sebagai konfirmasi warga atas laporan yang sudah ada. Foto duplikat tidak disimpan.
CREATE TABLE IF NOT EXISTS konfirmasi_laporan (
  id BIGSERIAL PRIMARY KEY,
  report_id UUID NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS konfirmasi_unik_pengguna ON konfirmasi_laporan (report_id, user_id)
  WHERE user_id IS NOT NULL;

-- 4. Profil
ALTER TABLE users ADD COLUMN IF NOT EXISTS username TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS bio TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS show_avatar BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE users ADD COLUMN IF NOT EXISTS notif_status BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE users ADD COLUMN IF NOT EXISTS notif_mingguan BOOLEAN NOT NULL DEFAULT false;
CREATE UNIQUE INDEX IF NOT EXISTS users_username_unik ON users (lower(username)) WHERE username IS NOT NULL;

-- 5. Skor ruas & poin juga menghitung laporan "verifikasi" yang sudah berskor (sementara),
--    kategori 4 tingkat sama dengan scoring.kategori().
CREATE OR REPLACE FUNCTION hitung_skor_ruas(seg BIGINT) RETURNS void LANGUAGE sql AS $$
  DELETE FROM segment_scores WHERE segment_id = seg;
  INSERT INTO segment_scores (segment_id, profil, skor, kategori)
  SELECT seg, p.key, round(avg(p.value::numeric), 1),
         CASE WHEN avg(p.value::numeric) >= 75 THEN 'aman'
              WHEN avg(p.value::numeric) >= 50 THEN 'perhatian'
              WHEN avg(p.value::numeric) >= 25 THEN 'sulit' ELSE 'tidak_layak' END
  FROM (SELECT skor_profil FROM reports
        WHERE segment_id = seg AND skor_profil IS NOT NULL AND status IN ('done', 'verifikasi')
        ORDER BY created_at DESC LIMIT 5) r,
       jsonb_each_text(r.skor_profil) p
  GROUP BY p.key;
$$;

CREATE OR REPLACE FUNCTION hitung_poin_pengguna(uid UUID) RETURNS void LANGUAGE sql AS $$
  WITH t AS (
    SELECT count(*) AS laporan,
           coalesce(sum(10 + 5 * (SELECT count(*) FROM findings f JOIN images i ON i.id = f.image_id
                                  WHERE i.report_id = r.id)), 0) AS poin
    FROM reports r WHERE r.user_id = uid AND r.status IN ('done', 'verifikasi')
  )
  UPDATE users SET total_reports = t.laporan, total_points = t.poin,
    badge = CASE WHEN t.poin >= 2000 THEN 'Duta Aksesibilitas'
                 WHEN t.poin >= 500 THEN 'Penjaga Trotoar' ELSE 'Pejalan' END
  FROM t WHERE users.id = uid;
$$;

-- 6. Asal temuan: ai | pelapor | relawan (sebelumnya ditebak dari confidence)
ALTER TABLE findings ADD COLUMN IF NOT EXISTS sumber TEXT NOT NULL DEFAULT 'ai';
UPDATE findings SET sumber = 'relawan' WHERE terverifikasi AND sumber = 'ai';
UPDATE findings SET sumber = 'pelapor' WHERE NOT terverifikasi AND sumber = 'ai' AND abs(confidence - 0.6) < 0.001;

-- 7. Estimasi lebar bebas per laporan (sebelumnya hanya di findings, hilang bila tanpa temuan)
ALTER TABLE reports ADD COLUMN IF NOT EXISTS lebar_bebas_m REAL;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS lebar_estimasi BOOLEAN;
