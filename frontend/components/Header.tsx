"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BrandMark } from "@/components/Brand";
import { Icon } from "@/components/Icon";
import { LoncengNotifikasi } from "@/components/Notifikasi";
import { Avatar } from "@/components/Reporter";
import { useSession } from "@/components/Session";
import { formatNumber } from "@/lib/format";

const NAV = [
  { href: "/", label: "Beranda", ikon: "beranda" },
  { href: "/peta", label: "Peta", panjang: "Peta Aksesibilitas", ikon: "peta" },
  {
    href: "/unggah",
    label: "Lapor",
    panjang: "Unggah Laporan",
    ikon: "unggah",
  },
  {
    href: "/papan-peringkat",
    label: "Peringkat",
    panjang: "Papan Peringkat",
    ikon: "peringkat",
  },
  { href: "/statistik", label: "Statistik", ikon: "statistik" },
] as const;

/** Tautan tambahan sesuai peran (hanya tampilan; akses tetap dijaga server). */
function navPeran(role?: string) {
  const tambahan: { href: string; label: string }[] = [];
  if (role && ["volunteer", "admin", "super_admin"].includes(role))
    tambahan.push({ href: "/verifikasi", label: "Verifikasi" });
  if (role && ["admin", "super_admin"].includes(role))
    tambahan.push({ href: "/admin", label: "Admin" });
  return tambahan;
}

export function Header() {
  const pathname = usePathname();
  const { user } = useSession();
  const peran = navPeran(user?.role); // relawan/admin: label pendek agar navbar tetap satu baris
  const aktif = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <>
      <header className="site-header">
        <div className="bar">
          <Link href="/" className="brand" aria-label="JalurKita, ke beranda">
            <BrandMark />
            <span>
              Jalur<span className="brand-accent">Kita</span>
            </span>
          </Link>

          <nav aria-label="Navigasi utama" className="top-nav">
            {[...NAV, ...peran].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`nav-btn${aktif(item.href) ? " active" : ""}`}
                aria-current={aktif(item.href) ? "page" : undefined}
              >
                {"panjang" in item && !peran.length ? item.panjang : item.label}
              </Link>
            ))}
          </nav>

          <div className="bar-end">
            {user && <LoncengNotifikasi />}
            {user ? (
              <Link
                href="/profil"
                className={`btn auth-user${aktif("/profil") ? " active" : ""}`}
                aria-label="Profil saya"
              >
                <Avatar src={user.avatar_url} name={user.full_name} size={28} />
                <span className="auth-user-text">
                  {user.full_name?.split(" ")[0] ?? "Profil"} ·{" "}
                  {formatNumber(user.total_points)} poin
                </span>
              </Link>
            ) : (
              <Link href="/masuk" className="btn btn-dark auth-login">
                Masuk
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* Navigation bar MD3 untuk layar kecil */}
      <nav aria-label="Navigasi utama" className="bottom-nav">
        {NAV.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={aktif(item.href) ? "active" : undefined}
            aria-current={aktif(item.href) ? "page" : undefined}
          >
            <span className="bottom-nav-icon">
              <Icon nama={item.ikon} size={22} />
            </span>
            {item.label}
          </Link>
        ))}
      </nav>
    </>
  );
}
