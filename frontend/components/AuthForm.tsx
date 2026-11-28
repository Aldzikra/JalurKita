"use client";

import { useState, type ReactNode } from "react";

/** Kartu formulir autentikasi yang seragam (masuk, daftar, lupa/atur ulang kata sandi). */
export function AuthCard({ title, lead, children }: { title: string; lead?: ReactNode; children: ReactNode }) {
  return (
    <section className="auth-card card">
      <h1 className="login-title">{title}</h1>
      {lead && <p className="login-lead">{lead}</p>}
      {children}
    </section>
  );
}

export function FieldPassword({
  label,
  value,
  onChange,
  autoComplete,
  hint,
  id,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete: "current-password" | "new-password";
  hint?: string;
  id: string;
}) {
  const [lihat, setLihat] = useState(false);
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      <span className="field-affix">
        <input
          id={id}
          type={lihat ? "text" : "password"}
          autoComplete={autoComplete}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          required
          minLength={autoComplete === "new-password" ? 8 : 1}
          maxLength={128}
        />
        <button type="button" className="btn btn-text btn-sm" onClick={() => setLihat(!lihat)} aria-pressed={lihat}>
          {lihat ? "Sembunyikan" : "Lihat"}
        </button>
      </span>
      {hint && <small>{hint}</small>}
    </label>
  );
}

/** Kekuatan kata sandi sederhana untuk umpan balik (validasi sebenarnya di server: min. 8). */
export function kekuatan(pw: string): { nilai: 0 | 1 | 2 | 3; label: string } {
  let n = 0;
  if (pw.length >= 8) n++;
  if (pw.length >= 12) n++;
  if (/[0-9]/.test(pw) && /[a-zA-Z]/.test(pw) && /[^a-zA-Z0-9]/.test(pw)) n++;
  const label = ["Terlalu pendek", "Cukup", "Baik", "Kuat"][n];
  return { nilai: n as 0 | 1 | 2 | 3, label };
}
