"""Impor ruas pejalan kaki OSM satu kota ke tabel `segments`.

    pip install -r scripts/requirements.txt
    DATABASE_URL=postgresql://jalurkita:jalurkita@localhost:5432/jalurkita \
        python scripts/import_osm.py --kota bandung --tempat "Kota Bandung, Jawa Barat, Indonesia"
    # area kecil untuk uji: --bbox 107.60,-6.92,107.62,-6.90   (lon_min,lat_min,lon_max,lat_max)
"""

import argparse
import os

import osmnx as ox
import psycopg


def baris_ruas(edges, kota: str) -> list[tuple]:
    """GeoDataFrame edges osmnx → (osm_way_id, kota, wkt, panjang_m, nama)."""
    rows = []
    for e in edges.itertuples():
        osmid = (
            e.osmid[0] if isinstance(e.osmid, list) else e.osmid
        )  # edge hasil simplifikasi bisa gabungan way
        nama = getattr(e, "name", None)
        nama = nama[0] if isinstance(nama, list) else nama
        nama = nama if isinstance(nama, str) else None  # NaN untuk way tanpa nama
        rows.append((int(osmid), kota, e.geometry.wkt, float(e.length), nama))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--kota", required=True, help="label kota di kolom segments.kota")
    area = ap.add_mutually_exclusive_group(required=True)
    area.add_argument("--tempat", help="nama tempat Nominatim")
    area.add_argument("--bbox", help="lon_min,lat_min,lon_max,lat_max")
    a = ap.parse_args()
    # server Overpass utama kadang tidak terjangkau; mis. OVERPASS_URL=https://maps.mail.ru/osm/tools/overpass/api
    ox.settings.overpass_url = os.getenv("OVERPASS_URL", ox.settings.overpass_url)

    if a.tempat:
        g = ox.graph_from_place(a.tempat, network_type="walk")
    else:
        g = ox.graph_from_bbox(
            tuple(float(v) for v in a.bbox.split(",")), network_type="walk"
        )
    edges = ox.graph_to_gdfs(
        ox.convert.to_undirected(g), nodes=False
    )  # satu baris per ruas, bukan per arah
    rows = baris_ruas(edges.to_crs(4326), a.kota)

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        # ponytail: tolak impor ulang alih-alih upsert; findings mereferensikan segments.id
        if conn.execute(
            "SELECT 1 FROM segments WHERE kota = %s LIMIT 1", (a.kota,)
        ).fetchone():
            raise SystemExit(
                f"segments untuk kota '{a.kota}' sudah ada; hapus dulu bila ingin impor ulang"
            )
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO segments (osm_way_id, kota, geom, panjang_m, nama) "
                "VALUES (%s, %s, %s, %s, %s)",
                [(row[0], row[1], row[2], row[3], row[4]) for row in rows],
            )
    print(f"{len(rows)} ruas diimpor untuk {a.kota}")


if __name__ == "__main__":
    main()
