"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, type ChangeEvent, type CSSProperties, type FormEvent } from "react";
import { Icon } from "@/components/Icon";
import { CountUp, Reveal } from "@/components/Motion";
import { Avatar } from "@/components/Reporter";
import { ScoreBadge } from "@/components/ScoreBadge";
import { StatusChip } from "@/components/Status";
import { useSession } from "@/components/Session";
import { WajibMasuk } from "@/components/WajibMasuk";
import { fotoUrl, namaRuas, useApi, waktuRelatif, type Laporan, type StatusLaporan } from "@/lib/api";
import { formatNumber, levelProgress, nextLevelFor } from "@/lib/format";
import { PENCAPAIAN } from "@/lib/pencapaian";

const FILTER: { id: "semua" | StatusLaporan; label: string }[] = [
  { id: "semua", label: "Semua" },
  { id: "processing", label: "Diproses" },
  { id: "verifikasi", label: "Menunggu verifikasi" },
  { id: "done", label: "Selesai" },
  { id: "ditolak", label: "Ditolak" },
];

function Switch({ label, ket, checked, onChange }: { label: string; ket: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="switch-row">
      <span>
        <strong>{label}</strong>
        <small>{ket}</small>
      </span>
      <input type="checkbox" role="switch" className="md-switch" checked={checked} onChange={(e) => onChange(e.target.checked)} />
    </label>
  );
}

export default function ProfilPage() {
  return (
    <WajibMasuk>
      <Profil />
    </WajibMasuk>
  );
}

