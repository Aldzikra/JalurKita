"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AuthCard, FieldPassword, kekuatan } from "@/components/AuthForm";
import { useSession } from "@/components/Session";

export default function DaftarPage() {
  const router = useRouter();
  const { user, register } = useSession();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", ulang: "" });
  const [error, setError] = useState<string | null>(null);
  const [sibuk, setSibuk] = useState(false);
  const [lanjut, setLanjut] = useState("/");

  useEffect(() => {
    const p = new URLSearchParams(window.location.search).get("lanjut");
    // eslint-disable-next-line react-hooks/set-state-in-effect -- baca URL browser sekali setelah hidrasi (tidak ada di SSR)
    if (p && p.startsWith("/") && !p.startsWith("//")) setLanjut(p);
  }, []);

  useEffect(() => {
    if (user) router.replace(lanjut === "/" ? "/profil" : lanjut);
  }, [user, lanjut, router]);

  const k = kekuatan(form.password);
  const cocok = form.ulang === "" || form.ulang === form.password;

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    if (form.password.length < 8) return setError("Kata sandi minimal 8 karakter.");
    if (form.password !== form.ulang) return setError("Konfirmasi kata sandi tidak sama.");
    setError(null);
    setSibuk(true);
    try {
      await register({ full_name: form.full_name.trim(), email: form.email.trim(), password: form.password });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mendaftar");
    } finally {
      setSibuk(false);
    }
  };

  return (
    <AuthCard title="Buat akun" lead="Gratis. Kumpulkan poin dari setiap laporan yang membantu kotamu.">
      <form className="auth-form" onSubmit={kirim} noValidate>
        <label className="field">
          <span>Nama lengkap</span>
          <input autoComplete="name" minLength={2} maxLength={80} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
        </label>
        <label className="field">
          <span>Email</span>
          <input type="email" autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </label>
        <FieldPassword id="pw-baru" label="Kata sandi" value={form.password} onChange={(v) => setForm({ ...form, password: v })} autoComplete="new-password" />
        <div className="strength" aria-live="polite">
          <div className="strength-track" aria-hidden="true">
            {[1, 2, 3].map((n) => (
              <span key={n} className={k.nilai >= n ? `on s${k.nilai}` : ""} />
            ))}
          </div>
          <small>{form.password ? `Kekuatan: ${k.label}` : "Minimal 8 karakter; lebih panjang lebih aman"}</small>
        </div>
        <FieldPassword
          id="pw-ulang"
          label="Ulangi kata sandi"
          value={form.ulang}
          onChange={(v) => setForm({ ...form, ulang: v })}
          autoComplete="new-password"
          hint={cocok ? undefined : "Belum sama dengan kata sandi"}
        />
        {error && (
          <p className="err" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="btn btn-dark btn-block" disabled={sibuk}>
          {sibuk ? "Membuat akun…" : "Daftar"}
        </button>
        <p className="privacy-note">
          Namamu tampil di laporan & papan peringkat; kamu bisa memilih anonim kapan saja di profil.
        </p>
      </form>
      <p className="auth-switch">
        Sudah punya akun? <Link href="/masuk">Masuk</Link>
      </p>
    </AuthCard>
  );
}
