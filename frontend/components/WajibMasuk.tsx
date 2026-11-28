"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { useSession } from "@/components/Session";
import type { Peran } from "@/lib/api";

/** Penjaga route privat: belum masuk → ke /masuk?lanjut=…; peran kurang → pesan akses ditolak. */
export function WajibMasuk({ children, peran }: { children: ReactNode; peran?: Peran[] }) {
  const { user, hydrated, sesiHabis } = useSession();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    if (hydrated && !user) {
      router.replace(`/masuk?lanjut=${encodeURIComponent(path)}${sesiHabis ? "&habis=1" : ""}`);
    }
  }, [hydrated, user, sesiHabis, path, router]);

  if (!hydrated || !user) return <div className="card skeleton" style={{ height: 320 }} aria-busy="true" />;
  if (peran && !peran.includes(user.role!)) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon" aria-hidden="true">
          !
        </div>
        <h1>Akses ditolak</h1>
        <p>Halaman ini hanya untuk {peran.includes("volunteer") ? "relawan dan admin" : "admin"}.</p>
        <Link className="btn btn-dark" href="/">
          Kembali ke beranda
        </Link>
      </div>
    );
  }
  return <>{children}</>;
}
