"use client";

import Link from "next/link";
import { Highlights } from "@/components/Highlights";
import { CountUp, Reveal } from "@/components/Motion";
import { RecentReports } from "@/components/RecentReports";
import { ScoreBadge } from "@/components/ScoreBadge";
import { useDemo } from "@/components/DemoProvider";
import {
  BADGES,
  LOCKED_BADGE,
  MY_REPORTS,
  NEW_REPORT,
} from "@/lib/data";
import { useApi, type Statistik } from "@/lib/api";
import {
  formatNumber,
  levelFor,
  levelProgress,
  nextLevelFor,
} from "@/lib/format";
import { buildLeaderboard } from "@/lib/leaderboard";

export default function HomePage() {
  const { user } = useDemo();
  return user ? <UserHome /> : <GuestHome />;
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

function UserHome() {
  const {
    user,
    points,
    hasNewReport,
    logout,
  } = useDemo();

  const nextLevel = nextLevelFor(points);
  const progress = levelProgress(points);
  const rank = buildLeaderboard(user, points).find((row) => row.isYou)?.rank;
  const reports = hasNewReport ? [NEW_REPORT, ...MY_REPORTS] : MY_REPORTS;
  const reportCount = 61 + (hasNewReport ? 1 : 0);

  return (
    <>
      <section className="hero hero-user">
        <div className="hero-copy">
          <div className="welcome-note">Selamat datang kembali</div>
          <h1 className="user-name">@{user}</h1>
          <span className="pill pill-yellow">{levelFor(points)}</span>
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
        <div className="card">
          <div className="metric-label">Laporan saya</div>
          <div className="metric">{reportCount}</div>
        </div>
        <div className="card">
          <div className="metric-label">Ruas yang dipetakan pertama</div>
          <div className="metric">9</div>
        </div>
        <div className="card">
          <div className="metric-label">Tiket kota terpicu</div>
          <div className="metric metric-danger">7</div>
        </div>
        <div className="card">
          <div className="metric-label">Trotoar diperbaiki</div>
          <div className="metric metric-safe">3</div>
        </div>
      </div>

      <div className="row home-columns">
        <div className="card scroll-x reports-card">
          <div className="reports-title">Laporan terbaru saya</div>
          <table>
            <thead>
              <tr>
                <th>Jalan</th>
                <th>Tanggal</th>
                <th>Skor AI</th>
                <th>Status</th>
                <th>Poin</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((report) => (
                <tr key={`${report.name}-${report.date}`}>
                  <td style={{ fontWeight: 500 }}>{report.name}</td>
                  <td style={{ color: "var(--text2)" }}>{report.date}</td>
                  <td>
                    <ScoreBadge score={report.score} />
                  </td>
                  <td>{report.status}</td>
                  <td style={{ fontWeight: 600 }}>{report.points}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="home-side">
          <div className="card badges-card">
            <div className="badges-title">Lencana</div>
            <div className="badge-chips">
              {BADGES.map((badge) => (
                <span key={badge} className="chip badge-chip">
                  {badge}
                </span>
              ))}
              <span className="chip badge-chip locked">{LOCKED_BADGE}</span>
            </div>
          </div>

          <div className="card">
            <div className="week-title">Minggu ini</div>
            <div className="week-text">
              Peringkat <strong>#{rank ?? "—"}</strong> di Bandung · Laporanmu mencakup
              14 ruas dengan skor rata-rata <strong>54</strong>.
            </div>
            <Link className="btn btn-outline btn-sm week-action" href="/papan-peringkat">
              Buka papan peringkat
            </Link>
          </div>
        </div>
      </div>

      <Highlights />
      <RecentReports />
    </>
  );
}
