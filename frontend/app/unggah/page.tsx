"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ChangeEvent, type CSSProperties } from "react";
import { useSession } from "@/components/Session";
import { ScoreBadge } from "@/components/ScoreBadge";
import {
  KELAS_LABEL,
  fotoUrl,
  getJson,
  namaRuas,
  type DetailLaporan,
  type HasilJob,
} from "@/lib/api";
import { PROFIL_LABEL, type Profil } from "@/lib/data";
import { formatNumber } from "@/lib/format";

type Step = 0 | 1 | 2;
type Lokasi = { lat: string; lon: string; info: string };

const STEP_LABELS = ["1 Ambil foto", "2 Kirim & analisis AI", "3 Hasil"];
const MAX_BYTES = 10 * 1024 * 1024;
// sama dengan KONDISI_PELAPOR di backend
const KONDISI = ["motor_parkir", "pkl", "lubang_rusak", "lebar_sempit", "sampah", "konstruksi", "guiding_block", "curb_ramp"];
const TONE: Record<string, "safe" | "warn" | "danger"> = {
  guiding_block: "safe",
  motor_parkir: "warn",
  pkl: "warn",
  lubang_rusak: "danger",
};

export default function UploadPage() {
  const { user, refresh } = useSession();
  const [step, setStep] = useState<Step>(0);
  const [file, setFile] = useState<File | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [rasio, setRasio] = useState(4 / 3);
  const [lokasi, setLokasi] = useState<Lokasi>({ lat: "", lon: "", info: "Mencari lokasi…" });
  const [error, setError] = useState<string | null>(null);
  const [hasil, setHasil] = useState<HasilJob | null>(null);
  const [detail, setDetail] = useState<DetailLaporan | null>(null);
  const [namaJalan, setNamaJalan] = useState("");
  const [kondisi, setKondisi] = useState<string[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const batal = useRef(false);
  const poinAwal = useRef(0);

  const cariLokasi = () => {
    if (!navigator.geolocation) {
      setLokasi((l) => ({ ...l, info: "Perangkat tidak mendukung GPS; isi koordinat manual." }));
      return;
    }
    setLokasi((l) => ({ ...l, info: "Mencari lokasi…" }));
    navigator.geolocation.getCurrentPosition(
      (p) =>
        setLokasi({
          lat: p.coords.latitude.toFixed(6),
          lon: p.coords.longitude.toFixed(6),
          info: `GPS perangkat · akurasi ±${Math.round(p.coords.accuracy)} m`,
        }),
      () => setLokasi((l) => ({ ...l, info: "Izin lokasi ditolak; isi koordinat manual." })),
      { enableHighAccuracy: true, timeout: 10_000 },
    );
  };

  useEffect(() => {
    batal.current = false; // StrictMode (dev) menjalankan mount → cleanup → mount; tanpa ini polling langsung berhenti
    cariLokasi();
    return () => {
      batal.current = true;
    };
  }, []);

  useEffect(() => {
    return () => {
      if (photoUrl) URL.revokeObjectURL(photoUrl);
    };
  }, [photoUrl]);

  const handleFile = (event: ChangeEvent<HTMLInputElement>) => {
    const f = event.target.files?.[0];
    event.target.value = "";
    if (!f) return;
    if (!["image/jpeg", "image/png"].includes(f.type)) return setError("Foto harus JPEG atau PNG.");
    if (f.size > MAX_BYTES) return setError("Ukuran foto maksimal 10 MB.");
    setError(null);
    const url = URL.createObjectURL(f);
    const img = new Image();
    img.onload = () => setRasio(img.naturalWidth / img.naturalHeight);
    img.src = url;
    setFile(f);
    setPhotoUrl(url);
  };

  const kirim = async () => {
    if (!file) return;
    const lat = Number(lokasi.lat);
    const lon = Number(lokasi.lon);
    if (!lokasi.lat || !lokasi.lon || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
      setError("Lokasi belum valid. Izinkan GPS atau isi lintang dan bujur.");
      return;
    }
    setError(null);
    setStep(1);
    poinAwal.current = user?.total_points ?? 0;
    try {
      const form = new FormData();
      form.append("foto", file);
      form.append("lat", String(lat));
      form.append("lon", String(lon));
      if (user) form.append("user_id", user.id);
      if (namaJalan.trim()) form.append("road_name", namaJalan.trim());
      kondisi.forEach((k) => form.append("kondisi", k));
      const { job_id } = await getJson<{ job_id: string }>("/reports", { method: "POST", body: form });
      // ponytail: polling 1 detik; ganti SSE/WebSocket bila antrean ramai
      for (let i = 0; i < 90 && !batal.current; i++) {
        const job = await getJson<{ status: string; hasil: HasilJob | null }>(`/jobs/${job_id}`);
        if (job.status === "SUCCESS" && job.hasil) {
          setHasil(job.hasil);
          setDetail(await getJson<DetailLaporan>(`/reports/${job.hasil.report_id}`));
          await refresh(); // poin & lencana dihitung worker di DB
          setStep(2);
          return;
        }
        if (job.status === "FAILURE") throw new Error("AI gagal memproses foto ini. Coba foto lain.");
        await new Promise((r) => setTimeout(r, 1000));
      }
      if (batal.current) return; // halaman ditinggalkan, bukan error
      throw new Error("Analisis terlalu lama. Laporan tetap tersimpan; cek lagi nanti di beranda.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal mengirim laporan.");
      setStep(0);
    }
  };

  const reset = () => {
    setStep(0);
    setFile(null);
    setPhotoUrl(null);
    setHasil(null);
    setDetail(null);
    setNamaJalan("");
    setKondisi([]);
    setError(null);
  };

  const [tinggi, lebar] = hasil?.ukuran ?? [1, 1];

  return (
    <>
      <h1 className="page-title">Unggah laporan</h1>
      <p className="page-lead">
        Foto, lokasi, dan nama jalan sudah cukup. AI menilai fotonya; kamu boleh menandai kondisi yang
        terlihat agar penilaian lebih akurat (ditinjau relawan).
      </p>

      <ol className="steps">
        {STEP_LABELS.map((label, index) => (
          <li key={label} className={index <= step ? "on" : undefined}>
            {label}
          </li>
        ))}
      </ol>

      <div className="row upload-row">
        <div className="card photo-card">
          <div
            className={`photo${photoUrl ? " has-photo" : ""}`}
            style={photoUrl ? ({ backgroundImage: `url(${photoUrl})`, "--r": rasio } as CSSProperties) : undefined}
          >
            {!photoUrl && (
              <>
                <div className="photo-bg" />
                <div className="photo-walk" />
                <div className="photo-path" />
              </>
            )}

            {step === 0 && (
              <div className={`overlay${photoUrl ? " overlay-soft" : ""}`}>
                <button type="button" className="btn btn-yellow" onClick={() => fileInputRef.current?.click()}>
                  {photoUrl ? "Ganti foto" : "Ambil foto"}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png"
                  capture="environment"
                  className="file-input"
                  onChange={handleFile}
                  tabIndex={-1}
                  aria-hidden="true"
                />
              </div>
            )}

            {step === 1 && (
              <div className="overlay" aria-live="polite">
                <span className="scan-line" aria-hidden="true" />
                <div className="overlay-title">AI sedang menganalisis…</div>
                <div className="overlay-note">
                  Blur wajah &amp; plat → segmentasi trotoar → deteksi halangan → skor
                </div>
              </div>
            )}

            {step === 2 &&
              hasil?.deteksi.map((d, i) => {
                const tone = TONE[d.kelas] ?? "warn";
                const [x1, y1, x2, y2] = d.bbox;
                return (
                  <div
                    key={i}
                    className={`bbox bbox-${tone} bbox-in`}
                    style={
                      {
                        left: `${(x1 / lebar) * 100}%`,
                        top: `${(y1 / tinggi) * 100}%`,
                        width: `${((x2 - x1) / lebar) * 100}%`,
                        height: `${((y2 - y1) / tinggi) * 100}%`,
                        "--i": i,
                      } as CSSProperties
                    }
                  >
                    <span className={`${y1 / tinggi > 0.1 ? "top" : "bottom"} label-${tone}`}>
                      {KELAS_LABEL[d.kelas] ?? d.kelas} {d.confidence.toFixed(2)}
                    </span>
                  </div>
                );
              })}
          </div>

          {step === 0 ? (
            <div className="loc-fields">
              <label>
                Lintang
                <input inputMode="decimal" value={lokasi.lat} onChange={(e) => setLokasi({ ...lokasi, lat: e.target.value })} />
              </label>
              <label>
                Bujur
                <input inputMode="decimal" value={lokasi.lon} onChange={(e) => setLokasi({ ...lokasi, lon: e.target.value })} />
              </label>
              <button type="button" className="btn btn-outline btn-sm" onClick={cariLokasi}>
                Pakai lokasi saya
              </button>
              <p className="photo-meta">{lokasi.info}</p>
              <label className="loc-wide">
                Nama jalan
                <input
                  value={namaJalan}
                  maxLength={120}
                  placeholder="Contoh: Jln. Dago"
                  onChange={(e) => setNamaJalan(e.target.value)}
                />
              </label>
              <fieldset className="kondisi-set">
                <legend>Kondisi yang terlihat (opsional)</legend>
                {KONDISI.map((k) => {
                  const on = kondisi.includes(k);
                  return (
                    <button
                      key={k}
                      type="button"
                      className={`chip kondisi-chip${on ? " on" : ""}`}
                      aria-pressed={on}
                      onClick={() => setKondisi(on ? kondisi.filter((x) => x !== k) : [...kondisi, k])}
                    >
                      {KELAS_LABEL[k]}
                    </button>
                  );
                })}
              </fieldset>
            </div>
          ) : (
            <p className="photo-meta">
              GPS: {lokasi.lat}, {lokasi.lon}
              {detail && ` · ${namaRuas(detail)}`}
            </p>
          )}
          {error && (
            <p className="err" role="alert">
              {error}
            </p>
          )}
        </div>

        <div className="card result-card">
          {step === 2 && hasil ? (
            <div className="result-in">
              {detail?.accessibility_score != null ? (
                <>
                  <div className="score-big">
                    <strong>{Math.round(detail.accessibility_score)}</strong>
                    <span>/100</span>
                  </div>
                  <div style={{ fontWeight: 600 }}>Skor aksesibilitas (profil yang paling dirugikan)</div>
                </>
              ) : (
                <div className="placeholder-title">Menunggu penilaian</div>
              )}
              {detail?.ai_summary && <div className="result-summary">{detail.ai_summary}</div>}
              {detail?.skor_profil && (
                <div className="chip-row">
                  {(Object.keys(PROFIL_LABEL) as Profil[]).map((p) => (
                    <span key={p} className="chip">
                      {PROFIL_LABEL[p]} <ScoreBadge score={Math.round(detail.skor_profil![p])} />
                    </span>
                  ))}
                </div>
              )}
              <Link className="btn btn-dark btn-sm" href={`/laporan/${hasil.report_id}`}>
                Lihat detail laporan
              </Link>

              <div className="success-banner">Terkirim. Peta dan dashboard telah diperbarui.</div>
              <div className="blur-proof">
                {/* eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API */}
                <img src={fotoUrl(hasil.report_id)} alt="Versi tersimpan: wajah dan plat diburamkan" />
                <span>Yang tersimpan di server hanya versi buram ini. Foto asli sudah dihapus.</span>
              </div>

              {user ? (
                <div className="points-box">
                  <div className="points-value">+{formatNumber(user.total_points - poinAwal.current)} poin</div>
                  <div className="points-total">
                    Total: <strong>{formatNumber(user.total_points)} poin</strong> · {user.badge}
                  </div>
                </div>
              ) : (
                <div className="anon-box">
                  Terkirim sebagai warga anonim. Masuk untuk mengumpulkan poin.
                  <div className="anon-action">
                    <Link className="btn btn-yellow" href="/masuk">
                      Masuk untuk dapat poin
                    </Link>
                  </div>
                </div>
              )}

              <button type="button" className="btn btn-outline btn-sm" onClick={reset}>
                Laporkan trotoar lain
              </button>
            </div>
          ) : (
            <>
              <div className="placeholder-title">{step === 1 ? "Menganalisis…" : "Hasil akan muncul di sini"}</div>
              <p className="placeholder-text">
                Skor 0–100, objek terdeteksi beserta kotak pembatas, perkiraan lebar bebas, dan kecocokan untuk
                tiap kelompok pengguna.
              </p>
              {step === 0 && (
                <button type="button" className="btn btn-dark" disabled={!file} onClick={kirim}>
                  Kirim &amp; analisis
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}
