-- Profil pengguna untuk papan peringkat & kartu laporan, ringkasan per laporan,
-- dan atribusi foto berlisensi (CC BY / BY-SA wajib mencantumkan pembuat). Idempoten.
-- Catatan: TIDAK ada kolom path foto asli; gambar asli tidak pernah disimpan (UU PDP, AGENTS.md).
ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS total_reports INT NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS total_points INT NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS badge TEXT NOT NULL DEFAULT 'Pejalan';
ALTER TABLE users ADD COLUMN IF NOT EXISTS show_name BOOLEAN NOT NULL DEFAULT true;

ALTER TABLE reports ADD COLUMN IF NOT EXISTS road_name TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS accessibility_score REAL;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS ai_summary TEXT;
CREATE INDEX IF NOT EXISTS reports_user_idx ON reports (user_id);

ALTER TABLE images ADD COLUMN IF NOT EXISTS atribusi TEXT;
