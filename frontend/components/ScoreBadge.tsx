import type { CSSProperties } from "react";
import { scoreColor, scoreTextColor } from "@/lib/format";

export function ScoreBadge({ score, large = false }: { score: number; large?: boolean }) {
  const style: CSSProperties = {
    background: scoreColor(score),
    color: scoreTextColor(score),
    fontSize: large ? 16 : undefined,
  };
  return (
    <span className="badge" style={style}>
      {score}
    </span>
  );
}
