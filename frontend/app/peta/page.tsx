"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import type { GeoJSONSource, Map as MlMap } from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import { ScoreBadge } from "@/components/ScoreBadge";
import { PROFIL_LABEL, type Profil } from "@/lib/data";

// API dilewatkan lewat rewrite /api → backend (next.config.ts), jadi tanpa CORS
const API = "/api/v1";
const PUSAT: [number, number] = [107.6098, -6.9147]; // Bandung
const ZOOM_MIN_DATA = 13;
const KELAS_LABEL: Record<string, string> = {
  motor_parkir: "Motor parkir",
  pkl: "PKL",
  lubang_rusak: "Lubang / paving rusak",
  guiding_block: "Guiding block",
  lebar_sempit: "Lebar bebas sempit",
};

type DetailRuas = {
  segment_id: number;
  kota: string;
  panjang_m: number;
  skor: { profil: Profil; skor: number; kategori: string; dihitung_pada: string }[];
  temuan: { kelas: string; jumlah: number }[];
};

export default function MapPage() {
  const wadah = useRef<HTMLDivElement>(null);
  const peta = useRef<MlMap | null>(null);
  const [profil, setProfil] = useState<Profil>("kursi_roda");
  const profilRef = useRef(profil);
  const [pesan, setPesan] = useState<string | null>(null);
  const [detail, setDetail] = useState<DetailRuas | null>(null);

  async function muatRuas() {
    const map = peta.current;
    if (!map) return;
    if (map.getZoom() < ZOOM_MIN_DATA) {
      setPesan("Perbesar peta untuk melihat ruas trotoar");
      return;
    }
    const b = map.getBounds();
    const bbox = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map((v) => v.toFixed(5)).join(",");
    try {
      const res = await fetch(`${API}/segments?bbox=${bbox}&profil=${profilRef.current}`);
      if (!res.ok) throw new Error(String(res.status));
      const fc = await res.json();
      (map.getSource("ruas") as GeoJSONSource | undefined)?.setData(fc);
      setPesan(fc.features.length ? null : "Belum ada ruas di area ini");
    } catch {
      setPesan("API tidak terjangkau. Jalankan backend lalu muat ulang.");
    }
  }

  async function pilihRuas(id: number) {
    peta.current?.setFilter("ruas-pilih", ["==", ["id"], id]);
    const res = await fetch(`${API}/segments/${id}/score`);
    setDetail(res.ok ? await res.json() : null);
  }

  useEffect(() => {
    let batal = false;
    import("maplibre-gl").then(({ Map }) => {
      if (batal || !wadah.current) return;
      const map = new Map({
        container: wadah.current,
        style: "https://tiles.openfreemap.org/styles/positron",
        center: PUSAT,
        zoom: 15,
        attributionControl: { compact: true },
      });
      peta.current = map;
      map.on("load", () => {
        map.addSource("ruas", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
        map.addLayer({
          id: "ruas-pilih",
          type: "line",
          source: "ruas",
          filter: ["==", ["id"], -1],
          paint: { "line-color": "#2F2F2F", "line-width": 12 },
        });
        map.addLayer({
          id: "ruas",
          type: "line",
          source: "ruas",
          layout: { "line-cap": "round" },
          paint: {
            "line-color": [
              "match",
              ["get", "kategori"],
              "hijau", "#2E7D32",
              "kuning", "#FB8C00",
              "merah", "#D32F2F",
              "#9E9E9E",
            ],
            "line-width": ["case", ["to-boolean", ["get", "kategori"]], 6, 3],
          },
        });
        map.on("click", "ruas", (e) => {
          const id = e.features?.[0]?.id;
          if (typeof id === "number") pilihRuas(id);
        });
        map.on("mouseenter", "ruas", () => (map.getCanvas().style.cursor = "pointer"));
        map.on("mouseleave", "ruas", () => (map.getCanvas().style.cursor = ""));
        map.on("moveend", muatRuas);
        muatRuas();
      });
    });
    return () => {
      batal = true;
      peta.current?.remove();
      peta.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    profilRef.current = profil;
    muatRuas();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [profil]);

  const skorProfil = detail?.skor.find((s) => s.profil === profil);

  return (
    <>
      <h1 className="page-title">Peta aksesibilitas</h1>

      <div className="row map-layout">
        <div className="map-canvas">
          <div
            ref={wadah}
            className="map-gl"
            role="region"
            aria-label="Peta kota dengan ruas trotoar berwarna sesuai skor aksesibilitas"
          />
          {pesan && <div className="map-message" role="status">{pesan}</div>}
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
            <span>
              <i style={{ background: "#9E9E9E" }} />
              Belum diaudit
            </span>
          </div>
        </div>

        <div className="map-side">
          <div className="map-side-label">Profil pengguna</div>
          {(Object.keys(PROFIL_LABEL) as Profil[]).map((p) => (
            <button
              key={p}
              type="button"
              className={`road-btn${profil === p ? " on" : ""}`}
              onClick={() => setProfil(p)}
              aria-pressed={profil === p}
            >
              <span className="road-btn-name">{PROFIL_LABEL[p]}</span>
            </button>
          ))}

          <div className="card">
            {!detail ? (
              <div className="map-detail-note">Klik ruas di peta untuk melihat skor dan temuan.</div>
            ) : (
              <>
                <div className="map-detail-name">
                  Ruas #{detail.segment_id}{" "}
                  {skorProfil && <ScoreBadge score={Math.round(skorProfil.skor)} />}
                </div>
                <div className="map-detail-meta">
                  {detail.kota} · panjang <strong>{Math.round(detail.panjang_m)} m</strong>
                </div>
                <div className="map-detail-objects">
                  {detail.skor.length === 0
                    ? "Belum diaudit: belum ada laporan pada ruas ini."
                    : detail.skor.map((s) => `${PROFIL_LABEL[s.profil]} ${Math.round(s.skor)}`).join(" · ")}
                </div>
                {detail.temuan.length > 0 && (
                  <div className="map-detail-objects">
                    Terdeteksi:{" "}
                    {detail.temuan.map((t) => `${t.jumlah} ${KELAS_LABEL[t.kelas] ?? t.kelas}`).join(", ")}
                  </div>
                )}
                {skorProfil && (
                  <div className="map-detail-note">
                    Dihitung {new Date(skorProfil.dihitung_pada).toLocaleString("id-ID")}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
