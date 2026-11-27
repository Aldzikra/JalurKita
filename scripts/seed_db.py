"""Seed database with initial data for JalurKita web application.

Menyiapkan data dasar: tenants, users, dan api_keys.
Tabel yang butuh PostGIS (segments, reports) diisi melalui import OSN & pipeline.

Usage:
    poetry run python scripts/seed_db.py
    # or
    DJANGO_SETTINGS_MODULE=... python scripts/seed_db.py
"""
import os
import uuid
from datetime import datetime, timezone

import psycopg

DB_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://jalurkita:jalurkita@localhost:5432/jalurkita",
)


def main():
    with psycopg.connect(DB_URL) as conn:
        # --- Tenants ---
        tenant_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
        conn.execute(
            """
            INSERT INTO tenants (id, nama, kota, plan, kuota_bulanan, created_at)
            VALUES (%s, %s, %s, %s, %s, now())
            ON CONFLICT (id) DO NOTHING
            """,
            (
                tenant_id,
                "Kota Cerdas",
                "Bandung",
                "free",
                1000,
            ),
        )

        # --- Users (relawan + admin) ---
        for role, email in [
            ("relawan", "relawan@jalurkita.id"),
            ("admin", "admin@jalurkita.id"),
        ]:
            conn.execute(
                """
                INSERT INTO users (id, tenant_id, role, email, created_at)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (email) DO NOTHING
                """,
                (uuid.uuid4(), tenant_id, role, email),
            )

        # --- API Keys ---
        api_key_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
        conn.execute(
            """
            INSERT INTO api_keys (id, tenant_id, key_hash, aktif, created_at)
            VALUES (%s, %s, %s, %s, now())
            ON CONFLICT (id) DO NOTHING
            """,
            (
                api_key_id,
                tenant_id,
                "2a0a0b8c0d2e4f6a8c0e4f6a8c0e4f6a8c0e4f6a8c0e4f6a8c0e4f6a8c0e4f6a",  # hash dummy
                True,
            ),
        )

        # --- Seed findings/images placeholder (tanpa geometry) ---
        # Ternyata findings butuh segment_id yang sudah ada dari import OSM.
        # Kita hanya seed tabel info agar tidak error saat registrasi/login.
        print("✅ Database seeded successfully.")
        print(f"   Tenant: Kota Cerdas (Bandung)")
        print(f"   Users: 2 accounts (relawan & admin)")
        print(f"   API Keys: 1 key tersedia")
        print("   (Tabel segments/reports harus diisi via import_osm + pipeline CV)")


if __name__ == "__main__":
    main()