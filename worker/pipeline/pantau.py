"""Pemantauan: log JSON terstruktur + request id + catatan peristiwa sistem.

Setiap baris log berupa satu objek JSON (mudah dicari di Loki/ELK/CloudWatch) dan membawa
`request_id` yang sama dengan header X-Request-ID respons, sehingga laporan pengguna
("galat dengan kode ...") bisa ditelusuri. Jangan pernah menaruh token, kata sandi, kunci API,
atau email utuh di log; gunakan `samarkan_email`.
"""

import contextvars
import json
import logging
import os
import sys
import time

import psycopg
from psycopg.types.json import Jsonb

request_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)
_STANDAR = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime", "color_message"}


class FormatJSON(logging.Formatter):
    def format(self, r: logging.LogRecord) -> str:
        data = {
            "waktu": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(r.created)) + f".{int(r.msecs):03d}Z",
            "level": r.levelname,
            "logger": r.name,
            "pesan": r.getMessage(),
            "request_id": request_id.get(),
        }
        data |= {k: v for k, v in r.__dict__.items() if k not in _STANDAR and not k.startswith("_")}
        if r.exc_info:
            data["galat"] = self.formatException(r.exc_info)
        return json.dumps(data, ensure_ascii=False, default=str)


def pasang_log(layanan: str) -> None:
    """Semua logger (termasuk uvicorn) menulis JSON ke stdout."""
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(FormatJSON())
    akar = logging.getLogger()
    akar.handlers[:] = [h]
    akar.setLevel(os.getenv("LOG_LEVEL", "INFO"))
    for nama in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(nama).handlers[:] = []
        logging.getLogger(nama).propagate = True
    logging.getLogger("jalurkita").info("layanan_mulai", extra={"layanan": layanan})


def samarkan_email(email: str) -> str:
    nama, _, domain = email.partition("@")
    return f"{nama[:2]}***@{domain}" if domain else "***"


def catat(database_url: str, jenis: str, pesan: str, **detail) -> None:
    """Simpan peristiwa untuk dasbor monitoring admin. Best-effort: tidak pernah melempar galat."""
    try:
        with psycopg.connect(database_url, connect_timeout=3) as conn:
            conn.execute(
                "INSERT INTO peristiwa_sistem (jenis, pesan, request_id, detail) VALUES (%s, %s, %s, %s)",
                (jenis, pesan[:500], request_id.get(), Jsonb(detail) if detail else None),
            )
    except Exception:  # noqa: BLE001
        logging.getLogger("jalurkita").exception("gagal_mencatat_peristiwa")
