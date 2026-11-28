# JalurKita

Layanan audit aksesibilitas trotoar berbasis computer vision: foto trotoar → deteksi halangan, kerusakan, curb ramp, dan guiding block → skor per ruas dan profil disabilitas → dashboard pemda, API, dan rute aksesibel.

Target: hackathon 2027 dan GEMASTIK 2027 (Kota Cerdas / Pengembangan Perangkat Lunak).

## Struktur

```
docs/       riset literatur, catatan, ide, dokumen perancangan
backend/    API gateway (FastAPI)
worker/     Celery worker: pipeline CV + scoring
ml/         konfigurasi dataset dan skrip pelatihan YOLO
db/         skema PostgreSQL + PostGIS
frontend/   dashboard pemda (Next.js + MapLibre) — belum dibuat
mobile/     aplikasi warga (Flutter) — belum dibuat
```

## Menjalankan

```bash
# 1. Salin file env dan isi kunci yang diperlukan
cp .env.example .env

# 2. Jalankan seluruh stack (DB, Redis, MinIO, API, Worker, Web)
docker compose up --build
# atau singkatnya: make run

# 3. Cek API hidup
curl http://localhost:8000/health

# 4. Login ke sistem (gunakan akun demo di bawah)
#    - Buka http://localhost:3000 (dashboard)
#    - Atau login API: POST /v1/auth/login
```

### Akun Demo

| Email | Peran | Kata Sandi |
|-------|-------|-----------|
| aldzikra@jalurkita.test | super_admin | demo-jalurkita-2026 |
| budi@jalurkita.test | volunteer | demo-jalurkita-2026 |

### Perintah Praktis

| Perintah | Deskripsi |
|----------|-----------|
| `make setup` | Install dependensi backend, frontend, dan environment |
| `make run` | Jalankan stack Docker (default) |
| `make auth` | Sistem login via JWT (buka http://localhost:3000) |
| `make dedup TERAPKAN=1` | Gabungkan laporan duplikat (radius 15m + 30 menit) |
| `make admin` | Akses halaman admin super_admin |
| `make test` | Jalankan tes worker + backend + typecheck frontend |
| `make migrate` | Apply migrasi database yang terungguh-abad |
| `make health` | Cek kesehatan layanan API |

### Alur Kerja Lengkap

1. **Setup**: `make setup`
2. **Jalankan**: `make run` (memulai db, redis, minio, api, worker, web)
3. **Login**: `make auth` atau buka http://localhost:3000
4. **Coba lapor**: Gunakan form unggah di dashboard, isi foto, lokasi, kondisi
5. **Cek hasil**: Buka halaman /laporan/[id] untuk melihat hasil AI + skor
6. **Cek skor**: Rerata dari 3 profil (kursi roda, tunanetra, lansia)
7. **Cek duplikat**: Jalankan `make dedup TERAPKAN=1` untuk data lama
8. **Akses admin**: `make admin` untuk verifikasi relawan dan dashboard prioritas

### Stop Proyek
```bash
docker compose down
# atau
make stop
```

### Struktur direktori utama

```
docs/        riset literatur, catatan, ide, dokumen perancangan
backend/      API gateway (FastAPI) — JWT auth, scoring, dashboard
worker/       Celery worker: pipeline CV (anonimisasi + segmentasi + deteksi) + scoring
ml/           konfigurasi dataset dan skrip pelatihan YOLO → ONNX
db/           skema PostgreSQL + PostGIS (geom dari lat/lon)
frontend/     dashboard pemda (Next.js + MapLibre) — peta, statistik, laporan
mobile/       aplikasi warga (Flutter) — belum dibuat
```

Dokumentasi API lengkap: http://localhost:8000/docs

## Tes

```bash
cd worker && pip install -r requirements.txt pytest && pytest
```

## Langkah berikutnya

1. Kumpulkan dan anotasi foto trotoar lokal (lihat `ml/README.md`)
2. Latih YOLO baseline, ekspor ke `ml/models/detector.onnx`
3. Hubungkan backend ke PostGIS (simpan reports, findings, skor)
4. Bangun dashboard peta di `frontend/`
