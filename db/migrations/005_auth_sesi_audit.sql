-- Autentikasi JWT: peran RBAC, sesi refresh token (hash, bisa dicabut & dirotasi),
-- percobaan login (rate limit / brute force), audit log, perceptual hash foto. Idempoten.

-- 1. Peran: citizen | volunteer | admin | super_admin (+ petugas untuk tiket nanti)
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
UPDATE users SET role = CASE role WHEN 'warga' THEN 'citizen' WHEN 'relawan' THEN 'volunteer' ELSE role END
WHERE role IN ('warga', 'relawan');
ALTER TABLE users ADD CONSTRAINT users_role_check
  CHECK (role IN ('citizen', 'volunteer', 'admin', 'super_admin', 'petugas'));
ALTER TABLE users ALTER COLUMN role SET DEFAULT 'citizen';

-- 2. Sesi per perangkat. Hanya hash SHA-256 refresh token yang disimpan; `hash_lama` menyimpan
--    token sebelum rotasi terakhir untuk mendeteksi pemakaian ulang (token dicuri).
CREATE TABLE IF NOT EXISTS sesi (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  refresh_hash TEXT NOT NULL UNIQUE,
  hash_lama TEXT,
  perangkat TEXT,
  ip TEXT,
  dibuat TIMESTAMPTZ NOT NULL DEFAULT now(),
  terakhir_dipakai TIMESTAMPTZ NOT NULL DEFAULT now(),
  kedaluwarsa TIMESTAMPTZ NOT NULL,
  dicabut TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS sesi_user_idx ON sesi (user_id);
CREATE INDEX IF NOT EXISTS sesi_hash_lama_idx ON sesi (hash_lama);

-- 3. Percobaan login untuk rate limit per IP dan penguncian sementara per email
CREATE TABLE IF NOT EXISTS percobaan_login (
  id BIGSERIAL PRIMARY KEY,
  email TEXT NOT NULL,
  ip TEXT,
  berhasil BOOLEAN NOT NULL,
  waktu TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS percobaan_email_idx ON percobaan_login (lower(email), waktu DESC);
CREATE INDEX IF NOT EXISTS percobaan_ip_idx ON percobaan_login (ip, waktu DESC);

-- 4. Audit log: login, logout, unggah, ubah profil, verifikasi, hapus, ubah peran
CREATE TABLE IF NOT EXISTS audit_log (
  id BIGSERIAL PRIMARY KEY,
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  aksi TEXT NOT NULL,
  target TEXT,
  ip TEXT,
  perangkat TEXT,
  detail JSONB,
  waktu TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_waktu_idx ON audit_log (waktu DESC);

-- 5. Perceptual hash (dHash 64-bit) foto asli untuk deteksi duplikat; tidak bisa dibalik jadi gambar
ALTER TABLE reports ADD COLUMN IF NOT EXISTS phash BIGINT;

-- 6. Rincian penalti per temuan per profil (ditulis worker) untuk "Detail penilaian skor"
ALTER TABLE reports ADD COLUMN IF NOT EXISTS rincian_skor JSONB;

-- 7. Status 'ditolak' (hasil verifikasi relawan): disembunyikan dari publik, tetap terlihat pelapor
ALTER TABLE reports DROP CONSTRAINT IF EXISTS reports_status_check;
ALTER TABLE reports ADD CONSTRAINT reports_status_check
  CHECK (status IN ('queued', 'processing', 'verifikasi', 'done', 'failed', 'ditolak'));
