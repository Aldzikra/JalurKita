import { LEVELS } from "@/lib/data";

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("id-ID").format(value);
}

/** Penilaian 4 tingkat; ambang sama dengan worker/pipeline/scoring.py kategori(). */
export type Tingkat = "aman" | "perhatian" | "sulit" | "tidak_layak";

export const TINGKAT: Record<Tingkat, { label: string; warna: string; teks: string }> = {
  aman: { label: "Aman", warna: "#2E7D32", teks: "#FFFFFF" },
  perhatian: { label: "Perlu Perhatian", warna: "#F2A900", teks: "#2F2F2F" },
  sulit: { label: "Sulit Diakses", warna: "#C2410C", teks: "#FFFFFF" },
  tidak_layak: { label: "Tidak Layak Digunakan", warna: "#B71C1C", teks: "#FFFFFF" },
};
export const WARNA_BELUM_DINILAI = "#9E9E9E";

export function tingkat(score: number): Tingkat {
  if (score >= 75) return "aman";
  if (score >= 50) return "perhatian";
  if (score >= 25) return "sulit";
  return "tidak_layak";
}

export const scoreColor = (score: number) => TINGKAT[tingkat(score)].warna;
export const scoreTextColor = (score: number) => TINGKAT[tingkat(score)].teks;

export function nextLevelFor(points: number) {
  return LEVELS.find((item) => item.min > points) ?? null;
}

export function levelProgress(points: number): number {
  const next = nextLevelFor(points);
  if (!next) return 100;
  const current = [...LEVELS].reverse().find((item) => points >= item.min) ?? LEVELS[0];
  const span = next.min - current.min;
  return Math.min(100, Math.round(((points - current.min) / span) * 100));
}
