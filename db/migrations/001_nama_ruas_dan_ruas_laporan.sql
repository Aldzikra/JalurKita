-- Nama jalan dari OSM untuk tampilan, dan ruas hasil map-matching per laporan
-- (laporan tanpa temuan pun tetap tercatat ruasnya). Idempoten.
ALTER TABLE segments ADD COLUMN IF NOT EXISTS nama TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS segment_id BIGINT REFERENCES segments(id);
CREATE INDEX IF NOT EXISTS reports_segment_idx ON reports (segment_id);
CREATE INDEX IF NOT EXISTS reports_created_idx ON reports (created_at DESC);
