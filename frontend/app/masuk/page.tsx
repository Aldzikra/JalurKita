"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useDemo } from "@/components/DemoProvider";

type Errors = {
  email?: string;
  name?: string;
};

export default function LoginPage() {
  const router = useRouter();
  const { user, showName, login, logout, setShowName } = useDemo();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("rina_jalan");
  const [errors, setErrors] = useState<Errors>({});

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors: Errors = {};

    if (!email.trim()) {
      nextErrors.email = "Masukkan email atau nomor telepon dulu";
    }
    if (!/^[a-z0-9._]{3,20}$/i.test(name.trim())) {
      nextErrors.name = "3–20 huruf, angka, titik, atau garis bawah";
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    login(name.trim());
    router.push("/");
  };

  if (user) {
    return (
      <section className="login-card">
        <h1 className="login-title">Sudah masuk</h1>
        <p className="login-lead">
          Kamu masuk sebagai <strong>@{user}</strong>.
        </p>
        <Link className="btn btn-dark" href="/">
          Kembali ke beranda
        </Link>
        <button type="button" className="link-button" onClick={logout}>
          Keluar dari akun demo
        </button>
      </section>
    );
  }

  return (
    <form className="login-card" onSubmit={handleSubmit} noValidate>
      <h1 className="login-title">Masuk</h1>
      <p className="login-lead">
        Melapor tetap terbuka untuk semua orang. Dengan masuk, kamu dapat mengumpulkan
        poin, lencana, dan tempat di Sorotan hari ini.
      </p>

      <div className="field">
        <label htmlFor="login-email">Email atau telepon</label>
        <input
          id="login-email"
          placeholder="kamu@contoh.com"
          autoComplete="username"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value);
            setErrors((current) => ({ ...current, email: undefined }));
          }}
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? "err-email" : undefined}
        />
        <div className="err" id="err-email">
          {errors.email}
        </div>
      </div>

      <div className="field">
        <label htmlFor="login-name">Nama panggilan publik</label>
        <input
          id="login-name"
          placeholder="rina_jalan"
          value={name}
          onChange={(event) => {
            setName(event.target.value);
            setErrors((current) => ({ ...current, name: undefined }));
          }}
          aria-invalid={Boolean(errors.name)}
          aria-describedby={errors.name ? "err-name" : undefined}
        />
        <div className="err" id="err-name">
          {errors.name}
        </div>
      </div>

      <button
        type="button"
        className={`toggle-show ${showName ? "on" : "off"}`}
        aria-pressed={showName}
        onClick={() => setShowName(!showName)}
      >
        {showName ? "Aktif" : "Nonaktif"}: tampilkan nama panggilanku di Sorotan hari ini
      </button>

      <div className="privacy-note">
        Sorotan publik hanya menampilkan nama panggilan dan tanggal, tidak pernah jam
        atau peta semua laporanmu.
      </div>

      <button type="submit" className="btn btn-dark">
        Lanjutkan
      </button>
      <Link className="link-button" href="/">
        Tetap melaporkan secara anonim
      </Link>
    </form>
  );
}
