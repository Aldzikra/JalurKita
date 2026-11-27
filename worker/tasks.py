import os

from celery import Celery

from pipeline.cv import proses_gambar

app = Celery("jalurkita", broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
             backend=os.getenv("REDIS_URL", "redis://redis:6379/0"))


@app.task(name="proses_laporan")
def proses_laporan(report_id: str, image_path: str) -> dict:
    hasil = proses_gambar(image_path)
    # TODO: map-matching ke segments, simpan findings, hitung ulang segment_scores
    return {"report_id": report_id, **hasil}
