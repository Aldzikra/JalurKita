"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BrandMark } from "@/components/Brand";
import { useDemo } from "@/components/DemoProvider";
import { formatNumber } from "@/lib/format";

const NAV = [
  { href: "/", label: "Beranda" },
  { href: "/peta", label: "Peta Aksesibilitas" },
  { href: "/unggah", label: "Unggah Laporan" },
  { href: "/papan-peringkat", label: "Papan Peringkat" },
  { href: "/statistik", label: "Statistik" },
];

export function Header() {
  const pathname = usePathname();
  const { user, points } = useDemo();

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <header className="site-header">
      <div className="bar">
        <Link href="/" className="brand" aria-label="JalurKita, ke beranda">
          <BrandMark />
          <span>
            Jalur<span className="brand-accent">Kita</span>
          </span>
        </Link>

        <nav aria-label="Navigasi utama">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`nav-btn${isActive(item.href) ? " active" : ""}`}
              aria-current={isActive(item.href) ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>

        {user ? (
          <Link href="/papan-peringkat" className="btn auth-user">
            @{user} · {formatNumber(points)} poin
          </Link>
        ) : (
          <Link href="/masuk" className="btn btn-dark auth-login">
            Masuk
          </Link>
        )}
      </div>
    </header>
  );
}
