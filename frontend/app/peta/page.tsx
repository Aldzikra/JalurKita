"use client";

import { useState } from "react";
import { ScoreBadge } from "@/components/ScoreBadge";
import { ROADS } from "@/lib/data";
import { scoreColor } from "@/lib/format";

const BLOCKS = [
  [40, 40, 180, 120, "#E2E0D8"],
  [260, 40, 200, 120, "#DCE6D5"],
  [500, 40, 160, 120, "#E2E0D8"],
  [40, 200, 180, 220, "#E2E0D8"],
  [260, 200, 200, 220, "#E2E0D8"],
  [500, 200, 160, 220, "#DCE6D5"],
] as const;

export default function MapPage() {
  const [selectedId, setSelectedId] = useState("asia");
  const selected = ROADS.find((road) => road.id === selectedId) ?? ROADS[0];

  return (
    <>
      <h1 className="page-title">Peta aksesibilitas</h1>

      <div className="row map-layout">
        <div className="map-canvas">
          <svg
            viewBox="0 0 700 460"
            role="img"
            aria-label="Peta kota dengan ruas trotoar berwarna sesuai skor aksesibilitas"
          >
            <rect width="700" height="460" fill="#EDEBE4" />
            {BLOCKS.map((block) => (
              <rect
                key={`${block[0]}-${block[1]}`}
                x={block[0]}
                y={block[1]}
                width={block[2]}
                height={block[3]}
                rx={10}
                fill={block[4]}
              />
            ))}
            {ROADS.map((road) => (
              <path
                key={road.id}
                d={road.path}
                className="map-road"
                stroke={scoreColor(road.score)}
                strokeWidth={selectedId === road.id ? 16 : 10}
                onClick={() => setSelectedId(road.id)}
              />
            ))}
          </svg>

          <div className="legend">
            <span>
              <i style={{ background: "var(--safe)" }} />
              Sangat baik
            </span>
            <span>
              <i style={{ background: "var(--warn)" }} />
              Sedang
            </span>
            <span>
              <i style={{ background: "var(--danger)" }} />
              Berbahaya
            </span>
          </div>
        </div>

        <div className="map-side">
          <div className="map-side-label">Pilih ruas jalan</div>
          {ROADS.map((road) => (
            <button
              key={road.id}
              type="button"
              className={`road-btn${selectedId === road.id ? " on" : ""}`}
              onClick={() => setSelectedId(road.id)}
              aria-pressed={selectedId === road.id}
            >
              <span className="road-btn-name">{road.name}</span>
              <ScoreBadge score={road.score} />
            </button>
          ))}

          <div className="card">
            <div className="map-detail-name">{selected.name}</div>
            <div className="map-detail-meta">
              Tingkat risiko: <strong>{selected.risk}</strong> · Lebar bebas:{" "}
              <strong>{selected.width}</strong>
            </div>
            <div className="map-detail-objects">Terdeteksi: {selected.objects}</div>
            <div className="map-detail-note">
              {selected.reports} laporan · pembaruan terakhir hari ini
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
