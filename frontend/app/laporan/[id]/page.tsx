"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, type CSSProperties } from "react";
import { Dialog } from "@/components/Dialog";
import { Reveal } from "@/components/Motion";
import { Reporter } from "@/components/Reporter";
import { StatusChip, StatusStepper } from "@/components/Status";
import { useSession } from "@/components/Session";
import { API, KELAS_LABEL, fotoUrl, getJson, namaRuas, waktuRelatif, type DetailLaporan } from "@/lib/api";
import { PROFIL_LABEL, type Profil } from "@/lib/data";
import { TINGKAT, scoreColor, tingkat } from "@/lib/format";

const KEPARAHAN = ["", "Ringan", "Sedang", "Berat"];
const SUMBER = { ai: "Deteksi AI", pelapor: "Ditandai pelapor", relawan: "Terverifikasi relawan" } as const;
const TANGGAL = new Intl.DateTimeFormat("id-ID", { dateStyle: "full", timeStyle: "short" });
const SEDANG_DIPROSES = new Set(["queued", "processing"]);

function ScoreRing({ skor }: { skor: number }) {
  const t = TINGKAT[tingkat(skor)];
  const r = 52;
  const keliling = 2 * Math.PI * r;
  return (
    <div className="score-ring" role="img" aria-label={`Skor aksesibilitas ${Math.round(skor)} dari 100, ${t.label}`}>
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle cx="60" cy="60" r={r} className="score-ring-track" />
        <circle
          cx="60"
          cy="60"
          r={r}
          className="score-ring-fill"
          stroke={t.warna}
          strokeDasharray={keliling}
          style={{ "--sisa": keliling * (1 - skor / 100) } as CSSProperties}
        />
      </svg>
      <div className="score-ring-text">
        <strong>{Math.round(skor)}</strong>
        <span>/100</span>
      </div>
    </div>
  );
}

/** Foto teranonimisasi + kotak deteksi AI (label pelapor tidak punya kotak, jadi tidak digambar). */
function FotoAnalisis({ lap }: { lap: DetailLaporan }) {
  const [ukuran, setUkuran] = useState<[number, number] | null>(null);
  const kotak = lap.temuan.filter((t) => t.sumber === "ai");
  if (!lap.ada_foto) {
    return (
      <div className="analysis-photo analysis-photo-wait">
        <span className="scan-line" aria-hidden="true" />
        <strong>{lap.status === "queued" ? "Menunggu giliran analisis…" : "AI sedang menganalisis foto…"}</strong>
        <small>Wajah & plat diburamkan dulu sebelum foto disimpan</small>
      </div>
    );
  }
  return (
    <div className="analysis-photo">
      {/* eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API */}
      <img
        src={fotoUrl(lap.id)}
        alt={`Trotoar ${namaRuas(lap)}, wajah dan plat diburamkan`}
        onLoad={(e) => setUkuran([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])}
      />
      {ukuran &&
        kotak.map((t, i) => {
          const [x1, y1, x2, y2] = t.bbox;
          const [w, h] = ukuran;
          return (
            <div
              key={i}
              className="bbox bbox-ai bbox-in"
              style={
                {
                  left: `${(x1 / w) * 100}%`,
                  top: `${(y1 / h) * 100}%`,
                  width: `${((x2 - x1) / w) * 100}%`,
                  height: `${((y2 - y1) / h) * 100}%`,
                  "--i": i,
                } as CSSProperties
              }
            >
              <span className={y1 / h > 0.08 ? "top" : "bottom"}>
                {KELAS_LABEL[t.kelas] ?? t.kelas} {Math.round(t.confidence * 100)}%
              </span>
            </div>
          );
        })}
      {lap.atribusi && <span className="photo-credit">{lap.atribusi}</span>}
    </div>
  );
}

