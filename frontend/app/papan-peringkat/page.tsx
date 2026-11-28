"use client";

import type { CSSProperties } from "react";
import { Reveal } from "@/components/Motion";
import { Avatar } from "@/components/Reporter";
import { useSession } from "@/components/Session";
import { useApi, type Pengguna } from "@/lib/api";
import { EARN_RULES, LEVELS } from "@/lib/data";
import { formatNumber } from "@/lib/format";

export default function LeaderboardPage() {
  const { user } = useSession();
  const { data: rows, error } = useApi<Pengguna[]>("/users/leaderboard", 30_000);

  return (
    <>
      <h1 className="page-title">Papan peringkat</h1>
      <p className="page-lead">
        Pelapor di Bandung. Poin berasal dari apa yang diverifikasi AI, bukan dari penilaian
        sendiri.
      </p>

      <div className="row">
        <Reveal className="card scroll-x table-card">
          {error && <p className="empty-note">{error}</p>}
          {rows && rows.length > 0 ? (
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Pelapor</th>
                  <th>Level</th>
                  <th>Laporan</th>
                  <th>Poin</th>
                </tr>
              </thead>
              <tbody>
                {rows?.map((row, i) => (
                  <tr
                    key={row.id ?? `anonim-${i}`}
                    className={`row-in${row.id && row.id === user?.id ? " is-you" : ""}`}
                    style={{ "--i": i } as CSSProperties}
                  >
                    <td style={{ fontWeight: 700 }}>{row.peringkat}</td>
                    <td style={{ fontWeight: 600 }}>
                      <span className="leader-name">
                        <Avatar src={row.avatar_url} name={row.full_name} size={28} />
                        {row.full_name ?? "Nama disamarkan"}
                      </span>
                    </td>
                    <td>{row.badge}</td>
                    <td>{row.total_reports}</td>
                    <td style={{ fontWeight: 700 }}>{formatNumber(row.total_points)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="empty-note">
              Belum ada data pelapor. Semua poin akan muncul setelah laporan diverifikasi AI.
            </p>
          )}
        </Reveal>

        <div className="board-side">
          <div className="card board-dark">
            <div className="earn-title">Cara mendapatkan poin</div>
            <div className="earn-grid">
              {EARN_RULES.map((rule) => (
                <div key={rule.label} style={{ display: "contents" }}>
                  <span>{rule.label}</span>
                  <strong className="earn-points">{rule.points}</strong>
                </div>
              ))}
            </div>
            <div className="board-note">
              Duplikat dalam 24 jam dan foto tanpa trotoar tidak mendapat poin.
            </div>
          </div>
          <div className="card" style={{ borderRadius: 24 }}>
            <div className="earn-title">Level</div>
            <div className="level-list">
              {LEVELS.map((level) => (
                <div key={level.name}>
                  {level.name} · {formatNumber(level.min)} poin
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}