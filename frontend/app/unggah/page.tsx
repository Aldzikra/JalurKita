"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { useDemo } from "@/components/DemoProvider";
import { DEMO_FINDINGS, DEMO_RESULT } from "@/lib/data";
import { formatNumber, levelFor } from "@/lib/format";

type Step = 0 | 1 | 2 | 3;

const STEP_LABELS = ["1 Ambil foto", "2 AI menganalisis", "3 Hasil", "4 Kirim"];

const BORDER_CLASS = {
  safe: "bbox-safe",
  warn: "bbox-warn",
  danger: "bbox-danger",
} as const;

const LABEL_CLASS = {
  safe: "label-safe",
  warn: "label-warn",
  danger: "label-danger",
} as const;

export default function UploadPage() {
  const { user, points, submitReport } = useDemo();
  const [step, setStep] = useState<Step>(0);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const analysisTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (photoUrl) URL.revokeObjectURL(photoUrl);
    };
  }, [photoUrl]);

  useEffect(() => {
    return () => {
      if (analysisTimer.current) clearTimeout(analysisTimer.current);
      if (toastTimer.current) clearTimeout(toastTimer.current);
    };
  }, []);

  const showToast = (message: string) => {
    setToast(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 2200);
  };

  const startAnalysis = () => {
    if (analysisTimer.current) clearTimeout(analysisTimer.current);
    setStep(1);
    analysisTimer.current = setTimeout(() => {
      setStep(2);
      analysisTimer.current = null;
    }, 1600);
  };

  const handleFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setPhotoUrl(URL.createObjectURL(file));
    startAnalysis();
    event.target.value = "";
  };

  const useDemoPhoto = () => {
    setPhotoUrl(null);
    startAnalysis();
  };

  const handleSubmit = () => {
    submitReport();
    setStep(3);
    showToast(user ? "+25 poin diperoleh" : "Laporan terkirim");
  };

  const reset = () => {
    if (analysisTimer.current) {
      clearTimeout(analysisTimer.current);
      analysisTimer.current = null;
    }
    setStep(0);
    setPhotoUrl(null);
  };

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
            className="photo"
            style={
              photoUrl
                ? {
                    backgroundImage: `url(${photoUrl})`,
                    backgroundSize: "cover",
                    backgroundPosition: "center",
                  }
                : undefined
            }
          >
            {!photoUrl && (
              <>
                <div className="photo-bg" />
                <div className="photo-walk" />
                <div className="photo-path" />
              </>
            )}

            {step === 0 && (
              <div className="overlay">
                <button
                  type="button"
                  className="btn btn-yellow"
                  onClick={() => fileInputRef.current?.click()}
                >
                  Ambil foto
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  capture="environment"
                  className="file-input"
                  onChange={handleFile}
                  tabIndex={-1}
                  aria-hidden="true"
                />
                <button type="button" className="btn btn-outline btn-sm" onClick={useDemoPhoto}>
                  Pakai foto demo
                </button>
              </div>
            )}

            {step === 1 && (
              <div className="overlay" aria-live="polite">
                <div className="overlay-title">AI sedang menganalisis…</div>
                <div className="overlay-note">
                  Blur wajah &amp; plat → segmentasi trotoar → deteksi halangan → skor
                </div>
              </div>
            )}

            {step >= 2 &&
              DEMO_FINDINGS.map((finding) => (
                <div
                  key={finding.label}
                  className={`bbox ${BORDER_CLASS[finding.tone]}`}
                  style={finding.box}
                >
                  <span
                    className={`${finding.labelPosition === "top" ? "top" : "bottom"} ${
                      LABEL_CLASS[finding.tone]
                    }`}
                  >
                    {finding.label} {finding.confidence.toFixed(2)}
                  </span>
                </div>
              ))}
          </div>
          <p className="photo-meta">
            GPS: -6.9175, 107.6191 · Jl. Asia Afrika, Bandung (contoh)
          </p>
        </div>

        <div className="card result-card">
          {step >= 2 ? (
            <>
              <div className="score-big">
                <strong>{DEMO_RESULT.score}</strong>
                <span>/100</span>
              </div>
              <div style={{ fontWeight: 600 }}>Skor aksesibilitas</div>
              <div className="result-summary">
                {DEMO_RESULT.summary} <strong>{DEMO_RESULT.width}</strong>.
              </div>
              <div className="chip-row">
                <span className="chip chip-safe">Cocok untuk pejalan kaki</span>
                <span className="chip chip-safe">Cocok untuk pengguna kursi roda</span>
              </div>

              {step === 2 ? (
                <button type="button" className="btn btn-dark" onClick={handleSubmit}>
                  Kirim ke peta
                </button>
              ) : (
                <>
                  <div className="success-banner">
                    Terkirim. Peta dan dashboard telah diperbarui.
                  </div>

                  {user ? (
                    <div className="points-box">
                      <div className="points-value">+25 poin</div>
                      <div className="points-note">
                        +10 laporan diterima · +15 untuk 3 temuan valid
                      </div>
                      <div className="points-total">
                        Total: <strong>{formatNumber(points)} poin</strong> ·{" "}
                        {levelFor(points)}
                      </div>
                    </div>
                  ) : (
                    <div className="anon-box">
                      Terkirim sebagai warga anonim. Masuk untuk mengumpulkan poin dari
                      laporanmu dan tampil di Sorotan hari ini.
                      <div className="anon-action">
                        <Link className="btn btn-yellow" href="/masuk">
                          Masuk untuk dapat poin
                        </Link>
                      </div>
                    </div>
                  )}

                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={reset}
                  >
                    Laporkan trotoar lain
                  </button>
                </>
              )}
            </>
          ) : (
            <>
              <div className="placeholder-title">Hasil akan muncul di sini</div>
              <p className="placeholder-text">
                Skor 0–100, objek terdeteksi beserta kotak pembatas, perkiraan lebar
                bebas, dan kecocokan untuk tiap kelompok pengguna.
              </p>
            </>
          )}
        </div>
      </div>

      <div className={`toast${toast ? " show" : ""}`} role="status" aria-live="polite">
        {toast}
      </div>
    </>
  );
}
