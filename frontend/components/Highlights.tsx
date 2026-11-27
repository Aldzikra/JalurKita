"use client";

import Link from "next/link";
import { ScoreBadge } from "@/components/ScoreBadge";
import { Reveal } from "@/components/Motion";
import { KELAS_LABEL, fotoUrl, namaRuas, useApi, waktuRelatif, type RuasSorotan, type Statistik } from "@/lib/api";

const AvatarAnonim = () => (
  <span className="avatar avatar-muted" aria-hidden="true">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4A4A4A" strokeWidth="2">
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
    </svg>
  </span>
);

function KartuSorotan({ ruas, jenis, delay }: { ruas: RuasSorotan; jenis: "terbaik" | "terburuk"; delay: number }) {
  const baik = jenis === "terbaik";
  const kelas = (ruas.kelas ?? []).filter((k) => k !== "guiding_block" || !baik);
  return (
    <Reveal as="article" className="highlight-card lift" delay={delay}>
      <div className={`scene ${baik ? "scene-best" : "scene-worst"}`} aria-hidden="true">
        {ruas.report_id ? (
          // eslint-disable-next-line @next/next/no-img-element -- foto dari API, ukuran bebas
          <img className="scene-photo" src={fotoUrl(ruas.report_id)} alt="" loading="lazy" />
        ) : (
          <>
            <div className={`walk ${baik ? "walk-best" : "walk-worst"}`} />
            {baik ? (
              <div className="scene-path" />
            ) : (
              <>
                <div className="bbox bbox-danger bbox-worst-1" />
                <div className="bbox bbox-danger bbox-worst-2" />
              </>
            )}
          </>
        )}
        <span className="scene-scan" />
      </div>
      <div className="highlight-body">
        <div className="highlight-head">
          <span className={`highlight-label ${baik ? "safe-text" : "danger-text"}`}>
            Trotoar {jenis}
          </span>
          <ScoreBadge score={Math.round(ruas.skor)} large />
        </div>
        <Link href="/peta" className="display highlight-name">
          {namaRuas(ruas)}
        </Link>
        <p className="highlight-features">
          {kelas.length
            ? kelas.map((k) => KELAS_LABEL[k] ?? k).join(" · ")
            : "Tidak ada halangan terdeteksi"}
        </p>
        <div className="reporter">
          <AvatarAnonim />
          <span>
            Dilaporkan oleh <strong>warga anonim</strong> · {ruas.kota} · {waktuRelatif(ruas.dihitung_pada)}
          </span>
        </div>
      </div>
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
          Belum ada ruas yang diaudit. <Link href="/unggah">Kirim laporan pertama</Link> untuk mengisi sorotan.
        </Reveal>
      )}
      {s?.terbaik && (
        <div className="highlight-grid carousel">
          <KartuSorotan ruas={s.terbaik} jenis="terbaik" delay={0} />
          {s.terburuk && <KartuSorotan ruas={s.terburuk} jenis="terburuk" delay={120} />}
        </div>
      )}
    </>
  );
}
