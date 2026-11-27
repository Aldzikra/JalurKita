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
  type DetailRuas,
  type HasilJob,
} from "@/lib/api";
import { PROFIL_LABEL } from "@/lib/data";
import { formatNumber } from "@/lib/format";

type Step = 0 | 1 | 2;
type Lokasi = { lat: string; lon: string; info: string };

const STEP_LABELS = ["1 Ambil foto", "2 Kirim & analisis AI", "3 Hasil"];
const MAX_BYTES = 10 * 1024 * 1024;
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
  const [ruas, setRuas] = useState<DetailRuas | null>(null);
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
      const { job_id } = await getJson<{ job_id: string }>("/reports", { method: "POST", body: form });
      // ponytail: polling 1 detik; ganti SSE/WebSocket bila antrean ramai
      for (let i = 0; i < 90 && !batal.current; i++) {
        const job = await getJson<{ status: string; hasil: HasilJob | null }>(`/jobs/${job_id}`);
        if (job.status === "SUCCESS" && job.hasil) {
          setHasil(job.hasil);
          if (job.hasil.segment_id) setRuas(await getJson<DetailRuas>(`/segments/${job.hasil.segment_id}/score`));
          await refresh(); // poin & lencana dihitung worker di DB
          setStep(2);
          return;
        }
        if (job.status === "FAILURE") throw new Error("AI gagal memproses foto ini. Coba foto lain.");
        await new Promise((r) => setTimeout(r, 1000));
      }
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
    setRuas(null);
    setError(null);
  };

  const skorUtama = ruas?.skor.find((s) => s.profil === "kursi_roda");
  const [tinggi, lebar] = hasil?.ukuran ?? [1, 1];

  return (
    <>
      <h1 className="page-title">Unggah laporan</h1>
      <p className="page-lead">
        Tanpa penilaian manual. Tanpa kategori. Tanpa kuesioner. AI yang menilai.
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
            </div>
          ) : (
            <p className="photo-meta">
              GPS: {lokasi.lat}, {lokasi.lon}
              {hasil && ` · ${namaRuas({ nama: ruas?.nama ?? null, segment_id: hasil.segment_id })}`}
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
              {skorUtama ? (
                <>
                  <div className="score-big">
                    <strong>{Math.round(skorUtama.skor)}</strong>
                    <span>/100</span>
                  </div>
                  <div style={{ fontWeight: 600 }}>Skor ruas untuk kursi roda</div>
                </>
              ) : (
                <div className="placeholder-title">
                  {hasil.segment_id ? "Skor ruas sedang dihitung" : "Lokasi di luar ruas terpetakan (> 15 m)"}
                </div>
              )}
              <div className="result-summary">
                {hasil.deteksi.length
                  ? `${hasil.deteksi.length} objek terdeteksi. `
                  : "Tidak ada halangan terdeteksi. "}
                Perkiraan lebar bebas: <strong>{hasil.lebar_bebas_m.toLocaleString("id-ID")} m</strong>
                {hasil.estimasi && " (perkiraan kasar, tanpa ubin acuan)"}.
              </div>
              {ruas && ruas.skor.length > 0 && (
                <div className="chip-row">
                  {ruas.skor.map((s) => (
                    <span key={s.profil} className={`chip ${s.kategori === "hijau" ? "chip-safe" : ""}`}>
                      {PROFIL_LABEL[s.profil]} <ScoreBadge score={Math.round(s.skor)} />
                    </span>
                  ))}
                </div>
              )}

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
