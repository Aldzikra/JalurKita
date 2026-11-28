import Link from "next/link";
import { AuthCard } from "@/components/AuthForm";

export default function ResetPasswordPage() {
  return (
    <AuthCard title="Atur ulang kata sandi" lead="Halaman ini dibuka dari tautan di email atur ulang kata sandi.">
      <div className="banner banner-info">Segera hadir: atur ulang kata sandi lewat email belum aktif di versi demo.</div>
      <div className="auth-form" aria-disabled="true">
        <label className="field">
          <span>Kata sandi baru</span>
          <input type="password" disabled autoComplete="new-password" />
        </label>
        <label className="field">
          <span>Ulangi kata sandi baru</span>
          <input type="password" disabled autoComplete="new-password" />
        </label>
        <button type="button" className="btn btn-dark btn-block" disabled>
          Simpan kata sandi
        </button>
      </div>
      <p className="auth-switch">
        <Link href="/masuk">Kembali ke halaman masuk</Link>
      </p>
    </AuthCard>
  );
}
