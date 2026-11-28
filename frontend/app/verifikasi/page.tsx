"use client";

import Link from "next/link";
import { Reveal } from "@/components/Motion";
import { ScoreBadge } from "@/components/ScoreBadge";
import { WajibMasuk } from "@/components/WajibMasuk";
import { KELAS_LABEL, fotoUrl, namaRuas, useApi, waktuRelatif, type Laporan } from "@/lib/api";

function Antrean() {
  const { data, error } = useApi<Laporan[]>("/verifikasi", 20_000);
  return (
    <>
      <h1 className="page-title">Antrean verifikasi</h1>
      <p className="page-lead">
        Laporan dengan keyakinan AI rendah atau kondisi yang ditandai pelapor. Buka laporan, periksa fotonya, lalu
        setujui (dengan kondisi yang benar) atau tolak.
      </p>
      {error && <p className="err">{error}</p>}
      {data?.length === 0 && (
        <div className="empty-state compact">
          <p>Antrean kosong. Semua laporan sudah diverifikasi.</p>
        </div>
      )}
      <div className="history-list">
        {!data && [0, 1, 2].map((i) => <div key={i} className="history-item skeleton" style={{ height: 76 }} />)}
        {data?.map((l, i) => (
          <Reveal key={l.id} delay={i * 40}>
            <Link href={`/laporan/${l.id}`} className="history-item">
              <span className="history-thumb">
                {l.ada_foto && (
                  // eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API
                  <img src={fotoUrl(l.id)} alt="" loading="lazy" />
                )}
              </span>
              <span className="history-main">
                <strong>{namaRuas(l)}</strong>
                <small>
                  {waktuRelatif(l.created_at)} ·{" "}
                  {l.kelas.length ? l.kelas.map((k) => KELAS_LABEL[k] ?? k).join(", ") : "belum ada kondisi"}
                </small>
              </span>
              <span className="history-meta">
                {l.accessibility_score != null ? (
                  <ScoreBadge score={Math.round(l.accessibility_score)} />
                ) : (
                  <span className="chip chip-sm">Belum dinilai</span>
                )}
                <span className="btn btn-tonal btn-sm">Tinjau</span>
              </span>
            </Link>
          </Reveal>
        ))}
      </div>
    </>
  );
}

export default function VerifikasiPage() {
  return (
    <WajibMasuk peran={["volunteer", "admin", "super_admin"]}>
      <Antrean />
    </WajibMasuk>
  );
}
