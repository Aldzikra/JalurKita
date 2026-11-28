"use client";

import Link from "next/link";
import type { CSSProperties } from "react";
import { CountUp, Reveal } from "@/components/Motion";
import { ScoreBadge } from "@/components/ScoreBadge";
import { namaRuas, useApi, type Statistik } from "@/lib/api";

const HARI = new Intl.DateTimeFormat("id-ID", { weekday: "short" });

export default function StatisticsPage() {
  const { data: st, error } = useApi<Statistik>("/stats", 30_000);
  const maks = Math.max(1, ...(st?.harian.map((d) => d.jumlah) ?? [1]));

  return (
    <>
      <h1 className="page-title">Dashboard pemerintah</h1>
      {error && <p className="empty-note">{error}</p>}

      <div className="grid-auto">
        {[
          { label: "Total laporan", value: st?.total, cls: "" },
          { label: "Laporan hari ini", value: st?.hari_ini, cls: "" },
          { label: "Rata-rata aksesibilitas", value: st?.rata_skor ?? 0, cls: "metric-danger" },
          { label: "Ruas sulit / tidak layak", value: (st?.sulit ?? 0) + (st?.tidak_layak ?? 0), cls: "metric-alert" },
        ].map((m, i) => (
          <Reveal key={m.label} className="card lift" delay={i * 80}>
            <div className="metric-label">{m.label}</div>
            <div className={`metric ${m.cls}`}>
              <CountUp value={Math.round(m.value ?? 0)} />
            </div>
          </Reveal>
        ))}
      </div>

      <div className="row stats-row">
        <Reveal className="card stats-card">
          <div className="chart-title">Laporan harian, 7 hari terakhir</div>
          <div className="bars">
            {st?.harian.map((d, i) => (
              <div key={d.tanggal}>
                <span className="bar-value">{d.jumlah}</span>
                <div
                  className={`bar-fill${i === st.harian.length - 1 ? " today" : ""}`}
                  style={
                    {
                      height: `${Math.max(4, Math.round((d.jumlah / maks) * 130))}px`,
                      "--i": i,
                    } as CSSProperties
                  }
                />
                <span className="bar-label">{HARI.format(new Date(d.tanggal))}</span>
              </div>
            ))}
          </div>
        </Reveal>

        <Reveal className="card scroll-x stats-card" delay={120}>
          <div className="chart-title">Ruas paling tidak aman · kursi roda</div>
          {st && st.terburuk.length === 0 ? (
            <p className="empty-note">
              Belum ada ruas yang diaudit. <Link href="/unggah">Kirim laporan</Link>.
            </p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Jalan</th>
                  <th>Skor</th>
                  <th>Laporan</th>
                </tr>
              </thead>
              <tbody>
                {st?.terburuk.map((r, i) => (
                  <tr key={r.segment_id} className="row-in" style={{ "--i": i } as CSSProperties}>
                    <td style={{ fontWeight: 500 }}>
                      {namaRuas(r)}
                      <span className="cell-sub">{r.kota}</span>
                    </td>
                    <td>
                      <ScoreBadge score={Math.round(r.skor)} />
                    </td>
                    <td>{r.laporan}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Reveal>
      </div>
    </>
  );
}
