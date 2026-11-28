"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AuthCard, FieldPassword } from "@/components/AuthForm";
import { useSession } from "@/components/Session";

/** Hanya path internal yang boleh jadi tujuan setelah masuk (cegah open redirect). */
const tujuanAman = (p: string | null) => (p && p.startsWith("/") && !p.startsWith("//") ? p : "/");

export default function LoginPage() {
  const router = useRouter();
  const { user, login } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sibuk, setSibuk] = useState(false);
  const [info, setInfo] = useState<{ lanjut: string; habis: boolean }>({ lanjut: "/", habis: false });

  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- baca URL browser sekali setelah hidrasi (tidak ada di SSR)
    setInfo({ lanjut: tujuanAman(q.get("lanjut")), habis: q.has("habis") });
  }, []);

  useEffect(() => {
    if (user) router.replace(info.lanjut);
  }, [user, info.lanjut, router]);

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSibuk(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal masuk");
      setPassword("");
    } finally {
      setSibuk(false);
    }
  };

  return (
    <AuthCard
      title="Masuk"
      lead="Melapor tetap terbuka untuk semua orang. Dengan masuk, kamu mengumpulkan poin, badge, dan riwayat laporan."
    >
      {info.habis && (
        <div className="banner banner-info" role="status">
          Sesimu telah berakhir. Silakan masuk kembali.
        </div>
      )}
      <form className="auth-form" onSubmit={kirim} noValidate>
        <label className="field">
          <span>Email</span>
          <input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <FieldPassword id="pw" label="Kata sandi" value={password} onChange={setPassword} autoComplete="current-password" />
        <div className="auth-row">
          <Link href="/lupa-password" className="link-inline">
            Lupa kata sandi?
          </Link>
        </div>
        {error && (
          <p className="err" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="btn btn-dark btn-block" disabled={sibuk || !email || !password}>
          {sibuk ? "Memeriksa…" : "Masuk"}
        </button>
      </form>
      <p className="auth-switch">
        Belum punya akun?{" "}
        <Link href={`/daftar${info.lanjut !== "/" ? `?lanjut=${encodeURIComponent(info.lanjut)}` : ""}`}>Daftar</Link>
      </p>
      <Link className="link-button" href="/unggah">
        Lapor tanpa akun (anonim)
      </Link>
    </AuthCard>
  );
}
