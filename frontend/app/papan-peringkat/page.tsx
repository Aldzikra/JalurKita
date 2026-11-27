"use client";

import { useDemo } from "@/components/DemoProvider";
import { EARN_RULES, LEVELS } from "@/lib/data";
import { formatNumber, levelFor } from "@/lib/format";
import { buildLeaderboard } from "@/lib/leaderboard";

export default function LeaderboardPage() {
  const { user, points } = useDemo();
  const rows = buildLeaderboard(user, points);

  return (
    <>
      <h1 className="page-title">Papan peringkat</h1>
      <p className="page-lead">
        Minggu ini di Bandung. Poin berasal dari apa yang diverifikasi AI, bukan dari
        penilaian sendiri.
      </p>

      <div className="row">
        <div className="card scroll-x table-card">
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
              {rows.map((row) => (
                <tr key={`${row.rank}-${row.name ?? "anonim"}`} className={row.isYou ? "is-you" : undefined}>
                  <td style={{ fontWeight: 700 }}>{row.rank}</td>
                  <td style={{ fontWeight: 600 }}>
                    {row.name ? `@${row.name}` : "Nama disamarkan"}
                  </td>
                  <td>{levelFor(row.points)}</td>
                  <td>{row.reports}</td>
                  <td style={{ fontWeight: 700 }}>{formatNumber(row.points)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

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
