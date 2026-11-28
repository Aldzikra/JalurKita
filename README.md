# JalurKita - Sidewalk Accessibility Audit Platform

![JalurKita Logo](https://raw.githubusercontent.com/aldzikra/jalurkita/main/docs/brand/jalur-kita-logo.png)

## Overview

**JalurKita** is a SaaS + multi-tenant API platform that audits sidewalk accessibility from photos. The workflow is: **photo + GPS → blur faces/plates → sidewalk segmentation → YOLO object detection → free width → map-matching to OSM routes → disability profile score per route → municipal dashboard, public API, routing.**

**Target:** Hackathon and GEMASTIK 2027 (Smart City). Current priority = **MVP end-to-end**, not full feature set.

## Architecture

```text
docs/           Research, planning, design documents
backend/        FastAPI gateway: reports, map, statistics, /v1/me, verification, admin; auth.py = JWT, sessions, RBAC, rate limit login
worker/         Celery task `proses_laporan`: download → anonymize → save anon/ → raw delete → map-matching → findings → score
ml/             YOLO dataset, train script → ml/models/detector.onnx
db/             PostgreSQL + PostGIS schema
frontend/       Next.js dashboard; /map = MapLibre + API (T11), other pages demo data
mobile/         Flutter app — not yet created
```

## Quick Start

```bash
# 1. Copy environment file and fill in required keys
cp .env.example .env

# 2. Start the entire stack (DB, Redis, MinIO, API, Worker, Web)
docker compose up --build
# Or: make run

# 3. Verify API is running
curl http://localhost:8000/health

# 4. Log in using demo accounts (see below)
#    - Open http://localhost:3000 (dashboard)
#    - Or API login: POST /v1/auth/login
```

### Demo Accounts

| Email | Role | Password |
|-------|------|----------|
| aldzikra@jalurkita.test | super_admin | demo-jalurkita-2026 |
| budi@jalurkita.test | volunteer | demo-jalurkita-2026 |

### Practical Make Commands

| Command | Description |
|---------|-------------|
| `make setup` | Install backend, frontend dependencies, and environment |
| `make run` | Run Docker stack (default) |
| `make auth` | JWT login (open http://localhost:3000) |
| `make dedup TERAPKAN=1` | Merge duplicate reports (15m radius + 30 min) |
| `make admin` | Access super_admin dashboard |
| `make test` | Run worker + backend + frontend typecheck |
| `make migrate` | Apply idempotent database migrations |
| `make health` | Check API service health |

### Full Workflow

1. **Setup**: `make setup`
2. **Run**: `make run` (starts db, redis, minio, api, worker, web)
3. **Login**: `make auth` or open http://localhost:3000
4. **Submit report**: Use upload form in dashboard, provide photo, location, conditions
5. **Check results**: Open `/laporan/[id]` to see AI result + score
6. **Check scoring**: Average of 3 profiles (kursi roda, tunanetra, lansia)
7. **Merge duplicates**: Run `make dedup TERAPKAN=1` on old data
8. **Admin access**: `make admin` for volunteer verification and priority dashboard

### Stop Project

```bash
docker compose down
# Or: make stop
```

## Project Structure

```
docs/                Research, literature, notes, design documents
  └── agents/        Agent conventions and tasks
  └── perancangan/ System design documents (F-xx, NF-xx)
  └── litterature/ Scientific literature review

backend/             FastAPI gateway
  ├── app/main.py    Main API app, routers, middleware
  ├── app/auth.py    JWT auth, sessions, RBAC, rate limit
  ├── app/dss.py     Decision Support System for municipal priorities
  ├── app/pantau.py  Structured JSON logging + request IDs
  └── app/test_main.py Backend tests

worker/              Celery worker
  ├── tasks.py       Core pipeline: proses_laporan task
  ├── pipeline/cv.py Computer vision: anonymize, segment, detect, scale, free width
  ├── pipeline/scoring.py  Scoring: 5 components, 4 levels, profile averages
  ├── pipeline/gemini.py  Gemini AI for condition detection & explanation
  └── pipeline/pantau.py Monitoring pipeline

ml/                  Machine learning
  ├── configs/       Dataset configuration YOLO
  └── scripts/       Training scripts

db/                  PostgreSQL + PostGIS
  └── migrations/    Numbered, idempotent migrations (001-006)

frontend/            Next.js dashboard (port 3000)
  ├── app/           Page components (home, map, statistics, leaderboard, upload, profile)
  ├── components/    React components (Motion, Highlights, ScoreBadge, Status, etc.)
  └── lib/           Utilities (api, format, data)

mobile/              Flutter app — not yet created

scripts/             Helper scripts
  ├── import_osm.py  OSM highway import (+ pedestrian routes + names)
  └── dataset_mapillary.py  Mapillary photo download (needs MAPILLARY_TOKEN)
```

## Features by Development Phase

### Phase 1: Data & Model (T01-T11)
- [x] Database connection, `POST /v1/reports` storing `reports` + `images` with PostGIS geom
- [x] Store photos to MinIO private bucket
- [x] Real anonymization: face (YuNet) + plate (YOLO) detection, full-image blur fallback
- [x] YOLO ONNX inference (object detection: parking, PKL, broken hole, guiding block, narrow width, trash, construction, curb, tall curb)
- [x] SegFormer ONNX sidewalk segmentation (placeholder when model unavailable)
- [x] Scale calibration from guiding block (30 cm / median bbox width)
- [x] Map-matching: match report point to nearest OSM segment ≤ 15 m (`ST_DWithin`)
- [x] OSM import: `scripts/import_osm.py` for one city → `segments` table (321 routes Bandung)
- [x] API read endpoints: `GET /v1/findings?bbox=`, `GET /v1/segments/{id}/score?profil=`
- [x] Dashboard MVP: Next.js + MapLibre, route colors by score, profile filter, find detail panel

### Phase 2: Core Service (T01-T11)
- [x] Backend ↔ PostGIS + MinIO
- [x] Map-matching + OSM import
- [x] Save findings + recalculate segment scores
- [x] Read endpoints
- [x] Dashboard MVP map

### Phase 3: Hackathon + Pilot
- [x] Revised scoring: per-photo score, route = average of 5 latest reports, `umum` profile, `konstruksi`/`sampah` weights
- [x] 4 assessment levels: Aman / Perhatian / Sulit Diakses / Tidak Layak + reasons and new Sulit Diakses conditions
- [x] Analysis page: `/laporan/[id]` with blurred photo + detection boxes, score circle + label, status, AI summary, findings, estimated width, location, time, button
- [x] Upload page: form only, conditions grouped
- [x] Analysis page: photo blur + bbox, 4-level assessment + reasons, stepper navigation
- [x] Profile page: photo re-encode (strip GPS/EXIF), name, username, bio; privacy toggles; statistics with monthly contributions; 6 achievement badges + progress; report history filterable by status
- [x] MD3 UI redesign: uniform corners, shadows, buttons, chips, fields, switches, dialog; score colors from single source; mobile menu to bottom navigation; fix chip covering button + empty space in upload form
- [x] New migration 004: `status_verifikasi_penilaian_profil.sql`
- [x] Backend requires Pillow (installed in .venv, listed in requirements.txt)
- [x] 9 reports, 321 segments, 7 users seeded

### Phase 4: GEMASTIK 2027
- [x] Full JWT auth: `/login`, `/register`, `/verifikasi`, `/lupa-password` via `JWT_SECRET`; session invalidation on reload; RBAC (`wajib_login`, `pengguna_opsional`, `butuh_peran`); identity **only from JWT**, not from client
- [x] Admin dashboard: `/admin` (super_admin only), user list, volunteer verification, points & badges, report history; block button gives points
- [x] Duplicate report prevention: `make dedup TERAPKAN=1` merges 5 old reports into 1; only location + time (perceptual hash not yet); confirm dialog before merge; duplicate photos not re-saved
- [x] 4 assessment levels: Aman / Perhatian / Sulit Diakses / Tidak Layak + short reason (e.g., "lubang / paving rusak, motor parkir. Heaviest for tunanetra")
- [x] Status flow: Menunggu Analisis → Dianalisis AI → Menunggu Verifikasi → Selesai (if AI confidence < 0.5 or reporter flags or unassessable → "verifikasi", else "done")
- [x] New 4 conditions: trotoar terlinggi tanpa ramp; tidak ada akses kursi roda; jalur/guiding block terputus; penghalang permanen
- [x] Scoring: `skor_umum_dari_profil()` — average of 3 main profiles (kursi roda, tunanetra, lansia), ignoring `umum`
- [x] Navigation: report success → home (`/`) not `/laporan/[id]`
- [x]: Admin verification removed for new reports
- [x]: Map uses lat/lon coordinates (EPSG:4326, lon, lat order)
- [x]: Duplicate tuning: Gasibu vs Asia Afrika not flagged as duplicate (different roads)
- [x]: Leaderboard empty state: show "Belum ada data pelapor" when no data
- [x]: Statistics: add yellow bar chart (SebaranPenilaian) showing 4-level distribution
- [x]: ROADMAP.md: log changes phase 4 complete

## API Documentation

**Interactive docs:** http://localhost:8000/docs (Swagger UI)

**Base URL:** `http://localhost:8000/v1/`

**Key Endpoints:**

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST /v1/auth/login` | Login with email/password, get JWT |
| `POST /v1/auth/register` | Register new account |
| `POST /v1/auth/logout-all` | Invalidate all sessions for a user |
| `GET /v1/me` | Get current user info (JWT only) |
| `POST /v1/reports` | Submit new report (multipart: foto, lat, lon, kondisi) |
| `GET /v1/reports` | List reports (filterable) |
| `GET /v1/reports/{id}` | Get report detail + blurred photo + detection boxes |
| `GET /v1/stats` | Statistics: total, average score, critical routes |
| `GET /v1/dashboard` | Municipal dashboard with priority routes |
| `GET /v1/leaderboard` | Leaderboard with top contributors |
| `GET /v1/verifikasi` | Reports pending volunteer verification |
| `POST /v1/reports/{id}/verifikasi` | Volunteer confirms/rejects report |
| `GET /v1/segments` | OSM segments with optional bbox + profile filter |
| `GET /v1/segments/{id}/score` | Segment score for specific profile |

**Authentication:** All API endpoints (except auth/register) require JWT Bearer token. Identity **must** come from server via JWT, **never** from client-submitted `user_id`/`reporter_id`.

## Technology Stack

- **Backend:** Python 3.11, FastAPI, SQLAlchemy + Psycopg (PostgreSQL + PostGIS)
- **Worker:** Celery + Redis, ONNX Runtime for inference
- **Computer Vision:** OpenCV, YuNet (face), YOLO (plate/detection), SegFormer (segmentation)
- **Database:** PostgreSQL 16, PostGIS 3.x for spatial data
- **Storage:** MinIO S3-compatible for photos (private bucket)
- **Frontend:** Next.js 14, MapLibre GL JS, React, Tailwind CSS (custom MD3)
- **Mobile:** Flutter (planned, not yet created)
- **DevOps:** Docker Compose, Makefile commands, pytest for testing

## Development Roadmap

| Phase | Status | Target |
|-------|--------|--------|
| 1. Data & Model | ✅ Complete | Dec 2026 - Jan 2027 |
| 2. Core Service | ✅ Complete | Feb - Mar 2027 |
| 3. Hackathon + Pilot | ✅ Complete | Apr - May 2027 |
| 4. GEMASTIK 2027 | ✅ Complete | Jun - Jul 2027 |

**Last updated:** 2026-11-29

## License

This project is licensed under the MIT License - see the `LICENSE` file for details.

## Contact

- **Project:** JalurKita
- **GEMASTIK 2027:** Smart City category
- **Hackathon:** Final year project for accessibility innovation

---

*JalurKita: Membantu pemerintah menemukan trotoar yang tidak aman dan meningkatkan aksesibilitas bagi pejalan kaki serta penyandang disabilitas melalui computer vision.*