function Profil() {
  const router = useRouter();
  const { user, simpan, unggahAvatar, logout } = useSession();
  const [edit, setEdit] = useState(false);
  const [form, setForm] = useState({ full_name: "", username: "", bio: "" });
  const [pesan, setPesan] = useState<{ teks: string; galat?: boolean } | null>(null);
  const [filter, setFilter] = useState<(typeof FILTER)[number]["id"]>("semua");
  const fotoRef = useRef<HTMLInputElement>(null);
  const { data: laporan } = useApi<Laporan[]>("/me/reports?limit=500", 20_000);

  if (!user) return <div className="card skeleton" style={{ height: 320 }} aria-busy="true" />;

  const tampil = (teks: string, galat = false) => {
    setPesan({ teks, galat });
    setTimeout(() => setPesan(null), 2600);
  };

  const simpanProfil = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await simpan({
        full_name: form.full_name.trim(),
        username: form.username.trim().toLowerCase() || undefined,
        bio: form.bio,
      });
      setEdit(false);
      tampil("Profil disimpan");
    } catch (err) {
      tampil(err instanceof Error ? err.message : "Gagal menyimpan", true);
    }
  };

  const ubah = async (patch: Parameters<typeof simpan>[0], teks: string) => {
    try {
      await simpan(patch);
      tampil(teks);
    } catch {
      tampil("Gagal menyimpan pengaturan", true);
    }
  };

  const gantiFoto = async (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    try {
      await unggahAvatar(f);
      tampil("Foto profil diperbarui");
    } catch (err) {
      tampil(err instanceof Error ? err.message : "Gagal mengunggah foto", true);
    }
  };

  const next = nextLevelFor(user.total_points);
  const riwayat = (laporan ?? []).filter(
    (l) => filter === "semua" || l.status === filter || (filter === "processing" && l.status === "queued"),
  );

  return (
    <>
      <div className="profile-grid">
        {/* Identitas */}
        <Reveal className="card profile-head">
          <button type="button" className="avatar-edit" onClick={() => fotoRef.current?.click()} aria-label="Ganti foto profil">
            <Avatar src={user.avatar_url} name={user.full_name ?? "?"} size={96} />
            <span className="avatar-edit-badge" aria-hidden="true">
              <Icon nama="kamera" size={16} />
            </span>
          </button>
          <input ref={fotoRef} type="file" accept="image/jpeg,image/png" className="file-input" onChange={gantiFoto} tabIndex={-1} aria-hidden="true" />

          {edit ? (
            <form className="profile-form" onSubmit={simpanProfil}>
              <label className="field">
                <span>Nama</span>
                <input required minLength={2} maxLength={80} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
              </label>
              <label className="field">
                <span>Username</span>
                <input
                  pattern="[a-z0-9._]{3,20}"
                  maxLength={20}
                  placeholder="mis. rina_jalan"
                  value={form.username}
                  onChange={(e) => setForm({ ...form, username: e.target.value.toLowerCase() })}
                />
                <small>3–20 huruf kecil, angka, titik, atau garis bawah</small>
              </label>
              <label className="field">
                <span>Bio singkat</span>
                <textarea maxLength={160} rows={3} value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} />
                <small>{form.bio.length}/160</small>
              </label>
              <div className="row-actions">
                <button type="button" className="btn btn-text" onClick={() => setEdit(false)}>
                  Batal
                </button>
                <button type="submit" className="btn btn-dark">
                  Simpan
                </button>
              </div>
            </form>
          ) : (
            <div className="profile-id">
              <h1 className="profile-name">{user.full_name}</h1>
              <div className="profile-handle">{user.username ? `@${user.username}` : "Belum ada username"}</div>
              {user.bio && <p className="body-md">{user.bio}</p>}
              <div className="chip-row">
                <span className="chip chip-primary">{user.badge}</span>
                <span className="chip">Peringkat #{user.peringkat}</span>
              </div>
              <div className="row-actions">
                <button type="button" className="btn btn-tonal btn-sm" onClick={() => {
                    setForm({ full_name: user.full_name ?? "", username: user.username ?? "", bio: user.bio ?? "" });
                    setEdit(true);
                  }}>
                  <Icon nama="edit" size={18} /> Edit profil
                </button>
                <button type="button" className="btn btn-text btn-sm" onClick={async () => { await logout(); router.push("/"); }}>
                  Keluar
                </button>
              </div>
            </div>
          )}
        </Reveal>

        {/* Privasi & notifikasi */}
        <Reveal className="card" delay={80}>
          <h2 className="card-title">Privasi</h2>
          <Switch
            label="Tampilkan nama"
            ket="Nonaktif: laporanmu tampil sebagai warga anonim, namamu disamarkan di peringkat"
            checked={user.show_name}
            onChange={(v) => ubah({ show_name: v }, v ? "Nama ditampilkan" : "Kamu sekarang anonim")}
          />
          <Switch
            label="Tampilkan foto profil"
            ket="Foto tampil di kartu laporan dan papan peringkat"
            checked={user.show_avatar}
            onChange={(v) => ubah({ show_avatar: v }, v ? "Foto profil ditampilkan" : "Foto profil disembunyikan")}
          />
          <h2 className="card-title card-title-gap">Notifikasi</h2>
          <Switch
            label="Status laporan"
            ket="Kabari saat laporan selesai dianalisis atau diverifikasi"
            checked={!!user.notif_status}
            onChange={(v) => ubah({ notif_status: v }, "Pengaturan notifikasi disimpan")}
          />
          <Switch
            label="Ringkasan mingguan"
            ket="Rekap kontribusimu dan perbaikan di sekitarmu"
            checked={!!user.notif_mingguan}
            onChange={(v) => ubah({ notif_mingguan: v }, "Pengaturan notifikasi disimpan")}
          />
          <p className="photo-meta">Preferensi tersimpan; pengiriman notifikasi aktif setelah akun terverifikasi.</p>

          <h2 className="card-title card-title-gap">Akun & keamanan</h2>
          <div className="link-list">
            <span className="link-row">
              <span>
                <strong>Email</strong>
                <small>{user.email}</small>
              </span>
            </span>
            <Link href="/sesi" className="link-row">
              <span>
                <strong>Sesi & perangkat</strong>
                <small>Lihat perangkat yang masuk, keluar dari semua perangkat</small>
              </span>
              <span aria-hidden="true">›</span>
            </Link>
            {user.role && ["volunteer", "admin", "super_admin"].includes(user.role) && (
              <Link href="/verifikasi" className="link-row">
                <span>
                  <strong>Antrean verifikasi</strong>
                  <small>Tinjau laporan yang menunggu verifikasi relawan</small>
                </span>
                <span aria-hidden="true">›</span>
              </Link>
            )}
            {user.role && ["admin", "super_admin"].includes(user.role) && (
              <Link href="/admin" className="link-row">
                <span>
                  <strong>Admin</strong>
                  <small>Audit log dan peran pengguna</small>
                </span>
                <span aria-hidden="true">›</span>
              </Link>
            )}
          </div>
        </Reveal>
      </div>

      {/* Statistik */}
      <h2 className="section-title">Statistik</h2>
      <div className="stat-grid">
        {[
          { label: "Total laporan", nilai: user.total_reports },
          { label: "Total poin", nilai: user.total_points },
          { label: "Kontribusi bulan ini", nilai: user.laporan_bulan_ini ?? 0 },
          { label: "Ruas dilaporkan", nilai: user.ruas_dilaporkan ?? 0 },
        ].map((m, i) => (
          <Reveal key={m.label} className="card stat-card" delay={i * 60}>
            <span className="label-sm">{m.label}</span>
            <strong className="stat-number">
              <CountUp value={m.nilai} />
            </strong>
          </Reveal>
        ))}
        <Reveal className="card stat-card" delay={240}>
          <span className="label-sm">Akurasi laporan</span>
          <strong className="stat-number">{user.akurasi != null ? `${user.akurasi}%` : "—"}</strong>
          <small>
            {user.akurasi != null
              ? `dari ${user.temuan_ditinjau} temuan yang ditinjau relawan`
              : "Muncul setelah relawan meninjau temuanmu"}
          </small>
        </Reveal>
        <Reveal className="card stat-card" delay={300}>
          <span className="label-sm">Badge</span>
          <strong className="stat-number stat-text">{user.badge}</strong>
          <div className="progress-track" role="progressbar" aria-valuenow={levelProgress(user.total_points)} aria-valuemin={0} aria-valuemax={100} aria-label="Kemajuan menuju badge berikutnya">
            <div className="progress-fill" style={{ width: `${levelProgress(user.total_points)}%` }} />
          </div>
          <small>
            {next ? `${formatNumber(next.min - user.total_points)} poin lagi menuju ${next.name}` : "Badge tertinggi tercapai"}
          </small>
        </Reveal>
      </div>

      {/* Pencapaian */}
      <h2 className="section-title">Pencapaian</h2>
      <div className="achievement-grid">
        {PENCAPAIAN.map((a, i) => {
          const nilai = a.nilai(user);
          const terbuka = nilai >= a.target;
          const persen = Math.min(100, Math.round((nilai / a.target) * 100));
          return (
            <Reveal key={a.id} className={`card achievement${terbuka ? " open" : ""}`} delay={i * 50}>
              <span className="achievement-icon">
                <Icon nama={terbuka ? a.ikon : "kunci"} />
              </span>
              <strong>{a.nama}</strong>
              <small>{a.ket}</small>
              <div className="progress-track small" aria-hidden="true">
                <div className="progress-fill" style={{ width: `${persen}%` } as CSSProperties} />
              </div>
              <small className="achievement-progress">
                {terbuka ? "Terbuka" : `${formatNumber(Math.min(nilai, a.target))} / ${formatNumber(a.target)}`}
              </small>
            </Reveal>
          );
        })}
      </div>

      {/* Riwayat */}
      <div className="section-head">
        <h2 className="section-title">Riwayat laporan</h2>
        <Link href="/unggah" className="btn btn-outline btn-sm">
          Kirim laporan
        </Link>
      </div>
      <div className="segmented" role="tablist" aria-label="Filter status">
        {FILTER.map((f) => (
          <button key={f.id} type="button" role="tab" aria-selected={filter === f.id} className={filter === f.id ? "on" : ""} onClick={() => setFilter(f.id)}>
            {f.label}
          </button>
        ))}
      </div>
      {laporan && riwayat.length === 0 ? (
        <div className="empty-state compact">
          <p>{filter === "semua" ? "Belum ada laporan. Mulai dari trotoar di dekatmu." : "Tidak ada laporan dengan status ini."}</p>
          {filter === "semua" && (
            <Link className="btn btn-dark" href="/unggah">
              Kirim laporan pertama
            </Link>
          )}
        </div>
      ) : (
        <ul className="history-list">
          {(laporan ? riwayat : []).map((l) => (
            <li key={l.id}>
              <Link href={`/laporan/${l.id}`} className="history-item">
                <span className="history-thumb">
                  {l.ada_foto && (
                    // eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API
                    <img src={fotoUrl(l.id, true)} alt="" loading="lazy" />
                  )}
                </span>
                <span className="history-main">
                  <strong>{namaRuas(l)}</strong>
                  <small>
                    {waktuRelatif(l.created_at)}
                    {l.ai_summary ? ` · ${l.ai_summary}` : ""}
                  </small>
                </span>
                <span className="history-meta">
                  <StatusChip status={l.status} />
                  {l.accessibility_score != null && <ScoreBadge score={Math.round(l.accessibility_score)} />}
                </span>
              </Link>
            </li>
          ))}
          {!laporan && [0, 1, 2].map((i) => <li key={i} className="history-item skeleton" style={{ height: 76 }} />)}
        </ul>
      )}

      <div className={`toast${pesan ? " show" : ""}${pesan?.galat ? " toast-error" : ""}`} role="status" aria-live="polite">
        {pesan?.teks}
      </div>
    </>
  );
}
