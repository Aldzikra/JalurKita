# Roadmap JalurKita

Terakhir diperbarui: 2026-11-28 · Fase aktif: **Fase 1, Data dan model** (review fase 4 selesai: scoring, navigasi, duplikat, leaderboard, statistik)

Status: ⬜ belum · 🟨 berjalan · ✅ selesai · ⛔ terblokir

## Ringkasan fase

| Fase | Waktu | Status | Gerbang keluar |
| --- | --- | --- | --- |
| 1. Data dan model | Des 2026 – Jan 2027 | 🟨 | YOLO mAP50 ≥ 0,6 pada data lokal |
| 2. Service inti | Feb – Mar 2027 | 🟨 | MVP jalan penuh: foto → skor → peta |
| 3. Hackathon + pilot | Apr – Mei 2027 | ⬜ | Data pilot 1 kota + testimoni relawan |
| 4. GEMASTIK 2027 | Jun – Jul 2027 | ⬜ | Proposal terkirim, demo stabil |

## Fase 1: Data dan model

| ID | Pekerjaan | Status | Catatan |
| --- | --- | --- | --- |
| R1.1 | Kerangka repo, skema DB, scoring + tes | ✅ | 2026-11-27 |
| R1.2 | Riset literatur & dokumen perancangan | ✅ | `docs/` |
| R1.2b | Prototipe UI + brand (logo, palet) | ✅ | `frontend/prototype/`, `docs/brand/` |
| R1.3 | Kumpulkan 3.000 foto trotoar (2 kota) | ⬜ | Tugas tim |
| R1.4 | Anotasi 4 kelas MVP | ⬜ | Roboflow / CVAT |
| R1.5 | Latih YOLO baseline + ekspor ONNX | ⬜ | `ml/scripts/train.py` |
| R1.6 | Pipeline CV nyata (T03–T06) | ✅ | 2026-11-27: kode + tes siap; butuh model `wajah`/`plat`/`segformer` dan `detector` dari R1.5 |

## Fase 2: Service inti

| ID | Pekerjaan | Status | Catatan |
| --- | --- | --- | --- |
| R2.1 | Backend ↔ PostGIS + MinIO (T01–T02) | ✅ | 2026-11-27 |
| R2.2 | Map-matching + impor OSM (T07, T09) | ✅ | 2026-11-27 |
| R2.3 | Simpan temuan + hitung skor (T08) | ✅ | 2026-11-27; `guiding_block` sementara tidak masuk skor |
| R2.4 | Endpoint baca (T10) | ✅ | 2026-11-27; + `GET /v1/segments?bbox=` GeoJSON |
| R2.5 | Dashboard peta MVP (T11) | ✅ | 2026-11-27 |

## Fase 3: Hackathon + pilot

| ID | Pekerjaan | Status | Catatan |
| --- | --- | --- | --- |
| R3.1 | Deploy VPS + domain + HTTPS | ⬜ | |
| R3.2 | Demo script & pitch deck | ⬜ | |
| R3.3 | Pilot dengan komunitas disabilitas | ⬜ | Validasi bobot skor |
| R3.4 | Ikut 1–2 hackathon | ⬜ | |

## Fase 4: GEMASTIK 2027

| ID | Pekerjaan | Status | Catatan |
| --- | --- | --- | --- |
| R4.1 | Auth, API key, rate limit (T12) | 🟨 | 2026-11-28: JWT + RBAC + sesi + audit + rate limit login selesai; API key pihak ketiga belum |
| R4.2 | Verifikasi relawan + tiket (T13–T14) | 🟨 | 2026-11-28: antrean & keputusan relawan (T13) selesai; tiket (T14) belum |
| R4.3 | Routing aksesibel (T15) | ⬜ | |
| R4.4 | Aplikasi warga Flutter (T17) | ⬜ | |
| R4.5 | Proposal + metrik validasi | ⬜ | Cek panduan GEMASTIK 2027 |

## Log perubahan

| Tanggal | Perubahan |
| --- | --- |
| 2026-11-27 | Roadmap dibuat; R1.1 dan R1.2 selesai |
| 2026-11-27 | T01 selesai: `POST /v1/reports` menyimpan `reports` + `images` ke PostGIS, tes integrasi lolos; R2.1 🟨 |
| 2026-11-27 | Prototipe UI interaktif dan logo JalurKita ditambahkan |
| 2026-11-27 | T02–T11 selesai: foto ke MinIO privat, anonimisasi fail-safe (YuNet + plat), YOLO/SegFormer ONNX, kalibrasi skala, map-matching 15 m, findings + skor, impor OSM, endpoint baca, peta MapLibre. Alur foto → skor → peta jalan end-to-end tanpa model terlatih. Fase 2 🟨: gerbang keluar menunggu detector R1.5 |
| 2026-11-27 | Commit seluruh perubahan secara berkala sesuai ticketing: T01/T02 (Koneksi DB + MinIO), T03-T06 (Pipeline CV), T07-T08 (Map-matching + skor), T10-T11 (Endpoint + Dashboard), infrastrusi & tes |
| 2026-11-27 | Frontend memakai data API (beranda, sorotan, statistik, unggah nyata); highlight "Laporan terbaru"; motion + carousel mobile. Backend: `GET /v1/stats`, `/v1/reports`, `/v1/reports/{id}/foto`; migrasi 001 (`segments.nama`, `reports.segment_id`). Skrip dataset Mapillary untuk Buahbatu. Pengguna/poin/peringkat masih demo sampai T12 |
| 2026-11-28 | Review fase 2: skoring direvisi (skor per foto, ruas = rata-rata 5 laporan, profil `umum`, bobot konstruksi/sampah, laporan tanpa model/label = menunggu penilaian; migrasi 003, `make rescore`); halaman detail `/laporan/[id]`; hapus laporan oleh pemilik; input nama jalan + tanda kondisi oleh pelapor; peta menampilkan titik laporan, default pejalan kaki umum; perbaikan bug polling unggah (StrictMode) |
| 2026-11-28 | Review fase 3: cegah duplikat (15 m / 30 menit → konfirmasi), status 4 tahap (`verifikasi`), penilaian Aman / Perlu Perhatian / Sulit Diakses / Tidak Layak + alasan dan kondisi sulit diakses baru, halaman hasil analisis (foto + bbox, skor, stepper), halaman profil (foto, username, bio, privasi, notifikasi, statistik, pencapaian, riwayat), lapisan desain MD3 + navigation bar mobile; migrasi 004 |
| 2026-11-28 | Review fase 3b: JWT auth (register/login/refresh rotasi/logout/logout-all, Argon2id, sesi per perangkat, RBAC 4 peran, middleware, `/v1/me`, audit log, rate limit & brute force login, security headers, CORS), identitas tidak lagi dari browser; duplikat dengan perceptual hash (`make dedup` untuk data lama); verifikasi relawan + status `ditolak`; detail penilaian skor; halaman masuk/daftar/lupa & reset (placeholder)/sesi/verifikasi/admin; migrasi 005 |
| 2026-11-28 | Fix fase 4: skor umum dari rerata 3 profil (kursi roda/tunanetra/lansia), navigasi laporan ke home, batalkan verifikasi admin, duplikat road name (Gasibu vs Asia Afrika), kosongkan leaderboard jika tidak ada data, tambah bar chart kuning di statistik |
