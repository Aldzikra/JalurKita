"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthCard } from "@/components/AuthForm";
import { getJson } from "@/lib/api";

export default function LupaPasswordPage() {
  const [email, setEmail] = useState("");
  const [pesan, setPesan] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const r = await getJson<{ detail: string }>("/auth/forgot-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim() }),
      });
      setPesan(r.detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengirim");
    }
  };

  return (
    <AuthCard title="Lupa kata sandi" lead="Masukkan email akunmu. Kami akan mengirim tautan untuk mengatur ulang kata sandi.">
      <div className="banner banner-info">Segera hadir: pengiriman email belum aktif di versi demo ini.</div>
      {pesan ? (
        <div className="banner banner-ok" role="status">
          {pesan}
        </div>
      ) : (
        <form className="auth-form" onSubmit={kirim} noValidate>
          <label className="field">
            <span>Email</span>
            <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </label>
          {error && (
            <p className="err" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="btn btn-dark btn-block" disabled={!email}>
            Kirim tautan
          </button>
        </form>
      )}
      <p className="auth-switch">
        Ingat kata sandinya? <Link href="/masuk">Masuk</Link>
      </p>
    </AuthCard>
  );
}
