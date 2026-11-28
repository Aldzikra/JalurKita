"use client";

import { useState } from "react";
import { useSession } from "@/components/Session";
import { WajibMasuk } from "@/components/WajibMasuk";
import { getJson, useApi, waktuRelatif, type Peran } from "@/lib/api";

type Audit = {
  id: number;
  aksi: string;
  target: string | null;
  ip: string | null;
  perangkat: string | null;
  detail: Record<string, unknown> | null;
  waktu: string;
  email: string | null;
};
type Akun = { id: string; email: string; full_name: string | null; role: Peran; total_reports: number };

const NAMA_PERAN: Record<Peran, string> = {
  citizen: "Warga",
  volunteer: "Relawan",
  admin: "Admin",
  super_admin: "Super admin",
  petugas: "Petugas",
};
const NAMA_AKSI: Record<string, string> = {
  "auth.login": "Masuk",
  "auth.login_gagal": "Gagal masuk",
  "auth.logout": "Keluar",
  "auth.logout_semua": "Keluar semua perangkat",
  "auth.register": "Daftar",
  "auth.cabut_sesi": "Cabut sesi",
  "auth.refresh_dipakai_ulang": "Refresh token dipakai ulang (sesi dicabut)",
  "laporan.unggah": "Unggah laporan",
  "laporan.duplikat": "Laporan duplikat",
  "laporan.hapus": "Hapus laporan",
  "laporan.verifikasi": "Verifikasi laporan",
  "profil.ubah": "Ubah profil",
  "profil.avatar": "Ganti foto profil",
  "admin.ubah_peran": "Ubah peran",
  "admin.gabung_duplikat": "Gabung duplikat",
};

function Admin() {
  const { user } = useSession();
  const [ulang, setUlang] = useState(0);
  const { data: audit } = useApi<Audit[]>("/admin/audit?limit=100", 15_000);
  const { data: akun } = useApi<Akun[]>(`/admin/users?u=${ulang}`);
  const [pesan, setPesan] = useState<string | null>(null);
  const superAdmin = user?.role === "super_admin";

  const ubahPeran = async (id: string, role: Peran) => {
    try {
      await getJson(`/admin/users/${id}/role`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role }),
      });
      setPesan("Peran diperbarui");
      setUlang((n) => n + 1);
    } catch (e) {
      setPesan(e instanceof Error ? e.message : "Gagal mengubah peran");
    }
  };

  return (
    <>
      <h1 className="page-title">Admin</h1>
      {pesan && (
        <div className="banner banner-info" role="status">
          {pesan}
        </div>
      )}

      <h2 className="section-title">Pengguna & peran</h2>
      <div className="card scroll-x">
        <table>
          <thead>
            <tr>
              <th>Nama</th>
              <th>Email</th>
              <th>Laporan</th>
              <th>Peran</th>
            </tr>
          </thead>
          <tbody>
            {akun?.map((a) => (
              <tr key={a.id}>
                <td>{a.full_name ?? "—"}</td>
                <td>{a.email}</td>
                <td>{a.total_reports}</td>
                <td>
                  {superAdmin && a.id !== user?.id ? (
                    <select
                      className="md-select"
                      value={a.role}
                      aria-label={`Peran ${a.email}`}
                      onChange={(e) => ubahPeran(a.id, e.target.value as Peran)}
                    >
                      {(Object.keys(NAMA_PERAN) as Peran[]).map((r) => (
                        <option key={r} value={r}>
                          {NAMA_PERAN[r]}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <span className="chip chip-sm">{NAMA_PERAN[a.role]}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!superAdmin && <p className="photo-meta">Hanya super admin yang dapat mengubah peran.</p>}
      </div>

      <h2 className="section-title">Audit log</h2>
      <div className="card scroll-x">
        <table>
          <thead>
            <tr>
              <th>Waktu</th>
              <th>Aksi</th>
              <th>Pengguna</th>
              <th>Perangkat</th>
              <th>IP</th>
            </tr>
          </thead>
          <tbody>
            {audit?.map((a) => (
              <tr key={a.id} className={a.aksi.includes("gagal") || a.aksi.includes("ulang") ? "row-warn" : undefined}>
                <td title={new Date(a.waktu).toLocaleString("id-ID")}>{waktuRelatif(a.waktu)}</td>
                <td>{NAMA_AKSI[a.aksi] ?? a.aksi}</td>
                <td>{a.email ?? (a.detail?.detail_email as string | undefined) ?? "anonim"}</td>
                <td>{a.perangkat ?? "—"}</td>
                <td>{a.ip ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function AdminPage() {
  return (
    <WajibMasuk peran={["admin", "super_admin"]}>
      <Admin />
    </WajibMasuk>
  );
}
