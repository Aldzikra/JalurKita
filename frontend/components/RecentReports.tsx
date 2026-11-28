"use client";

import Link from "next/link";
import { ScoreBadge } from "@/components/ScoreBadge";
import { Reveal } from "@/components/Motion";
import { Avatar } from "@/components/Reporter";
import { KELAS_LABEL, fotoUrl, namaRuas, useApi, waktuRelatif, type Laporan } from "@/lib/api";

const STATUS = {
  queued: { label: "Dalam antrean", cls: "status-wait" },
  processing: { label: "Dianalisis AI", cls: "status-run" },
  done: { label: "Selesai", cls: "status-done" },
} as const;

export function RecentReports({ userId, judul = "Laporan terbaru" }: { userId?: string; judul?: string }) {
  const { data, error, loading } = useApi<Laporan[]>(
    `/reports?limit=8${userId ? `&user_id=${userId}` : ""}`,
    15_000,
  );

  return (
    <>
      <Reveal className="section-head">
        <h2 className="section-title">
          {judul} <span className="live-dot" aria-hidden="true" />
        </h2>
        <Link href="/unggah" className="btn btn-outline btn-sm">
          Kirim laporan
        </Link>
      </Reveal>

      {loading && (
        <div className="recent-grid carousel">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="recent-card skeleton" />
          ))}
        </div>
      )}
      {error && <p className="empty-note">{error}</p>}
      {data?.length === 0 && (
        <Reveal className="empty-card">
          Belum ada laporan. <Link href="/unggah">Jadilah pelapor pertama.</Link>
        </Reveal>
      )}

      {!!data?.length && (
        <div className="recent-grid carousel" aria-live="polite">
          {data.map((r, i) => {
            const st = STATUS[r.status];
            return (
              <Reveal as="article" key={r.id} className="recent-card lift" delay={i * 70}>
                <Link href={`/laporan/${r.id}`} className="card-link" aria-label={`Detail laporan ${namaRuas(r)}`}>
                <div className="recent-photo">
                  {r.ada_foto ? (
                    // eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API
                    <img src={fotoUrl(r.id)} alt={`Foto trotoar ${namaRuas(r)} (wajah & plat diburamkan)`} loading="lazy" />
                  ) : (
                    <div className="recent-photo-wait">
                      <span className="scene-scan" />
                      Memburamkan wajah &amp; plat…
                    </div>
                  )}
                  <span className={`status-pill ${st.cls}`}>{st.label}</span>
                  {r.atribusi && <span className="photo-credit">{r.atribusi}</span>}
                </div>
                <div className="recent-body">
                  <div className="recent-head">
                    <strong className="recent-name">{namaRuas(r)}</strong>
                    {r.accessibility_score != null ? (
                      <ScoreBadge score={Math.round(r.accessibility_score)} />
                    ) : (
                      r.status === "done" && <span className="chip chip-sm">Menunggu penilaian</span>
                    )}
                  </div>
                  <div className="recent-meta recent-reporter">
                    <Avatar src={r.reporter_avatar} name={r.reporter_name} size={22} />
                    <span>
                      {r.reporter_name ?? "Warga anonim"} · {waktuRelatif(r.created_at)}
                    </span>
                  </div>
                  {r.ai_summary && <p className="recent-summary">{r.ai_summary}</p>}
                  {r.accessibility_score != null && (
                    <div className="chip-row recent-chips">
                      {r.kelas.length ? (
                        r.kelas.map((k) => (
                          <span key={k} className="chip chip-sm">
                            {KELAS_LABEL[k] ?? k}
                          </span>
                        ))
                      ) : (
                        <span className="chip chip-sm chip-safe">Tanpa halangan</span>
                      )}
                    </div>
                  )}
                </div>
                </Link>
              </Reveal>
            );
          })}
        </div>
      )}
    </>
  );
}
