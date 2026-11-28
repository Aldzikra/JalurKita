# AGENTS.md — panduan untuk AI agent

Baca file ini dulu sebelum mengubah apa pun. Lalu baca `docs/agents/` sesuai tugas.

## Apa project ini

JalurKita: layanan (SaaS + API multi-tenant) yang mengaudit aksesibilitas trotoar dari foto. Alurnya: foto + GPS → blur wajah/plat → segmentasi trotoar → deteksi objek (YOLO) → lebar bebas → map-matching ke ruas OSM → skor per ruas per profil disabilitas → dashboard pemda, API publik, routing.

Target: hackathon dan GEMASTIK 2027 (Kota Cerdas). Prioritas sekarang = **MVP end-to-end**, bukan fitur lengkap.

## Peta repo

| Path | Isi | Status |
| --- | --- | --- |
| `backend/app/main.py`, `backend/app/auth.py` | FastAPI: laporan, peta, statistik, `/v1/me`, verifikasi, admin; `auth.py` = JWT, sesi, RBAC, rate limit login | Identitas hanya dari JWT; lihat OpenAPI di `/docs` |
| `worker/tasks.py` | Celery task `proses_laporan`: unduh → anonimisasi → simpan `anon/` → hapus mentah → map-matching → findings → skor | Selesai (T02, T07, T08) |
| `worker/pipeline/cv.py` | Anonimisasi, segmentasi, deteksi, skala, lebar bebas (ONNX dari `MODEL_DIR`) | Kode selesai (T03–T06); tanpa model: blur penuh, segmentasi placeholder, deteksi kosong |
| `worker/pipeline/scoring.py` | Rumus skor + bobot per profil | Selesai, ada tes |
| `db/init.sql` | Skema PostgreSQL + PostGIS | Selesai (belum ada migrasi) |
| `ml/` | Dataset YOLO, skrip latih → `ml/models/detector.onnx` | Belum ada data |
| `frontend/prototype/` | Prototipe UI interaktif (HTML), acuan visual dan alur pengguna | Selesai |
| `frontend/` | Dashboard Next.js; `/peta` = MapLibre + API (T11), halaman lain data demo | Berjalan |
| `scripts/import_osm.py` | Impor ruas pejalan kaki OSM (+ nama jalan) → `segments` (T09) | Selesai |
| `scripts/dataset_mapillary.py` | Unduh foto Mapillary (CC BY-SA) satu area → `ml/data/raw/` untuk anotasi | Selesai; butuh `MAPILLARY_TOKEN` |
| `db/migrations/` | Migrasi bernomor, idempoten; `make migrate` (otomatis di `make infra`) | 001: `segments.nama`, `reports.segment_id` |
| `mobile/` | Aplikasi Flutter | Belum dibuat; ikuti `frontend/prototype/` |
| `ROADMAP.md` | Fase, status, log perubahan | Diperbarui tiap tugas selesai |
| `docs/` | Riset, perancangan, panduan agent | Referensi |

## Sumber kebenaran

0. `ROADMAP.md`: posisi project sekarang, fase aktif, dan apa berikutnya
1. `docs/perancangan/dokumen-perancangan-sistem.md`: kebutuhan (F-xx, NF-xx), API, skema, scoring
2. `docs/agents/conventions.md`: gaya kode dan aturan
3. `docs/agents/tasks.md`: backlog berurutan dengan kriteria selesai
4. `docs/agents/glossary.md`: istilah domain (Indonesia ↔ kode)
5. `docs/laporan-riset-literatur.md`: dasar ilmiah; kutip dari sini, jangan mengarang referensi

Jika kode dan dokumen perancangan bertentangan, ikuti dokumen dan catat perbedaannya di PR / ringkasan kerja.

## Perintah

```bash
make help                              # ringkasan: setup, up, infra, api, worker, web, test, import-osm
docker compose up --build              # seluruh stack
docker compose up -d db minio         # layanan untuk tes integrasi (tes di-skip bila tidak terjangkau)
cd worker && pip install -r requirements-dev.txt && pytest -q   # tes worker (env sama dengan backend)
cd backend && DATABASE_URL=postgresql://jalurkita:jalurkita@localhost:5432/jalurkita S3_ENDPOINT=localhost:9000 pytest -q  # tes backend (pip install -r requirements-dev.txt)
DATABASE_URL=... python scripts/import_osm.py --kota bandung --tempat "Kota Bandung, Jawa Barat, Indonesia"  # impor ruas
cd backend && uvicorn app.main:app --reload   # API lokal (butuh Redis)
cd ml && python scripts/train.py --epochs 100 # latih model
```

## Aturan wajib

- **Identitas hanya dari JWT.** Jangan pernah menerima `user_id`/`reporter_id` dari klien; pakai dependency `wajib_login`, `pengguna_opsional`, atau `butuh_peran` di `app/auth.py`.

- **Privasi dulu.** Gambar tidak boleh disimpan atau dikirim ke mana pun sebelum `anonimisasi()`. Jangan pernah menyimpan gambar asli. Jangan commit foto mentah ke git.
- **Gateway tidak menjalankan model.** Semua inferensi lewat Celery.
- **Setiap query bisnis difilter `tenant_id`.**
- **Koordinat selalu EPSG:4326, urutan (lon, lat) di PostGIS**, (lat, lon) hanya di form API.
- **Jangan ubah bobot skor** di `scoring.py` tanpa mencatat alasannya; bobot itu harus divalidasi dengan komunitas disabilitas.
- **Jangan menambah kelas deteksi** tanpa memperbarui `ml/configs/dataset.yaml`, `KELAS_MVP`, `BOBOT`, dan tabel kelas di dokumen perancangan sekaligus.
- Jangan commit `.env`, model `.onnx`, atau isi `ml/data/`.
- Tambah tes untuk setiap logika baru (scoring, lebar bebas, map-matching).
- Teks untuk pengguna dalam Bahasa Indonesia; identifier kode boleh Indonesia sesuai glosarium.

## Aturan update roadmap (wajib)

Setiap kali menyelesaikan sebuah tugas, sebelum mengakhiri sesi:

1. Centang tugasnya di `docs/agents/tasks.md`
2. Perbarui `ROADMAP.md`:
   - ubah status item terkait (⬜ → 🟨 saat mulai, 🟨 → ✅ saat selesai, ⛔ bila terblokir + alasannya di kolom Catatan)
   - perbarui tanggal "Terakhir diperbarui" dan "Fase aktif"
   - tambah satu baris di **Log perubahan**: tanggal + apa yang selesai/berubah
3. Bila semua item fase selesai dan gerbang keluar terpenuhi, tandai fase ✅ dan pindahkan "Fase aktif" ke fase berikutnya
4. Jangan menghapus baris log lama; jangan menandai ✅ bila tes belum lolos

## Definisi selesai

Tes lolos, `docker compose up` tetap jalan, endpoint baru tercatat di OpenAPI, `docs/agents/tasks.md` dan `ROADMAP.md` diperbarui (centang tugas, tambah catatan bila ada keputusan baru).
