"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, type CSSProperties } from "react";
import { Reveal } from "@/components/Motion";
import { Reporter } from "@/components/Reporter";
import { ScoreBadge } from "@/components/ScoreBadge";
import { useSession } from "@/components/Session";
import { API, KELAS_LABEL, fotoUrl, getJson, namaRuas, waktuRelatif, type DetailLaporan } from "@/lib/api";
import { PROFIL_LABEL, type Profil } from "@/lib/data";
import { scoreColor } from "@/lib/format";

const STATUS: Record<string, string> = { queued: "Dalam antrean", processing: "Dianalisis AI", done: "Selesai" };
const KEPARAHAN = ["", "ringan", "sedang", "berat"];
const TANGGAL = new Intl.DateTimeFormat("id-ID", { dateStyle: "long", timeStyle: "short" });

export default function DetailLaporanPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, hydrated, refresh } = useSession();
  const [lap, setLap] = useState<DetailLaporan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [menghapus, setMenghapus] = useState(false);

  useEffect(() => {
    if (!hydrated) return;
    let aktif = true;
    const muat = () =>
      getJson<DetailLaporan>(`/reports/${id}${user ? `?viewer=${user.id}` : ""}`)
        .then((d) => {
          if (!aktif) return;
          setLap(d);
          // laporan yang masih diproses: muat ulang sampai selesai
          if (d.status !== "done") setTimeout(muat, 3000);
        })
        .catch((e) => aktif && setError(e instanceof Error ? e.message : "Gagal memuat laporan"));
    muat();
    return () => {
      aktif = false;
    };
  }, [id, user, hydrated]);

  const hapus = async () => {
    if (!user || !lap) return;
    if (!window.confirm("Hapus laporan ini? Foto, temuan, dan poinnya ikut dihapus. Tindakan ini tidak bisa dibatalkan."))
      return;
    setMenghapus(true);
    const res = await fetch(`${API}/reports/${lap.id}?user_id=${user.id}`, { method: "DELETE" });
    if (!res.ok) {
      setMenghapus(false);
      setError("Laporan gagal dihapus. Coba lagi.");
      return;
    }
    await refresh(); // poin & jumlah laporan dihitung ulang di DB
    router.push("/");
  };

  if (error && !lap) {
    return (
      <div className="empty-card">
        {error}. <Link href="/">Kembali ke beranda</Link>
      </div>
    );
  }
  if (!lap) return <div className="detail-skeleton skeleton" />;

  return (
    <>
      <Link href="/" className="back-link">
        ← Kembali
      </Link>

      <div className="row detail-layout">
        <Reveal className="card detail-photo-card">
          <div className="detail-photo">
            {lap.ada_foto ? (
              // eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API
              <img src={fotoUrl(lap.id)} alt={`Trotoar ${namaRuas(lap)} (wajah & plat diburamkan)`} />
            ) : (
              <div className="recent-photo-wait">
                <span className="scene-scan" />
                Memburamkan wajah &amp; plat…
              </div>
            )}
            {lap.atribusi && <span className="photo-credit">{lap.atribusi}</span>}
          </div>
          <p className="photo-meta">
            Wajah dan plat nomor diburamkan otomatis; foto asli tidak disimpan. Lokasi {lap.lat.toFixed(5)},{" "}
            {lap.lon.toFixed(5)} ·{" "}
            <Link href={`/peta?lat=${lap.lat}&lon=${lap.lon}`}>Lihat di peta</Link>
          </p>
        </Reveal>

        <Reveal className="card detail-side" delay={100}>
          <div className="detail-head">
            <div>
              <span className={`status-pill status-${lap.status === "done" ? "done" : "run"} detail-status`}>
                {STATUS[lap.status]}
              </span>
              <h1 className="detail-title">{namaRuas(lap)}</h1>
              <div className="recent-meta">
                {lap.kota ? `${lap.kota} · ` : ""}
                {TANGGAL.format(new Date(lap.created_at))} ({waktuRelatif(lap.created_at)})
              </div>
            </div>
            {lap.accessibility_score != null && <ScoreBadge score={Math.round(lap.accessibility_score)} large />}
          </div>

          {lap.ai_summary && <p className="ai-summary">{lap.ai_summary}</p>}

          <h2 className="detail-sub">Skor per kelompok pengguna</h2>
          {lap.skor_profil ? (
            <div className="profil-bars">
              {(Object.keys(PROFIL_LABEL) as Profil[]).map((p, i) => {
                const v = Math.round(lap.skor_profil![p]);
                return (
                  <div key={p} className="profil-bar">
                    <span>{PROFIL_LABEL[p]}</span>
                    <div className="profil-track">
                      <div
                        className="profil-fill"
                        style={{ width: `${v}%`, background: scoreColor(v), "--i": i } as CSSProperties}
                      />
                    </div>
                    <strong>{v}</strong>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="empty-note">
              Belum dinilai: model deteksi belum aktif dan pelapor tidak menandai kondisi. Laporan akan dinilai
              setelah ditinjau.
            </p>
          )}

          <h2 className="detail-sub">Temuan</h2>
          {lap.temuan.length ? (
            <ul className="temuan-list">
              {lap.temuan.map((t, i) => (
                <li key={i}>
                  <strong>{KELAS_LABEL[t.kelas] ?? t.kelas}</strong>
                  <span>
                    {KEPARAHAN[t.keparahan]} ·{" "}
                    {t.terverifikasi
                      ? "terverifikasi"
                      : t.confidence < 0.7
                        ? "ditandai pelapor"
                        : `AI ${Math.round(t.confidence * 100)}%`}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="empty-note">Tidak ada temuan.</p>
          )}

          {lap.skor_ruas.length > 0 && (
            <>
              <h2 className="detail-sub">Skor ruas ini (rata-rata 5 laporan terbaru)</h2>
              <div className="chip-row">
                {lap.skor_ruas.map((s) => (
                  <span key={s.profil} className="chip">
                    {PROFIL_LABEL[s.profil]} <ScoreBadge score={Math.round(s.skor)} />
                  </span>
                ))}
              </div>
            </>
          )}

          <Reporter
            name={lap.reporter_name}
            avatar={lap.reporter_avatar}
            badge={lap.reporter_badge}
            points={lap.reporter_points}
          />

          {lap.bisa_hapus && (
            <div className="detail-actions">
              {error && (
                <p className="err" role="alert">
                  {error}
                </p>
              )}
              <button type="button" className="btn btn-danger btn-sm" onClick={hapus} disabled={menghapus}>
                {menghapus ? "Menghapus…" : "Hapus laporan"}
              </button>
            </div>
          )}
        </Reveal>
      </div>
    </>
  );
}
