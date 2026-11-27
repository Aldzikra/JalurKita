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
cp .env.example .env
docker compose up --build
curl http://localhost:8000/health
curl -F foto=@contoh.jpg -F lat=-6.2 -F lon=106.8 http://localhost:8000/v1/reports
```

Dokumentasi API: http://localhost:8000/docs

## Tes

```bash
cd worker && pip install -r requirements.txt pytest && pytest
```

## Langkah berikutnya

1. Kumpulkan dan anotasi foto trotoar lokal (lihat `ml/README.md`)
2. Latih YOLO baseline, ekspor ke `ml/models/detector.onnx`
3. Hubungkan backend ke PostGIS (simpan reports, findings, skor)
4. Bangun dashboard peta di `frontend/`
