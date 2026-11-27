"use client";

import Link from "next/link";
import { Highlights } from "@/components/Highlights";
import { CountUp, Reveal } from "@/components/Motion";
import { RecentReports } from "@/components/RecentReports";
import { Avatar } from "@/components/Reporter";
import { useSession } from "@/components/Session";
import { useApi, type Pengguna, type Statistik } from "@/lib/api";
import { formatNumber, levelProgress, nextLevelFor } from "@/lib/format";

export default function HomePage() {
  const { user } = useSession();
  return user ? <UserHome user={user} /> : <GuestHome />;
}

function GuestHome() {
  const { data: st, error } = useApi<Statistik>("/stats", 30_000);
  const persenSelesai = st && st.total ? Math.round((st.selesai / st.total) * 100) : 0;

  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <span className="pill pill-yellow">Audit trotoar bertenaga AI</span>
          <h1>Lihat Kota Lewat AI.</h1>
          <p className="hero-lead">
            Membantu pemerintah menemukan trotoar yang tidak aman dan meningkatkan
            aksesibilitas bagi pejalan kaki serta penyandang disabilitas melalui
            computer vision.
          </p>
          <div className="hero-actions">
            <Link className="btn btn-dark" href="/unggah">
              Mulai Melapor
            </Link>
            <Link className="btn btn-outline" href="/peta">
              Lihat Peta Aksesibilitas
            </Link>
          </div>
        </div>

        <Reveal className="statbox" delay={150}>
          <div>
            <div className="stat-value">
              <CountUp value={st?.total ?? 0} />
            </div>
            <div className="stat-label">Laporan terkumpul</div>
          </div>
          <div>
            <div className="stat-value">
              <CountUp value={persenSelesai} suffix="%" />
            </div>
            <div className="stat-label">Berhasil dianalisis</div>
          </div>
          <div>
            <div className="stat-value danger">
              <CountUp value={st?.merah ?? 0} />
            </div>
            <div className="stat-label">Ruas tidak aman</div>
          </div>
          <div className="stat-bar" aria-hidden="true">
            <span style={{ flex: st?.hijau ?? 0, background: "#4CAF50" }} />
            <span style={{ flex: st?.kuning ?? 0, background: "#FB8C00" }} />
            <span style={{ flex: st?.merah ?? 0, background: "#E53935" }} />
          </div>
          <div className="stat-note">
            {error
              ? "Server tidak terjangkau"
              : st
                ? `${formatNumber(st.ruas_diaudit)} ruas diaudit · profil kursi roda`
                : "Memuat data…"}
          </div>
        </Reveal>
      </section>

      <Highlights />
      <RecentReports />
    </>
  );
}

function UserHome({ user }: { user: Pengguna }) {
  const { logout } = useSession();
  const points = user.total_points;
  const nextLevel = nextLevelFor(points);
  const progress = levelProgress(points);
  const nama = user.full_name ?? "Pelapor anonim";

  return (
    <>
      <section className="hero hero-user">
        <div className="hero-copy">
          <div className="welcome-note">Selamat datang kembali</div>
          <h1 className="user-name">
            <Avatar src={user.avatar_url} name={user.full_name} size={56} /> {nama}
          </h1>
          <span className="pill pill-yellow">{user.badge}</span>
          <div className="progress-label">
            {nextLevel
              ? `${formatNumber(points)} / ${formatNumber(nextLevel.min)} poin menuju ${nextLevel.name}`
              : `${formatNumber(points)} poin · level tertinggi tercapai`}
          </div>
          <div
            className="progress-track"
            role="progressbar"
            aria-valuenow={progress}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Kemajuan menuju level berikutnya"
          >
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
        <div className="user-actions">
          <Link className="btn btn-dark" href="/unggah">
            Laporkan trotoar
          </Link>
          <button type="button" className="btn btn-outline btn-sm" onClick={logout}>
            Keluar
          </button>
        </div>
      </section>

      <div className="grid-auto home-stats">
        {[
          { label: "Laporan saya", value: user.total_reports, cls: "" },
          { label: "Total poin", value: user.total_points, cls: "" },
          { label: "Peringkat", value: user.peringkat, cls: "metric-safe", prefix: "#" },
          { label: "Ruas yang saya laporkan", value: user.ruas_dilaporkan ?? 0, cls: "" },
        ].map((m, i) => (
          <Reveal key={m.label} className="card lift" delay={i * 80}>
            <div className="metric-label">{m.label}</div>
            <div className={`metric ${m.cls}`}>
              {m.prefix}
              <CountUp value={m.value} />
            </div>
          </Reveal>
        ))}
      </div>

      <RecentReports userId={user.id} judul="Laporan terbaru saya" />
      <Highlights />
      <RecentReports />
    </>
  );
}
