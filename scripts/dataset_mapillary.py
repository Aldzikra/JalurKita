"""Unduh foto jalanan Mapillary (CC BY-SA 4.0) satu area untuk dataset anotasi YOLO.

Bukan Google: syarat Google Maps/Earth/Street View melarang scraping dan pembuatan
dataset turunan. Mapillary punya API resmi dan lisensi terbuka; wajah & plat sudah
diburamkan Mapillary. Atribusi tiap foto dicatat di metadata.csv (wajib CC BY-SA).

    export MAPILLARY_TOKEN=MLY|...   # gratis: mapillary.com/dashboard/developers
    python scripts/dataset_mapillary.py                       # default: sekitar Buahbatu, Bandung
    python scripts/dataset_mapillary.py --bbox 107.60,-6.93,107.62,-6.91 --nama braga --maks 300

Hasil: ml/data/raw/<nama>/<id>.jpg + metadata.csv. Bisa dijalankan ulang (melanjutkan).
"""

import argparse
import csv
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://graph.mapillary.com/images"
# sekitar Jl. Buah Batu dan Kec. Buahbatu (perkiraan; sesuaikan dengan --bbox)
BBOX_BUAHBATU = (107.615, -6.965, 107.665, -6.925)
LANGKAH = 0.01  # API menolak/memotong bbox besar, jadi area dipecah per petak 0,01°


def petak(bbox: tuple[float, float, float, float], langkah: float = LANGKAH):
    """Pecah bbox menjadi petak kecil (lon_min, lat_min, lon_max, lat_max)."""
    x1, y1, x2, y2 = bbox
    nx, ny = (
        math.ceil(round((x2 - x1) / langkah, 9)),
        math.ceil(round((y2 - y1) / langkah, 9)),
    )
    for i in range(nx):
        for j in range(ny):
            yield (
                round(x1 + i * langkah, 6),
                round(y1 + j * langkah, 6),
                round(min(x1 + (i + 1) * langkah, x2), 6),
                round(min(y1 + (j + 1) * langkah, y2), 6),
            )


def cari(token: str, kotak: tuple) -> list[dict]:
    q = urllib.parse.urlencode(
        {
            "access_token": token,
            "bbox": ",".join(map(str, kotak)),
            "fields": "id,thumb_2048_url,computed_geometry,captured_at,creator,is_pano",
            "limit": 2000,
        }
    )
    try:
        with urllib.request.urlopen(f"{API}?{q}", timeout=60) as r:
            return json.load(r).get("data", [])
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise SystemExit(
                f"Mapillary menolak permintaan ({e.code}): cek MAPILLARY_TOKEN"
            ) from None
        raise


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--bbox", help="lon_min,lat_min,lon_max,lat_max (default: Buahbatu)"
    )
    ap.add_argument("--nama", default="buahbatu")
    ap.add_argument("--maks", type=int, default=1000, help="batas jumlah foto")
    a = ap.parse_args()

    token = os.environ.get("MAPILLARY_TOKEN")
    if not token:
        raise SystemExit(
            "Set MAPILLARY_TOKEN dulu (gratis di mapillary.com/dashboard/developers)"
        )
    bbox = tuple(float(v) for v in a.bbox.split(",")) if a.bbox else BBOX_BUAHBATU

    out = Path(__file__).resolve().parents[1] / "ml" / "data" / "raw" / a.nama
    out.mkdir(parents=True, exist_ok=True)
    meta_path = out / "metadata.csv"
    sudah = set()
    if meta_path.exists():
        with meta_path.open() as f:
            sudah = {row["id"] for row in csv.DictReader(f)}

    baru = 0
    header_perlu = not meta_path.exists() or meta_path.stat().st_size == 0
    with meta_path.open("a", newline="") as f:
        w = csv.DictWriter(
            f, ["id", "lon", "lat", "captured_at", "creator", "lisensi", "sumber"]
        )
        if header_perlu:
            w.writeheader()
        for kotak in petak(bbox):
            for img in cari(token, kotak):
                if len(sudah) >= a.maks:
                    print(f"Batas {a.maks} foto tercapai. {baru} foto baru di {out}")
                    return
                # panorama 360° tidak cocok untuk anotasi kotak YOLO
                if (
                    img["id"] in sudah
                    or img.get("is_pano")
                    or not img.get("thumb_2048_url")
                ):
                    continue
                urllib.request.urlretrieve(
                    img["thumb_2048_url"], out / f"{img['id']}.jpg"
                )
                lon, lat = img["computed_geometry"]["coordinates"]
                w.writerow(
                    {
                        "id": img["id"],
                        "lon": lon,
                        "lat": lat,
                        "captured_at": time.strftime(
                            "%Y-%m-%d", time.gmtime(img["captured_at"] / 1000)
                        ),
                        "creator": (img.get("creator") or {}).get("username", ""),
                        "lisensi": "CC BY-SA 4.0",
                        "sumber": f"https://www.mapillary.com/app/?pKey={img['id']}",
                    }
                )
                f.flush()
                sudah.add(img["id"])
                baru += 1
            time.sleep(0.2)  # sopan terhadap API
    print(f"{baru} foto baru, total {len(sudah)} di {out}")


if __name__ == "__main__":
    main()
