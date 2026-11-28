"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { getJson, useApi, waktuRelatif, type Notifikasi } from "@/lib/api";

/** Lonceng notifikasi in-app: badge jumlah belum dibaca (poll 30 dtk), panel daftar, tandai dibaca. */
export function LoncengNotifikasi() {
  const [ulang, setUlang] = useState(0);
  const { data } = useApi<{ belum_dibaca: number; items: Notifikasi[] }>(
    `/me/notifikasi?u=${ulang}`,
    30_000,
  );
  const [buka, setBuka] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const belum = data?.belum_dibaca ?? 0;

  useEffect(() => {
    if (!buka) return;
    const tutup = (e: Event) => {
      if (
        e instanceof KeyboardEvent
          ? e.key === "Escape"
          : !ref.current?.contains(e.target as Node)
      )
        setBuka(false);
    };
    document.addEventListener("pointerdown", tutup);
    document.addEventListener("keydown", tutup);
    return () => {
      document.removeEventListener("pointerdown", tutup);
      document.removeEventListener("keydown", tutup);
    };
  }, [buka]);

  const baca = async (ids?: number[]) => {
    await getJson("/me/notifikasi/baca", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids: ids ?? null }),
    }).catch(() => undefined);
    setUlang((n) => n + 1);
  };

  return (
    <div className="notif" ref={ref}>
      <button
        type="button"
        className="notif-btn"
        aria-expanded={buka}
        aria-haspopup="true"
        aria-label={belum ? `Notifikasi, ${belum} belum dibaca` : "Notifikasi"}
        onClick={() => setBuka((b) => !b)}
      >
        <Icon nama="lonceng" size={22} />
        {belum > 0 && (
          <span className="notif-count" aria-hidden="true">
            {belum > 99 ? "99+" : belum}
          </span>
        )}
      </button>
      {buka && (
        <div className="notif-panel" role="region" aria-label="Notifikasi">
          <header>
            Notifikasi
            {belum > 0 && (
              <button type="button" onClick={() => baca()}>
                Tandai semua dibaca
              </button>
            )}
          </header>
          {!data?.items.length ? (
            <p className="notif-empty">
              Belum ada notifikasi. Kabar tentang laporanmu akan muncul di sini.
            </p>
          ) : (
            data.items.map((n) => (
              <Link
                key={n.id}
                href={n.report_id ? `/laporan/${n.report_id}` : "/profil"}
                className={`notif-item${n.dibaca ? "" : " baru"}`}
                onClick={() => {
                  setBuka(false);
                  if (!n.dibaca) baca([n.id]);
                }}
              >
                <strong>{n.judul}</strong>
                {n.isi && <p>{n.isi}</p>}
                <small>{waktuRelatif(n.dibuat)}</small>
              </Link>
            ))
          )}
        </div>
      )}
    </div>
  );
}
