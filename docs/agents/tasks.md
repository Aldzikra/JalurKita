# Backlog tugas

Kerjakan berurutan. Centang `[x]` saat selesai dan tambahkan catatan singkat bila ada keputusan baru.

## Fase 1: MVP end-to-end (target Maret 2027)

- [x] **T01 Koneksi DB di backend.** `POST /v1/reports` menyimpan baris `reports` (geom dari lat/lon) dan `images`. Selesai bila: tes integrasi dengan PostGIS di Docker lolos.
  - Catatan (2026-11-27): `tenant_id` masih NULL sampai auth (T12). Koneksi psycopg per request, tanpa pool. Tes: `backend/app/test_main.py` (skip bila DB tidak terjangkau; Celery di-mock); dependensi tes di `backend/requirements-dev.txt`. `lat`/`lon`/`sumber` divalidasi → 422.
- [x] **T02 Simpan foto ke MinIO.** Ganti penyimpanan lokal `UPLOAD_DIR` dengan object storage privat. Selesai bila: path di `images.storage_path` menunjuk objek MinIO.
  - Catatan (2026-11-27): bucket privat `S3_BUCKET` (default `jalurkita-foto`), dibuat otomatis tanpa policy publik. Gateway menulis `s3://<bucket>/mentah/<report_id>`; worker menggantinya dengan `anon/<report_id>.jpg`. Env `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_SECURE`. Image `minio/minio` tidak lagi bisa di-pull dari Docker Hub → compose memakai `cgr.dev/chainguard/minio`. Celery dinaikkan ke 5.6 (5.4 + kombu 5.7 + redis-py 5 membuat worker crash saat start).
- [x] **T03 Anonimisasi nyata.** Tambah detektor wajah & plat (ONNX) di `cv.py`, isi kotak untuk `anonimisasi()`, set `images.blurred = true`. Selesai bila: tes dengan gambar sintetis lolos dan file asli tidak tersisa.
  - Catatan (2026-11-27): wajah = YuNet (`MODEL_DIR/wajah.onnx`, `cv2.FaceDetectorYN`), plat = YOLO satu kelas (`plat.onnx`). **Fail-safe:** bila salah satu model tidak ada, seluruh gambar diburamkan. Blur = kecilkan ROI ke ≤ 8 px lalu besarkan (Gaussian 51 tidak cukup untuk wajah besar). Analisis CV berjalan pada gambar teranonimisasi; encode ulang JPEG membuang EXIF. Objek `mentah/` selalu dihapus di `finally` (sukses maupun gagal), jadi laporan gagal tidak bisa diulang. Model plat belum ada sumbernya.
- [x] **T04 Inferensi YOLO ONNX.** Implementasikan `deteksi_objek()` dengan onnxruntime (preprocess 640, NMS). Selesai bila: dengan model contoh, tes mengembalikan `Deteksi` berformat benar.
  - Catatan (2026-11-27): format keluaran ekspor ultralytics `(1, 4+nc, N)`, letterbox 640 padding 114, `cv2.dnn.NMSBoxesBatched` (per kelas), conf 0,25 / IoU 0,45. Tes memakai ONNX konstan buatan `onnx.helper` (`worker/requirements-dev.txt`).
- [x] **T05 Segmentasi trotoar.** Ganti placeholder dengan SegFormer (ONNX). Selesai bila: mask biner sesuai ukuran gambar.
  - Catatan (2026-11-27): `segformer.onnx` diasumsikan Cityscapes (input 512, normalisasi ImageNet, kelas 1 = sidewalk). Tanpa model tetap placeholder setengah bawah agar alur jalan.
- [x] **T06 Kalibrasi skala.** Estimasi meter/piksel dari ubin guiding block (30 cm); fallback konstanta dengan flag `estimasi=true`.
  - Catatan (2026-11-27): `0,30 / median(lebar bbox guiding_block)`, perspektif diabaikan (ditandai `ponytail:`). Temuan `lebar_sempit` hanya dibuat bila skala **bukan** estimasi (keparahan 3 bila < 0,6 m, 2 bila < 0,9 m).
