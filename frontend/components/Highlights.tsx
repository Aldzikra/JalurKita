"use client";

import Link from "next/link";
import { Reveal } from "@/components/Motion";
import { Reporter } from "@/components/Reporter";
import { ScoreBadge } from "@/components/ScoreBadge";
import { KELAS_LABEL, fotoUrl, namaRuas, useApi, waktuRelatif, type Laporan, type Statistik } from "@/lib/api";

function KartuSorotan({ lap, jenis, delay }: { lap: Laporan; jenis: "terbaik" | "terburuk"; delay: number }) {
  const baik = jenis === "terbaik";
  return (
    <Reveal as="article" className="highlight-card lift" delay={delay}>
      <Link href={`/laporan/${lap.id}`} className="card-link" aria-label={`Detail laporan ${namaRuas(lap)}`}>
      <div className={`scene ${baik ? "scene-best" : "scene-worst"}`}>
        {/* eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API */}
        <img className="scene-photo" src={fotoUrl(lap.id, true)} alt={`Trotoar ${namaRuas(lap)}`} loading="lazy" />
        <span className="scene-scan" aria-hidden="true" />
        {lap.atribusi && <span className="photo-credit">{lap.atribusi}</span>}
      </div>
      <div className="highlight-body">
        <div className="highlight-head">
          <span className={`highlight-label ${baik ? "safe-text" : "danger-text"}`}>Trotoar {jenis}</span>
          {lap.accessibility_score != null && <ScoreBadge score={Math.round(lap.accessibility_score)} large />}
        </div>
        <p className="display highlight-name">{namaRuas(lap)}</p>
        <p className="highlight-features">
          {lap.kelas.length ? lap.kelas.map((k) => KELAS_LABEL[k] ?? k).join(" · ") : "Tidak ada halangan terdeteksi"}
        </p>
        {lap.ai_summary && <p className="ai-summary">{lap.ai_summary}</p>}
        <Reporter
          name={lap.reporter_name}
          avatar={lap.reporter_avatar}
          badge={lap.reporter_badge}
          points={lap.reporter_points}
          extra={waktuRelatif(lap.created_at)}
        />
      </div>
      </Link>
    </Reveal>
  );
}

export function Highlights() {
  const { data, error, loading } = useApi<Statistik>("/stats", 30_000);
  const s = data?.sorotan;

  return (
    <>
      <Reveal>
        <h2 className="section-title">{s && !s.hari_ini ? "Sorotan terkini" : "Sorotan hari ini"}</h2>
      </Reveal>
      {loading && (
        <div className="highlight-grid carousel">
          <div className="highlight-card skeleton" />
          <div className="highlight-card skeleton" />
        </div>
      )}
      {error && <p className="empty-note">{error}</p>}
      {s && !s.terbaik && (
        <Reveal className="empty-card">
          Belum ada laporan yang selesai dianalisis. <Link href="/unggah">Kirim laporan pertama</Link>.
        </Reveal>
      )}
      {s?.terbaik && (
        <div className="highlight-grid carousel">
          <KartuSorotan lap={s.terbaik} jenis="terbaik" delay={0} />
          {s.terburuk && <KartuSorotan lap={s.terburuk} jenis="terburuk" delay={120} />}
        </div>
      )}
    </>
  );
}
