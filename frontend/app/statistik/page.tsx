"use client";

import { ScoreBadge } from "@/components/ScoreBadge";
import { useDemo } from "@/components/DemoProvider";
import { DAILY_REPORTS, ROADS, STATS } from "@/lib/data";
import { formatNumber } from "@/lib/format";

export default function StatisticsPage() {
  const { extraReports } = useDemo();

  const days = DAILY_REPORTS.map((day, index) =>
    index === DAILY_REPORTS.length - 1
      ? { ...day, value: day.value + extraReports }
      : day,
  );

  const unsafe = [
    ...ROADS.filter((road) => road.score < 50).map((road) => ({
      name: road.name,
      score: road.score,
      reports: road.reports,
    })),
    { name: "Jl. Sudirman", score: 34, reports: 55 },
  ].sort((a, b) => a.score - b.score);

  return (
    <>
      <h1 className="page-title">Dashboard pemerintah</h1>

      <div className="grid-auto">
        <div className="card">
          <div className="metric-label">Total laporan</div>
          <div className="metric">{formatNumber(STATS.totalReports + extraReports)}</div>
        </div>
        <div className="card">
          <div className="metric-label">Laporan hari ini</div>
          <div className="metric">{STATS.todayReports + extraReports}</div>
        </div>
        <div className="card">
          <div className="metric-label">Rata-rata aksesibilitas</div>
          <div className="metric metric-danger">{STATS.averageScore}</div>
        </div>
        <div className="card">
          <div className="metric-label">Lokasi berisiko tinggi</div>
          <div className="metric metric-alert">{STATS.highRisk}</div>
        </div>
      </div>

      <div className="row stats-row">
        <div className="card stats-card">
          <div className="chart-title">Laporan harian, 7 hari terakhir</div>
          <div className="bars">
            {days.map((day, index) => (
              <div key={day.day}>
                <span className="bar-value">{day.value}</span>
                <div
                  className={`bar-fill${index === days.length - 1 ? " today" : ""}`}
                  style={{ height: `${Math.round((day.value / 80) * 130)}px` }}
                />
                <span className="bar-label">{day.day}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="card scroll-x stats-card">
          <div className="chart-title">Ruas paling tidak aman</div>
          <table>
            <thead>
              <tr>
                <th>Jalan</th>
                <th>Skor</th>
                <th>Laporan</th>
              </tr>
            </thead>
            <tbody>
              {unsafe.map((road) => (
                <tr key={road.name}>
                  <td style={{ fontWeight: 500 }}>{road.name}</td>
                  <td>
                    <ScoreBadge score={road.score} />
                  </td>
                  <td>{road.reports}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
