# Konvensi kode

## Python (backend, worker, ml)

- Python 3.12, type hints wajib di fungsi publik, `dataclass` atau Pydantic untuk struktur data
- Format: `ruff format`; lint: `ruff check`
- Tes: `pytest`, file `test_*.py` di samping modul; fungsi CV dites dengan gambar sintetis kecil (numpy), bukan foto asli
- Konfigurasi dari environment variable (lihat `.env.example`), tidak ada nilai rahasia di kode
- Akses DB: `psycopg` 3 dengan query berparameter; tidak ada string SQL hasil f-string
- Fungsi pipeline murni (input array → output data) agar mudah dites; I/O (baca file, DB) hanya di `tasks.py`

## API

- Semua endpoint di bawah `/v1`
- Unggahan & proses berat → `202 Accepted` + `job_id`
- Error: `HTTPException` dengan pesan Bahasa Indonesia singkat
- Nama field JSON snake_case, sama dengan kolom DB

## Database

- Skema awal di `db/init.sql`; perubahan setelah ini lewat file migrasi bernomor di `db/migrations/NNN_deskripsi.sql`
- Kolom geometri bernama `geom`, selalu SRID 4326, selalu diberi indeks GiST

## ML

- Nama kelas snake_case Indonesia (lihat glosarium), urutan indeks tidak boleh diubah setelah ada model terlatih
- Catat setiap model: versi, data, mAP50, tanggal → `ml/models/MODELS.md`
- Ekspor ke ONNX; worker hanya memuat ONNX, bukan bobot PyTorch

## Git

- Branch: `feat/...`, `fix/...`, `docs/...`
- Commit pendek dalam Bahasa Indonesia atau Inggris, konsisten per PR
