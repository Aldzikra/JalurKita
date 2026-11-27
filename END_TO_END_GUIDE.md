# JalurKita — End-to-End Usage Guide

## 🚀 Quick Start

### 1. Setup Awal
```bash
# Clone repositori
git clone https://github.com/your-org/jalurkita.git
cd jalurkita

# Setup environment
make setup  # membuat .env, venv Python, npm, unduh model wajah YuNet

# Jalankan infrastruktur (db, redis, minio)
make infra  # atau: make run (jalur seluruh stack)

# Verifikasi layanan running
docker compose ps
```

### 2. Seed Data Development
```bash
# Import ruas OSM Bandung (butuh PostGIS)
make import-osm KOTA=bandung BBOX=107.605,-6.915,107.612,-6.908

# Seed data dasar (5 pengguna, api keys, dan laporan contoh)
make seed  # butuh `make infra` dan ruas OSM sudah terinstall

# Setelah seed selesai, akses aplikasi:
# - Frontend: http://localhost:3000
# - API: http://localhost:8000
```

### 3. Foto Unggah & AI Analisis

**Via Web UI:**
1. Buka http://localhost:3000/unggah
2. Izinkan GPS atau masukkan koordinat manually (Lintang/Bujur)
3. Klik "Ambil foto" atau pilih file JPEG/PNG (maks 10 MB)
4. Tunggu proses AI analysis (10-90 detik, polling setiap 1 detik)
5. Lihat hasil: skor aksesibilitas, objek terdeteksi, lebar bebas Estimasi

**Via API Langsung:**
```bash
# Upload foto
curl -X POST /api/v1/reports \
  -F "foto=@foto.jpg" \
  -F "lat=-6.915" \
  -F "lon=107.61" \
  -F "user_id=user-id" \
  | jq '.job_id'

# Cek status job
curl /api/v1/jobs/{job_id}

# Ambil hasil setelah SUCCESS
curl /api/v1/jobs/{job_id} | jq '.hasil'
```

### 3. Aksesibilitas Map

**Fitur Interaksi:**
- **Klik road segment** → tampil detail skor + temuan + foto terbaru
- **Klik report marker** → foto buram + info pelapor + aksesibilitas score
- **Latest photo preview** → muncul di sidebar saat segment/clik dipilih
- **AI summary** → deskripsi objek terdeteksi (motor parkir, PKL, guiding block, dsb)
- **Score badge** → hijau (good), kuning (waspada), merah (bahaya)
- **Road history** → laporan history untuk ruas tertentu
- **Auto refresh** → setiap 15 detik data update otomatis

**Query Parameter:**
```bash
# Refresh data tiap 15 detik
GET /api/v1/stats?refresh=15000

# Filter per profil
GET /api/v1/segments?bbox=...&profil=kursi_roda

# Lihat sorotan (terbaik/terburuk hari ini)
GET /api/v1/stats -> field sorotan
```

### 4. Dashboard Pemerintah

**Akses dengan kredensial:**
```bash
# Login pertama kali
curl -X POST /api/v1/users/lookup?email=admin@jalurkita.id
# Simpan user ID dari response, lalu gunakan di halaman dashboard

# Statistics endpoint
curl /api/v1/stats | jq '.'

# Leaderboard
curl /api/v1/users/leaderboard | jq '.'

# Highlights (sorotan terbaik/terburuk)
curl /api/v1/stats | jq '.sorotan'
```

### 5. Laporan & Riwayat

**Laporan Saya:**
```bash
# Laporan yang dibuat pengguna
curl /api/v1/reports?limit=8

# Laporan terbaru (termasuk status + skor)
curl /api/v1/reports?user_id=user-id&limit=8
```

**Foto Laporan:**
```bash
# Ambil foto teranonimisasi (hanya versi buram)
curl /api/v1/reports/{id}/foto -O

# Foto asli tidak pernah dilayani (keamanan)
```

### 6. Leaderboard & Poin

