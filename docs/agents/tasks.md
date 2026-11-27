# Backlog tugas

Kerjakan berurutan. Centang `[x]` saat selesai dan tambahkan catatan singkat bila ada keputusan baru.

## Fase 1: MVP end-to-end (target Maret 2027)

- [x] **T01 Koneksi DB di backend.** `POST /v1/reports` menyimpan baris `reports` (geom dari lat/lon) dan `images`. Selesai bila: tes integrasi dengan PostGIS di Docker lolos.
  - Catatan (2026-11-27): `tenant_id` masih NULL sampai auth (T12). Koneksi psycopg per request, tanpa pool. Tes: `backend/app/test_main.py` (skip bila DB tidak terjangkau; Celery di-mock); dependensi tes di `backend/requirements-dev.txt`. `lat`/`lon`/`sumber` divalidasi → 422.
- [ ] **T02 Simpan foto ke MinIO.** Ganti penyimpanan lokal `UPLOAD_DIR` dengan object storage privat. Selesai bila: path di `images.storage_path` menunjuk objek MinIO.
- [ ] **T03 Anonimisasi nyata.** Tambah detektor wajah & plat (ONNX) di `cv.py`, isi kotak untuk `anonimisasi()`, set `images.blurred = true`. Selesai bila: tes dengan gambar sintetis lolos dan file asli tidak tersisa.
- [ ] **T04 Inferensi YOLO ONNX.** Implementasikan `deteksi_objek()` dengan onnxruntime (preprocess 640, NMS). Selesai bila: dengan model contoh, tes mengembalikan `Deteksi` berformat benar.
- [ ] **T05 Segmentasi trotoar.** Ganti placeholder dengan SegFormer (ONNX). Selesai bila: mask biner sesuai ukuran gambar.
- [ ] **T06 Kalibrasi skala.** Estimasi meter/piksel dari ubin guiding block (30 cm); fallback konstanta dengan flag `estimasi=true`.
- [ ] **T07 Map-matching.** Cocokkan titik laporan ke `segments` terdekat ≤ 15 m (`ST_DWithin` + `ST_Distance`). Selesai bila: tes SQL dengan ruas sintetis lolos.
- [ ] **T08 Simpan temuan & hitung skor.** `tasks.py` menulis `findings`, lalu menghitung ulang `segment_scores` untuk ruas terdampak memakai `scoring.py`.
- [ ] **T09 Impor ruas OSM.** Skrip `scripts/import_osm.py` (osmnx / pyrosm) untuk satu kota → tabel `segments`.
- [ ] **T10 Endpoint baca.** `GET /v1/findings?bbox=`, `GET /v1/segments/{id}/score?profil=`.
- [ ] **T11 Dashboard MVP.** Next.js + MapLibre: peta ruas berwarna sesuai skor, filter profil, panel detail temuan.

## Fase 2: GEMASTIK

- [ ] T12 Auth JWT + role, API key ter-hash, rate limit Redis
- [ ] T13 Antrean verifikasi relawan (`confidence < 0.5`) + `POST /v1/findings/{id}/verify`
- [ ] T14 Tiket perbaikan + deteksi ulang foto sesudah
- [ ] T15 Routing pgRouting per profil (`GET /v1/route`)
- [ ] T16 Metering `usage_logs` + `GET /v1/usage`
- [ ] T17 Aplikasi warga Flutter dengan blur on-device (TFLite)
- [ ] T18 Kelas tambahan: `curb_ramp`, `tiang_pohon`, `trotoar_terputus`
- [ ] T19 Monitoring (Prometheus, Grafana, Sentry) + CI GitHub Actions

## Di luar kode (untuk tim)

- [ ] Kumpulkan 3.000 foto trotoar dari 2 kota, anotasi di Roboflow/CVAT
- [ ] Hubungi komunitas disabilitas lokal untuk validasi bobot skor
- [ ] Cek konferensi IEEE Indonesia (ICITEE, ISRITI) sebelum klaim "pertama"
