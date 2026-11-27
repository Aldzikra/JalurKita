"use client";

import { ScoreBadge } from "@/components/ScoreBadge";
import { useDemo } from "@/components/DemoProvider";
import { HIGHLIGHTS, LEADERS } from "@/lib/data";
import { formatNumber, levelFor } from "@/lib/format";

export function Highlights() {
  const { user, points, showName } = useDemo();
  const { best, worst } = HIGHLIGHTS;
  const hideBestName = user === best.reporter && !showName;
  const bestLeaderPoints = LEADERS.find((leader) => leader.name === best.reporter)?.points ?? 0;
  const displayPoints = user === best.reporter ? points : bestLeaderPoints;

  return (
    <>
      <h2 className="section-title">Sorotan hari ini</h2>
      <div className="highlight-grid">
        <article className="highlight-card">
          <div className="scene scene-best" aria-hidden="true">
            <div className="walk walk-best" />
            <div className="scene-path" />
          </div>
          <div className="highlight-body">
            <div className="highlight-head">
              <span className="highlight-label safe-text">Trotoar terbaik hari ini</span>
              <ScoreBadge score={best.score} large />
            </div>
            <p className="display highlight-name">{best.name}</p>
            <p className="highlight-features">{best.features}</p>
            <div className="reporter">
              {hideBestName ? (
                <>
                  <span className="avatar avatar-muted" aria-hidden="true">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4A4A4A" strokeWidth="2">
                      <circle cx="12" cy="8" r="4" />
                      <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
                    </svg>
                  </span>
                  <span>
                    Dilaporkan oleh <strong>warga anonim</strong>
                  </span>
                </>
              ) : (
                <>
                  <span className="avatar avatar-yellow" aria-hidden="true">
                    R
                  </span>
                  <span>
                    Dilaporkan oleh <strong>@{best.reporter}</strong> · {levelFor(displayPoints)} ·{" "}
                    {formatNumber(displayPoints)} poin
                  </span>
                </>
              )}
            </div>
          </div>
        </article>

        <article className="highlight-card">
          <div className="scene scene-worst" aria-hidden="true">
            <div className="walk walk-worst" />
            <div className="bbox bbox-danger bbox-worst-1" />
            <div className="bbox bbox-danger bbox-worst-2" />
          </div>
          <div className="highlight-body">
            <div className="highlight-head">
              <span className="highlight-label danger-text">Trotoar terburuk hari ini</span>
              <ScoreBadge score={worst.score} large />
            </div>
            <p className="display highlight-name">{worst.name}</p>
            <p className="highlight-features">{worst.features}</p>
            <div className="reporter">
              <span className="avatar avatar-muted" aria-hidden="true">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4A4A4A" strokeWidth="2">
                  <circle cx="12" cy="8" r="4" />
                  <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
                </svg>
              </span>
              <span>
                Dilaporkan oleh <strong>warga anonim</strong>
              </span>
            </div>
          </div>
        </article>
      </div>
    </>
  );
}
