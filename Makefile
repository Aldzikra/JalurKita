# JalurKita: `make help` untuk daftar perintah.
# Nilai dibaca dari .env (dibuat dari .env.example oleh `make setup`).

ifneq (,$(wildcard .env))
include .env
endif
DB_PORT ?= 5432
REDIS_PORT ?= 6379
MINIO_PORT ?= 9000
MINIO_CONSOLE_PORT ?= 9001
API_PORT ?= 8000
POSTGRES_PASSWORD ?= jalurkita
MINIO_USER ?= jalurkita
MINIO_PASSWORD ?= jalurkita123
COOKIE_SECURE ?= false
GEMINI_MODEL ?= gemini-3.5-flash
GEMINI_MODEL_CADANGAN ?= gemini-3.5-flash-lite
GEMINI_MODEL_TEKS ?= gemini-3.5-flash-lite
export DB_PORT REDIS_PORT MINIO_PORT MINIO_CONSOLE_PORT API_PORT POSTGRES_PASSWORD MINIO_USER MINIO_PASSWORD
export JWT_SECRET COOKIE_SECURE GEMINI_API_KEY GEMINI_MODEL GEMINI_MODEL_CADANGAN GEMINI_MODEL_TEKS
# API lokal selalu di belakang proxy Next (/api), jadi IP klien dibaca dari X-Forwarded-For
export TRUST_PROXY := true

VENV := .venv
PY := $(VENV)/bin/python
YUNET_URL := https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
# detektor plat YOLOv9 (open-image-models, lisensi MIT)
PLAT_URL := https://github.com/ankandrew/open-image-models/releases/download/assets/yolo-v9-t-640-license-plates-end2end.onnx
# Bandung pusat (Asia Afrika, Braga, Riau, Dago, Cihampelas) sampai Jl. Terusan Buah Batu
BBOX_BANDUNG := 107.596,-6.975,107.650,-6.884

# env untuk menjalankan api/worker/tes di host terhadap layanan docker
export DATABASE_URL := postgresql://jalurkita:$(POSTGRES_PASSWORD)@localhost:$(DB_PORT)/jalurkita
export REDIS_URL := redis://localhost:$(REDIS_PORT)/0
export S3_ENDPOINT := localhost:$(MINIO_PORT)
export S3_ACCESS_KEY := $(MINIO_USER)
export S3_SECRET_KEY := $(MINIO_PASSWORD)
export MODEL_DIR := $(CURDIR)/ml/models
export API_URL := http://localhost:$(API_PORT)

.PHONY: help setup models run up down logs infra migrate api worker web test import-osm seed rescore dedup dataset-buahbatu clean

help: ## daftar perintah
	@grep -E '^[a-z-]+:.*## ' Makefile | awk -F':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

setup: .env $(VENV) frontend/node_modules models ## sekali di awal: .env, venv Python, npm, unduh model wajah

.env:
	cp .env.example .env
	sed -i "s/^JWT_SECRET=.*/JWT_SECRET=$$(openssl rand -hex 32)/" .env
	@echo ">> .env dibuat; ganti password sebelum dipakai di server"

$(VENV): backend/requirements*.txt worker/requirements*.txt scripts/requirements.txt
	uv venv -p 3.12 $(VENV)  # onnxruntime 1.20 belum mendukung Python 3.13+
	VIRTUAL_ENV=$(VENV) uv pip install -r backend/requirements.txt -r backend/requirements-dev.txt -r worker/requirements-dev.txt -r scripts/requirements.txt
	@touch $(VENV)

frontend/node_modules: frontend/package-lock.json
	cd frontend && npm ci
	@touch $@

models: ml/models/wajah.onnx ml/models/plat.onnx ## unduh detektor wajah (YuNet) + plat (YOLOv9) untuk anonimisasi

ml/models/wajah.onnx:
	curl -fL -o $@ $(YUNET_URL)

ml/models/plat.onnx:
	curl -fL -o $@ $(PLAT_URL)

run: infra ## start dev stack: db + redis + minio + api + worker + web
	docker compose up -d --build

up: run ## alias untuk `make run`

down: ## hentikan stack docker
	docker compose down

logs: ## ikuti log api + worker
	docker compose logs -f api worker

infra: .env ## hanya db, redis, minio (untuk dev lokal / tes)
	docker compose up -d db redis minio
	$(MAKE) --no-print-directory migrate

PSQL := docker compose exec -T db psql -U jalurkita -d jalurkita -v ON_ERROR_STOP=1 -q
migrate: ## terapkan db/migrations/*.sql (idempoten), tunggu init.sql selesai dulu
	@until $(PSQL) -c 'SELECT 1 FROM segments LIMIT 0' >/dev/null 2>&1; do sleep 1; done
	@for f in db/migrations/*.sql; do echo ">> $$f"; $(PSQL) -f - < $$f || exit 1; done

api: $(VENV) ## API lokal dengan reload (butuh `make infra` / `make run`)
	cd backend && ../$(VENV)/bin/uvicorn app.main:app --reload --port $(API_PORT)

worker: $(VENV) ## worker Celery lokal (butuh `make infra` / `make run`)
	cd worker && ../$(VENV)/bin/celery -A tasks worker --loglevel=info --pool=solo

web: frontend/node_modules ## dashboard Next.js di :3000
	cd frontend && npm run dev

test: $(VENV) ## tes worker + backend + typecheck + lint frontend (butuh `make run`)
	cd worker && ../$(PY) -m pytest -q
	cd backend && ../$(PY) -m pytest -q
	cd frontend && npm run typecheck && npm run lint

# contoh: make import-osm KOTA=bandung TEMPAT="Kota Bandung, Jawa Barat, Indonesia"
#         make import-osm KOTA=uji BBOX=107.605,-6.915,107.612,-6.908
import-osm: $(VENV) ## impor ruas OSM: KOTA=... dan TEMPAT="..." atau BBOX=...
	@test -n "$(KOTA)" || (echo 'isi KOTA=..., lihat contoh di Makefile' && exit 1)
	$(PY) scripts/import_osm.py --kota "$(KOTA)" $(if $(BBOX),--bbox $(BBOX),--tempat "$(TEMPAT)")

dataset-buahbatu: $(VENV) ## unduh foto Mapillary sekitar Buahbatu ke ml/data/raw (butuh MAPILLARY_TOKEN)
	$(PY) scripts/dataset_mapillary.py $(if $(MAKS),--maks $(MAKS))

dedup: $(VENV) ## gabungkan laporan duplikat lama (dry-run; TERAPKAN=1 untuk menjalankan)
	$(PY) scripts/gabung_duplikat.py $(if $(TERAPKAN),--terapkan)

rescore: $(VENV) ## hitung ulang skor, ruas, poin (PENJELASAN=1: buat ulang penjelasan Gemini)
	$(PY) scripts/hitung_ulang_skor.py $(if $(PENJELASAN),--penjelasan)

seed: $(VENV) models ## seed 5 pengguna + laporan contoh Bandung (foto Wikimedia Commons); butuh `make infra`
	@$(PSQL) -tAc "SELECT 1 FROM segments WHERE kota = 'bandung' LIMIT 1" | grep -q 1 || \
		$(PY) scripts/import_osm.py --kota bandung --bbox $(BBOX_BANDUNG)
	$(PY) scripts/seed_db.py

clean: ## hapus venv dan cache (data docker tetap)
	rm -rf $(VENV) cache .pytest_cache */.pytest_cache */.pytest_cache