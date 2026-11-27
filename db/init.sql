CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE tenants (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  nama TEXT NOT NULL,
  kota TEXT NOT NULL,
  plan TEXT NOT NULL DEFAULT 'free',
  kuota_bulanan INT NOT NULL DEFAULT 1000,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID REFERENCES tenants(id),
  role TEXT NOT NULL CHECK (role IN ('warga','relawan','admin','petugas')),
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE api_keys (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  key_hash TEXT NOT NULL UNIQUE,
  aktif BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE segments (
  id BIGSERIAL PRIMARY KEY,
  osm_way_id BIGINT,
  kota TEXT NOT NULL,
  geom GEOMETRY(LineString, 4326) NOT NULL,
  panjang_m DOUBLE PRECISION NOT NULL
);
CREATE INDEX segments_geom_idx ON segments USING GIST (geom);

CREATE TABLE reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID REFERENCES tenants(id),
  user_id UUID REFERENCES users(id),
  sumber TEXT NOT NULL CHECK (sumber IN ('warga','dashcam','streetview')),
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','processing','done','failed')),
  geom GEOMETRY(Point, 4326) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX reports_geom_idx ON reports USING GIST (geom);

CREATE TABLE images (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  report_id UUID NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  storage_path TEXT NOT NULL,
  blurred BOOLEAN NOT NULL DEFAULT false,
  captured_at TIMESTAMPTZ
);

CREATE TABLE findings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  image_id UUID NOT NULL REFERENCES images(id) ON DELETE CASCADE,
  segment_id BIGINT REFERENCES segments(id),
  kelas TEXT NOT NULL,
  bbox REAL[4] NOT NULL,
  confidence REAL NOT NULL,
  keparahan SMALLINT NOT NULL DEFAULT 1 CHECK (keparahan BETWEEN 1 AND 3),
  lebar_bebas_m REAL,
  terverifikasi BOOLEAN NOT NULL DEFAULT false,
  geom GEOMETRY(Point, 4326),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX findings_segment_idx ON findings (segment_id);
CREATE INDEX findings_geom_idx ON findings USING GIST (geom);

CREATE TABLE verifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  finding_id UUID NOT NULL REFERENCES findings(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES users(id),
  keputusan TEXT NOT NULL CHECK (keputusan IN ('benar','salah','koreksi')),
  label_koreksi TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE segment_scores (
  segment_id BIGINT NOT NULL REFERENCES segments(id),
  profil TEXT NOT NULL CHECK (profil IN ('kursi_roda','tunanetra','lansia')),
  skor REAL NOT NULL,
  kategori TEXT NOT NULL,
  dihitung_pada TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (segment_id, profil)
);

CREATE TABLE tickets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  segment_id BIGINT NOT NULL REFERENCES segments(id),
  finding_ids UUID[] NOT NULL,
  status TEXT NOT NULL DEFAULT 'baru' CHECK (status IN ('baru','dikerjakan','selesai')),
  petugas_id UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  ditutup_pada TIMESTAMPTZ
);

CREATE TABLE usage_logs (
  id BIGSERIAL PRIMARY KEY,
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  endpoint TEXT NOT NULL,
  jumlah INT NOT NULL DEFAULT 1,
  waktu TIMESTAMPTZ NOT NULL DEFAULT now()
);
