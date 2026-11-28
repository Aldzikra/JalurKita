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
type Monitoring = {
  server_error: number;
  ai_gagal: number;
  upload_gagal: number;
  worker_gagal: number;
  login_gagal: number;
  laporan_macet: number;
  antrean_verifikasi: number;
  peristiwa: { id: number; jenis: string; pesan: string; request_id: string | null; waktu: string }[];
};
const NAMA_PERISTIWA: Record<string, string> = {
  server_error: "Galat server",
  ai_gagal: "Inferensi AI gagal",
  upload_gagal: "Upload ditolak",
  worker_gagal: "Worker gagal",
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
  "admin.tindak_lanjut": "Tindak lanjut ruas",
  "admin.export_csv": "Export CSV",
};

function Admin() {
  const { user } = useSession();
  const [ulang, setUlang] = useState(0);
  const { data: audit } = useApi<Audit[]>("/admin/audit?limit=100", 15_000);
  const { data: mon, error: galatMon } = useApi<Monitoring>("/admin/monitoring", 15_000);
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

      <h2 className="section-title">Monitoring 24 jam terakhir</h2>
      {galatMon && <p className="err" role="alert">{galatMon}</p>}
      <div className="grid-auto">
        {[
          { label: "Galat server", v: mon?.server_error },
          { label: "Inferensi AI gagal", v: mon?.ai_gagal },
          { label: "Upload ditolak", v: mon?.upload_gagal },
          { label: "Worker gagal", v: mon?.worker_gagal },
          { label: "Login gagal", v: mon?.login_gagal },
          { label: "Laporan macet > 5 menit", v: mon?.laporan_macet },
          { label: "Antrean verifikasi", v: mon?.antrean_verifikasi },
        ].map((m) => (
          <div key={m.label} className="card">
            <div className="metric-label">{m.label}</div>
            <div className={`metric${m.v ? " metric-alert" : ""}`}>{m.v ?? "…"}</div>
          </div>
        ))}
      </div>
      {mon && mon.peristiwa.length > 0 && (
        <div className="card scroll-x">
          <table>
            <thead>
              <tr>
                <th>Waktu</th>
                <th>Jenis</th>
                <th>Pesan</th>
                <th>Request ID</th>
              </tr>
            </thead>
            <tbody>
              {mon.peristiwa.slice(0, 20).map((p) => (
                <tr key={p.id} className="row-warn">
                  <td title={new Date(p.waktu).toLocaleString("id-ID")}>{waktuRelatif(p.waktu)}</td>
                  <td>{NAMA_PERISTIWA[p.jenis] ?? p.jenis}</td>
                  <td>{p.pesan}</td>
                  <td><code>{p.request_id ?? "—"}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="photo-meta">
        Prioritas perbaikan, tindak lanjut, dan export CSV/PDF ada di <a href="/statistik">dashboard pemerintah</a>.
      </p>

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
                <td>{a.email ?? (a.detail?.email as string | undefined) ?? (a.detail?.detail_email as string | undefined) ?? "anonim"}</td>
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
