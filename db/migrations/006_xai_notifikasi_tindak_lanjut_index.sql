-- Review fase 5: penjelasan AI, notifikasi in-app, tindak lanjut pemda, index performa. Idempoten.

-- 1. Explainable AI: alasan per temuan (dari Gemini) dan penjelasan skor per laporan
ALTER TABLE findings ADD COLUMN IF NOT EXISTS alasan TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS penjelasan TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS model_ai TEXT;
-- lebar dari placeholder segmentasi + skala konstanta tidak bermakna (mis. 6,4 m); kosongkan
UPDATE reports SET lebar_bebas_m = NULL WHERE lebar_estimasi IS TRUE AND model_ai IS NULL;

-- 2. Tindak lanjut pemda per laporan
ALTER TABLE reports ADD COLUMN IF NOT EXISTS tindak_lanjut_pada TIMESTAMPTZ;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS tindak_lanjut_catatan TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS tindak_lanjut_oleh UUID REFERENCES users(id) ON DELETE SET NULL;

-- 3. Notifikasi in-app
CREATE TABLE IF NOT EXISTS notifikasi (
  id BIGSERIAL PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  jenis TEXT NOT NULL CHECK (jenis IN ('analisis_selesai', 'perlu_verifikasi', 'diverifikasi', 'ditolak',
                                       'ditindaklanjuti', 'badge')),
  judul TEXT NOT NULL,
  isi TEXT,
  report_id UUID REFERENCES reports(id) ON DELETE CASCADE,
  dibaca BOOLEAN NOT NULL DEFAULT false,
  dibuat TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS notifikasi_user_idx ON notifikasi (user_id, dibaca, dibuat DESC);

-- 4. Poin & lencana + notifikasi bila lencana naik
CREATE OR REPLACE FUNCTION hitung_poin_pengguna(uid UUID) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  lama TEXT;
  baru TEXT;
BEGIN
  SELECT badge INTO lama FROM users WHERE id = uid;
  WITH t AS (
    SELECT count(*) AS laporan,
           coalesce(sum(10 + 5 * (SELECT count(*) FROM findings f JOIN images i ON i.id = f.image_id
                                  WHERE i.report_id = r.id)), 0) AS poin
    FROM reports r WHERE r.user_id = uid AND r.status IN ('done', 'verifikasi')
  )
  UPDATE users SET total_reports = t.laporan, total_points = t.poin,
    badge = CASE WHEN t.poin >= 2000 THEN 'Duta Aksesibilitas'
                 WHEN t.poin >= 500 THEN 'Penjaga Trotoar' ELSE 'Pejalan' END
  FROM t WHERE users.id = uid
  RETURNING users.badge INTO baru;
  -- hanya kenaikan lencana yang dirayakan (bukan turun karena laporan dihapus)
  IF baru IS DISTINCT FROM lama AND (lama = 'Pejalan' OR (lama = 'Penjaga Trotoar' AND baru = 'Duta Aksesibilitas')) THEN
    INSERT INTO notifikasi (user_id, jenis, judul, isi)
    VALUES (uid, 'badge', 'Badge baru: ' || baru, 'Selamat! Kontribusimu membuka badge ' || baru || '.');
  END IF;
END;
$$;

-- 5. Index untuk query yang sering dipakai (feed, detail, peta, dashboard)
CREATE INDEX IF NOT EXISTS images_report_idx ON images (report_id);
CREATE INDEX IF NOT EXISTS findings_image_idx ON findings (image_id);
CREATE INDEX IF NOT EXISTS findings_kelas_idx ON findings (kelas);
CREATE INDEX IF NOT EXISTS reports_status_waktu_idx ON reports (status, created_at DESC);
CREATE INDEX IF NOT EXISTS reports_penilaian_idx ON reports (penilaian);
CREATE INDEX IF NOT EXISTS segment_scores_profil_skor_idx ON segment_scores (profil, skor);
CREATE INDEX IF NOT EXISTS konfirmasi_report_idx ON konfirmasi_laporan (report_id);
CREATE INDEX IF NOT EXISTS audit_user_idx ON audit_log (user_id, waktu DESC);
CREATE INDEX IF NOT EXISTS segments_geog_idx ON segments USING GIST ((geom::geography));

-- 6. Peristiwa sistem untuk monitoring (error server, upload/AI/worker gagal). Isi tanpa data sensitif.
CREATE TABLE IF NOT EXISTS peristiwa_sistem (
  id BIGSERIAL PRIMARY KEY,
  jenis TEXT NOT NULL,          -- server_error | upload_gagal | ai_gagal | worker_gagal | login_gagal
  pesan TEXT NOT NULL,
  request_id TEXT,
  detail JSONB,
  waktu TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS peristiwa_waktu_idx ON peristiwa_sistem (waktu DESC);
CREATE INDEX IF NOT EXISTS peristiwa_jenis_idx ON peristiwa_sistem (jenis, waktu DESC);
