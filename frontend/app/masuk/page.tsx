"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { useSession } from "@/components/Session";

export default function LoginPage() {
  const router = useRouter();
  const { user, login } = useSession();
  useEffect(() => {
    if (user) router.replace("/profil");
  }, [user, router]);
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | undefined>();
  const [sibuk, setSibuk] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) {
      setError("Masukkan alamat email yang valid");
      return;
    }
    setSibuk(true);
    try {
      await login(email.trim());
      // efek di atas mengarahkan ke /profil setelah sesi terisi
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal masuk");
    } finally {
      setSibuk(false);
    }
  };

  if (user) return null; // sudah masuk: diarahkan ke profil (pengaturan privasi ada di sana)

  return (
    <form className="login-card" onSubmit={handleSubmit} noValidate>
      <h1 className="login-title">Masuk</h1>
      <p className="login-lead">
        Melapor tetap terbuka untuk semua orang. Dengan masuk, kamu dapat mengumpulkan poin, lencana, dan
        tempat di Sorotan hari ini.
      </p>

      <div className="field">
        <label htmlFor="login-email">Email</label>
        <input
          id="login-email"
          type="email"
          placeholder="kamu@contoh.com"
          autoComplete="username"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value);
            setError(undefined);
          }}
          aria-invalid={Boolean(error)}
          aria-describedby="err-email login-hint"
        />
        <div className="err" id="err-email" role="alert">
          {error}
        </div>
      </div>

      <div className="privacy-note" id="login-hint">
        Mode pengembangan: belum ada kata sandi (menyusul di T12). Akun contoh dari seed:{" "}
        <code>aldzikra@jalurkita.test</code>, <code>budi@jalurkita.test</code>, <code>siti@jalurkita.test</code>,{" "}
        <code>raka@jalurkita.test</code>, <code>nabila@jalurkita.test</code>.
      </div>

      <button type="submit" className="btn btn-dark" disabled={sibuk}>
        {sibuk ? "Memeriksa…" : "Lanjutkan"}
      </button>
      <Link className="link-button" href="/">
        Tetap melaporkan secara anonim
      </Link>
    </form>
  );
}
