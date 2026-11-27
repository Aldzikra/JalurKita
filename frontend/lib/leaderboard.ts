import { LEADERS } from "@/lib/data";

export type LeaderRow = {
  rank: number;
  name: string | null;
  points: number;
  reports: number;
  isYou: boolean;
};

export function buildLeaderboard(user: string | null, points: number): LeaderRow[] {
  const rows = LEADERS.map((leader) => {
    const isYou = Boolean(user && leader.name === user);
    return {
      name: leader.name,
      points: isYou ? points : leader.points,
      reports: leader.reports,
      isYou,
    };
  });

  if (user && !rows.some((row) => row.isYou)) {
    rows.push({ name: user, points, reports: 61, isYou: true });
  }

  return rows
    .sort((a, b) => b.points - a.points || b.reports - a.reports)
    .map((row, index) => ({ ...row, rank: index + 1 }));
}