export default function HasilAnalisisPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, hydrated, refresh } = useSession();
  const [lap, setLap] = useState<DetailLaporan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [baru, setBaru] = useState(false);
  const [tanyaHapus, setTanyaHapus] = useState(false);
  const [menghapus, setMenghapus] = useState(false);

  useEffect(() => setBaru(new URLSearchParams(window.location.search).has("baru")), []);

  useEffect(() => {
    if (!hydrated) return;
    let aktif = true;
    let t: ReturnType<typeof setTimeout>;
    const muat = () =>
      getJson<DetailLaporan>(`/reports/${id}${user ? `?viewer=${user.id}` : ""}`)
        .then((d) => {
          if (!aktif) return;
          setLap(d);
          if (SEDANG_DIPROSES.has(d.status)) t = setTimeout(muat, 2000); // ikuti status sampai selesai
          else if (baru && user) refresh(); // poin baru dihitung worker
        })
        .catch((e) => aktif && setError(e instanceof Error ? e.message : "Gagal memuat laporan"));
    muat();
    return () => {
      aktif = false;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, user?.id, hydrated]);

  const hapus = async () => {
    if (!user || !lap) return;
    setMenghapus(true);
    const res = await fetch(`${API}/reports/${lap.id}?user_id=${user.id}`, { method: "DELETE" });
    if (!res.ok) {
      setMenghapus(false);
      setTanyaHapus(false);
      setError("Laporan gagal dihapus. Coba lagi.");
      return;
    }
    await refresh();
    router.push("/profil");
  };

  if (error && !lap) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon" aria-hidden="true">
          ?
        </div>
        <h1>Laporan tidak ditemukan</h1>
        <p>Laporan ini mungkin sudah dihapus pemiliknya.</p>
        <Link className="btn btn-dark" href="/">
          Kembali ke beranda
        </Link>
      </div>
    );
  }

  if (!lap) {
    return (
      <div className="analysis" aria-busy="true">
        <div className="analysis-photo skeleton" />
        <div className="analysis-side">
          <div className="card skeleton" style={{ height: 180 }} />
          <div className="card skeleton" style={{ height: 240 }} />
        </div>
      </div>
    );
  }

  const diproses = SEDANG_DIPROSES.has(lap.status);
  const perluVerifikasi = lap.status === "verifikasi" || lap.temuan.some((t) => t.sumber === "pelapor");

  return (
    <>
      <div className="analysis-top">
        <button type="button" className="btn btn-text" onClick={() => (history.length > 1 ? router.back() : router.push("/"))}>
          ← Kembali
        </button>
        <StatusChip status={lap.status} />
      </div>

      {baru && (
        <div className={`banner ${diproses ? "banner-info" : "banner-ok"}`} role="status">
          {diproses
            ? "Laporan terkirim. AI sedang menganalisis, halaman ini diperbarui otomatis."
            : "Analisis selesai. Terima kasih sudah melapor!"}
        </div>
      )}

      <div className="analysis">
        <Reveal className="analysis-media">
          <FotoAnalisis lap={lap} />
          <p className="photo-meta">Wajah dan plat nomor diburamkan otomatis; foto asli tidak pernah disimpan.</p>
        </Reveal>

        <div className="analysis-side">
          {/* Skor & penilaian */}
          <Reveal className="card analysis-score">
            {lap.accessibility_score != null && lap.penilaian ? (
              <>
                <ScoreRing skor={lap.accessibility_score} />
                <div className="analysis-verdict">
                  <span className="label-sm">Accessibility score</span>
                  <span
                    className="verdict-chip"
                    style={{ background: TINGKAT[lap.penilaian].warna, color: TINGKAT[lap.penilaian].teks }}
                  >
                    {TINGKAT[lap.penilaian].label}
                  </span>
                  {lap.alasan && <p className="analysis-reason">{lap.alasan.replace(/^[^:]+:\s*/, "")}</p>}
                </div>
              </>
            ) : (
              <div className="analysis-pending">
                <div className="score-ring score-ring-empty" aria-hidden="true">
                  <span>{diproses ? "…" : "–"}</span>
                </div>
                <div className="analysis-verdict">
                  <span className="label-sm">Accessibility score</span>
                  <strong>{diproses ? "Sedang dihitung" : "Menunggu penilaian"}</strong>
                  <p className="analysis-reason">
                    {diproses
                      ? "Skor muncul setelah AI selesai menganalisis foto."
                      : "Model deteksi belum aktif dan pelapor tidak menandai kondisi. Relawan akan menilai laporan ini."}
                  </p>
                </div>
              </div>
            )}
          </Reveal>

          <Reveal className="card" delay={60}>
            <h2 className="card-title">Status</h2>
            <StatusStepper status={lap.status} perluVerifikasi={perluVerifikasi} />
          </Reveal>

          <Reveal className="card" delay={120}>
            <h2 className="card-title">Ringkasan AI</h2>
            <p className="body-md">{lap.ai_summary ?? (diproses ? "Menunggu hasil analisis…" : "Tidak ada ringkasan.")}</p>
          </Reveal>

          <Reveal className="card" delay={180}>
            <h2 className="card-title">Temuan AI</h2>
            {lap.temuan.length ? (
              <ul className="finding-list">
                {lap.temuan.map((t, i) => (
                  <li key={i}>
                    <div>
                      <strong>{KELAS_LABEL[t.kelas] ?? t.kelas}</strong>
                      <small>
                        {SUMBER[t.sumber]}
                        {t.sumber === "ai" && ` · keyakinan ${Math.round(t.confidence * 100)}%`}
                      </small>
                    </div>
                    <span className={`severity sev-${t.keparahan}`}>{KEPARAHAN[t.keparahan]}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="empty-note">{diproses ? "Menunggu hasil deteksi…" : "Tidak ada halangan terdeteksi."}</p>
            )}
          </Reveal>

          <Reveal className="card analysis-facts" delay={240}>
            <div>
              <span className="label-sm">Estimasi lebar trotoar</span>
              <strong>
                {lap.lebar_bebas_m != null && !lap.lebar_estimasi
                  ? `${lap.lebar_bebas_m.toLocaleString("id-ID", { maximumFractionDigits: 1 })} m`
                  : "Belum terukur"}
              </strong>
              <small>
                {lap.lebar_bebas_m != null && !lap.lebar_estimasi
                  ? "Diukur dari ubin guiding block (30 cm)"
                  : "Butuh ubin guiding block di foto sebagai acuan skala"}
              </small>
            </div>
            <div>
              <span className="label-sm">Lokasi</span>
              <strong>{namaRuas(lap)}</strong>
              <small>
                {lap.kota ? `${lap.kota} · ` : ""}
                {lap.lat.toFixed(5)}, {lap.lon.toFixed(5)}
              </small>
            </div>
            <div>
              <span className="label-sm">Waktu laporan</span>
              <strong>{waktuRelatif(lap.created_at)}</strong>
              <small>{TANGGAL.format(new Date(lap.created_at))}</small>
            </div>
            {lap.konfirmasi > 0 && (
              <div>
                <span className="label-sm">Konfirmasi warga</span>
                <strong>{lap.konfirmasi} laporan serupa</strong>
                <small>Memperkuat validasi laporan ini</small>
              </div>
            )}
          </Reveal>

          {lap.skor_profil && (
            <Reveal className="card" delay={300}>
              <h2 className="card-title">Skor per kelompok pengguna</h2>
              <div className="profil-bars">
                {(Object.keys(PROFIL_LABEL) as Profil[]).map((p, i) => {
                  const v = Math.round(lap.skor_profil![p]);
                  return (
                    <div key={p} className="profil-bar">
                      <span>{PROFIL_LABEL[p]}</span>
                      <div className="profil-track">
                        <div className="profil-fill" style={{ width: `${v}%`, background: scoreColor(v), "--i": i } as CSSProperties} />
                      </div>
                      <strong>{v}</strong>
                    </div>
                  );
                })}
              </div>
            </Reveal>
          )}

          <Reveal className="card analysis-footer" delay={360}>
            <Reporter
              name={lap.reporter_name}
              avatar={lap.reporter_avatar}
              badge={lap.reporter_badge}
              points={lap.reporter_points}
            />
            <div className="analysis-actions">
              <Link className="btn btn-tonal" href={`/peta?lat=${lap.lat}&lon=${lap.lon}`}>
                Lihat di peta
              </Link>
              <Link className="btn btn-outline" href="/unggah">
                Laporkan trotoar lain
              </Link>
              {lap.bisa_hapus && (
                <button type="button" className="btn btn-danger" onClick={() => setTanyaHapus(true)}>
                  Hapus laporan
                </button>
              )}
            </div>
            {error && (
              <p className="err" role="alert">
                {error}
              </p>
            )}
          </Reveal>
        </div>
      </div>

      <Dialog
        open={tanyaHapus}
        onClose={() => setTanyaHapus(false)}
        title="Hapus laporan ini?"
        icon="🗑"
        actions={
          <>
            <button type="button" className="btn btn-text" onClick={() => setTanyaHapus(false)}>
              Batal
            </button>
            <button type="button" className="btn btn-danger" onClick={hapus} disabled={menghapus}>
              {menghapus ? "Menghapus…" : "Hapus"}
            </button>
          </>
        }
      >
        Foto, temuan, dan poin dari laporan ini ikut dihapus, lalu skor ruasnya dihitung ulang. Tindakan ini tidak
        bisa dibatalkan.
      </Dialog>
    </>
  );
}