- [x] **T07 Map-matching.** Cocokkan titik laporan ke `segments` terdekat ≤ 15 m (`ST_DWithin` + `ST_Distance`). Selesai bila: tes SQL dengan ruas sintetis lolos.
  - Catatan (2026-11-27): `tasks.cocokkan_ruas`, jarak geography (meter). Cast `::geography` tidak memakai indeks GiST; tambah indeks ekspresi lewat migrasi bila `segments` besar.
- [x] **T08 Simpan temuan & hitung skor.** `tasks.py` menulis `findings`, lalu menghitung ulang `segment_scores` untuk ruas terdampak memakai `scoring.py`.
  - Catatan (2026-11-27): status laporan `processing → done/failed`. Ruas yang cocok selalu dihitung ulang (tanpa temuan = 100, artinya sudah diaudit; tanpa baris skor = belum diaudit). **Keputusan terbuka:** `guiding_block` dikecualikan dari skor karena model belum membedakan ubin utuh vs rusak (ubin utuh akan dihukum). Temuan menumpuk tanpa dedup/peluruhan waktu. Bobot `scoring.py` tidak diubah.
- [x] **T09 Impor ruas OSM.** Skrip `scripts/import_osm.py` (osmnx / pyrosm) untuk satu kota → tabel `segments`.
  - Catatan (2026-11-27): osmnx 2, jaringan `walk`, graf dijadikan undirected (satu baris per ruas). `--tempat` atau `--bbox`; menolak impor ulang kota yang sudah ada. Diuji pada bbox kecil Bandung (321 ruas). Nama jalan OSM belum disimpan (butuh kolom + migrasi).
- [x] **T10 Endpoint baca.** `GET /v1/findings?bbox=`, `GET /v1/segments/{id}/score?profil=`.
  - Catatan (2026-11-27): ditambah `GET /v1/segments?bbox=&profil=` (GeoJSON + skor) sebagai pengganti sementara `/v1/scores/tiles/{z}/{x}/{y}` di dokumen perancangan. Batas 2.000 baris per permintaan. Belum difilter `tenant_id` sampai auth (T12).
- [x] **T11 Dashboard MVP.** Next.js + MapLibre: peta ruas berwarna sesuai skor, filter profil, panel detail temuan.
  - Catatan (2026-11-27): `/peta` memakai MapLibre + basemap OpenFreeMap (tanpa API key). Browser memanggil `/api/*` yang di-rewrite Next ke `API_URL` (default `http://localhost:8000`), jadi tanpa CORS. Data dimuat ulang tiap `moveend` pada zoom ≥ 13. Halaman lain masih memakai data demo.

## Fase 2: GEMASTIK

- [x] T12 Auth JWT + role, API key ter-hash, rate limit Redis
  - Catatan (2026-11-28): JWT HS256 (access 15 menit di memori; refresh 7 hari di cookie httpOnly SameSite=Strict, hash SHA-256 di tabel `sesi`, dirotasi, pemakaian ulang mencabut sesi), Argon2id, peran citizen/volunteer/admin/super_admin, middleware + dependency (`backend/app/auth.py`), `/v1/me`, sesi per perangkat, audit log, security headers, CORS. Rate limit login memakai tabel `percobaan_login` di Postgres (bukan Redis): 5 gagal/email/15 menit, 30/IP. **Belum:** API key pihak ketiga (tabel `api_keys` sudah ada), rate limit umum per endpoint, reset password lewat email.
- [x] T13 Antrean verifikasi relawan (`confidence < 0.5`) + `POST /v1/findings/{id}/verify`
  - Catatan (2026-11-28): per laporan, bukan per temuan: `GET /v1/verifikasi`, `POST /v1/reports/{id}/verifikasi` (setuju + kondisi final / tolak → status `ditolak`), dinilai ulang worker (`verifikasi_laporan`). Relawan tidak bisa memverifikasi laporan sendiri.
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
