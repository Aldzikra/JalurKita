import { LEVELS } from "@/lib/data";

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("id-ID").format(value);
}

export function scoreColor(score: number): string {
  if (score >= 75) return "#2E7D32";
  if (score >= 50) return "#FB8C00";
  return "#D32F2F";
}

export function scoreTextColor(score: number): string {
  return score >= 50 && score < 75 ? "#2F2F2F" : "#fff";
}

export function levelFor(points: number): string {
  const level = [...LEVELS].reverse().find((item) => points >= item.min);
  return level?.name ?? LEVELS[0].name;
}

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
