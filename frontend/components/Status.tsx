import type { StatusLaporan } from "@/lib/api";

export const STATUS: Record<StatusLaporan, { label: string; cls: string }> = {
  queued: { label: "Menunggu Analisis", cls: "status-wait" },
  processing: { label: "Sedang Dianalisis AI", cls: "status-run" },
  verifikasi: { label: "Menunggu Verifikasi", cls: "status-verify" },
  done: { label: "Selesai", cls: "status-done" },
};

const LANGKAH: { status: StatusLaporan; label: string; ket: string }[] = [
  { status: "queued", label: "Menunggu Analisis", ket: "Laporan masuk antrean" },
  { status: "processing", label: "Sedang Dianalisis AI", ket: "Blur wajah & plat, deteksi halangan, skor" },
  { status: "verifikasi", label: "Menunggu Verifikasi", ket: "Ditinjau relawan bila keyakinan rendah" },
  { status: "done", label: "Selesai", ket: "Skor masuk peta & dashboard" },
];

export function StatusChip({ status }: { status: StatusLaporan }) {
  const s = STATUS[status];
  return <span className={`status-pill ${s.cls}`}>{s.label}</span>;
}

/** Progres 4 tahap yang mengikuti status di DB; tahap verifikasi ditandai "dilewati" bila tidak perlu. */
export function StatusStepper({ status, perluVerifikasi }: { status: StatusLaporan; perluVerifikasi: boolean }) {
  const posisi = LANGKAH.findIndex((l) => l.status === status);
  return (
    <ol className="stepper" aria-label="Progres analisis laporan">
      {LANGKAH.map((l, i) => {
        const dilewati = l.status === "verifikasi" && status === "done" && !perluVerifikasi;
        const keadaan = i < posisi || (i === posisi && status === "done") ? "selesai" : i === posisi ? "aktif" : "nanti";
        return (
          <li key={l.status} className={`step step-${dilewati ? "lewat" : keadaan}`} aria-current={keadaan === "aktif" ? "step" : undefined}>
            <span className="step-dot" aria-hidden="true">
              {keadaan === "selesai" && !dilewati ? "✓" : i + 1}
            </span>
            <span className="step-text">
              <strong>{l.label}</strong>
              <small>{dilewati ? "Tidak diperlukan" : l.ket}</small>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
