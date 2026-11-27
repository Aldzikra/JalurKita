import Link from "next/link";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Halaman tidak ditemukan",
};

export default function NotFound() {
  return (
    <section className="login-card">
      <h1 className="login-title">Halaman tidak ditemukan</h1>
      <p className="login-lead">
        Alamat yang kamu buka tidak tersedia. Kembali ke beranda untuk melihat peta
        aksesibilitas dan laporan warga.
      </p>
      <Link className="btn btn-dark" href="/">
        Kembali ke beranda
      </Link>
    </section>
  );
}