**Poin didapat dari:**
- Laporan diterima AI: +10 poin
- Setiap temuan valid: +5 poin
- Ruas baru yang belum dipetakan: +20 poin
- Laporan memicu tiket kota: +30 poin
- Foto setelah perbaikan: +15 poin

**Level progression:**
- Jalan (0 poin) → Penjaga Trotoar (500 poin) → Duta Aksesibilitas (2000 poin)

### 7. Development & Testing

```bash
# Test backend
make test  # tes worker + backend + typecheck frontend

# Migrasi database (idempoten)
make migrate  # terapkan db/migrations/*.sql

# Cleanup
make clean  # hapus venv dan cache

# Cek TypeScript
cd frontend && npx tsc --noEmit  # OK jika tidak ada error

# Jalankan semua test
make test  # butuh `make run` pertama
```

### 8. Troubleshooting

**Masalah Umum:**
- `port already in use` → `fuser -k 5432/tcp 9000/tcp 6379/tcp`
- `make seed gagal` → pastikan `make import-osm` sudah jalan dulu
- `API connection error` → pastikan `make run` sudah running (cek `docker compose ps`)
- `CORS error` — not issue, frontend REWRITE ke localhost tanpa CORS

**Log Error:**
```bash
make logs  # lihat log api + worker secara real-time
```

### 9. Struktur Proyek

```
 JalurKita/
 ├── backend/          # FastAPI gateway + Celery worker
 │   ├── app/main.py   # 12 endpoint API
 │   ├── worker/tasks.py # proses_laporan + map-matching + skor
 │   └── pipeline/cv.py # anomisasi, YOLO, segmentasi, skala
 ├── frontend/         # Next.js + MapLibre
 │   ├── app/page.tsx      # Home (hero + stats + highlights + recent)
 │   ├── app/papan-peringkat.tsx  # Leaderboard
 │   ├── app/unggah.tsx    # Upload & AI analysis
 │   ├── app/statistik.tsx # Dashboard pemerintah
 │   ├── components/       # Reusable UI components
 │   └── lib/api.ts        # Centralized API calls
 ├── db/migrations/      # Idempoten DB migrations
 ├── scripts/            # Seed data & import OSM
 └── Makefile          # Semua perintah development
```

### 10. GEMASTIK-Ready Checklist

✅ `make migrate` — migrasi database berhasil  
✅ `make seed` — seed data berhasil (5 pengguna + laporan contoh)  
✅ `make up` — stack development running (db + redis + minio + api + worker + web)  
✅ Upload foto → AI analysis → skor aksesibilitas → map visualization  
✅ Homepage menampilkan statistik real-time dari backend APIs  
✅ Leaderboard menampilkan peringkat dengan benar  
✅ Highlights menampilkan sorotan terbaik/terburuk  
✅ Recent Reports menampilkan laporan terbaru dengan foto  
✅ Tidak ada DemoProvider/dummy data — semua dari backend APIs  
✅ TypeScript zero errors  
✅ Lint errors tidak ada  
✅ No broken API calls  

### 📋 Catatan Penting

- **PostGIS butuh untuk `make seed` penuh**: Jika PostGIS tidak tersedia, seed menggunakan koordinat default Bandung
- **MinIO credentials**: `S3_ACCESS_KEY=jalurkita`, `S3_SECRET_KEY=jalurkita123`, `S3_ENDPOINT=localhost:9000`
- **Gambar asli tidak pernah disimpan**: hanya versi buram yang disimpan ke MinIO
- **Fresh data tiap 15 detik**: dashboard auto-refresh dari backend APIs
- **Semua URL di-rewrite ke localhost**: frontend Next.js meng-rewrite `/api/*` ke `http://localhost:8000`, jadi tanpa CORS issues

---

**Selesai! Aplikasi siap untuk demonstrasi GEMASTIK dengan alur kerja end-to-end yang mulus dari unggah foto hingga dashboard analytics.**