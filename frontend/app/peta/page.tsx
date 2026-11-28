"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import type { GeoJSONSource, Map as MlMap } from "maplibre-gl";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ScoreBadge } from "@/components/ScoreBadge";
import { KELAS_LABEL, fotoUrl, getJson, namaRuas, waktuRelatif, type DetailRuas, type Laporan } from "@/lib/api";
import { PROFIL_LABEL, type Profil } from "@/lib/data";
import { TINGKAT, WARNA_BELUM_DINILAI, tingkat, type Tingkat } from "@/lib/format";

const PUSAT: [number, number] = [107.6098, -6.9147]; // Bandung
const ZOOM_MIN_DATA = 11;
// warna dari satu sumber (lib/format TINGKAT) agar sama dengan badge skor di seluruh aplikasi
const WARNA: maplibregl.ExpressionSpecification = [
  "match",
  ["get", "kategori"],
  "aman", TINGKAT.aman.warna,
  "perhatian", TINGKAT.perhatian.warna,
  "sulit", TINGKAT.sulit.warna,
  "tidak_layak", TINGKAT.tidak_layak.warna,
  WARNA_BELUM_DINILAI,
];

const kategori = (s: number | null) => (s == null ? null : tingkat(s));

/** Laporan → GeoJSON titik, diwarnai skor profil yang dipilih (null = belum dinilai). */
function titikLaporan(laporan: Laporan[], profil: Profil): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: laporan.map((l, i) => {
      const skor = l.skor_profil?.[profil] ?? null;
      return {
        type: "Feature",
        id: i,
        geometry: { type: "Point", coordinates: [l.lon, l.lat] },
        properties: { idx: i, skor, kategori: kategori(skor) },
      };
    }),
  };
}

export default function MapPage() {
  const wadah = useRef<HTMLDivElement>(null);
  const peta = useRef<MlMap | null>(null);
  const [profil, setProfil] = useState<Profil>("umum");
  const [semuaRuas, setSemuaRuas] = useState(false);
  const opsi = useRef({ profil, semuaRuas });
  const laporanRef = useRef<Laporan[]>([]);
  const [pesan, setPesan] = useState<string | null>(null);
  const [ruas, setRuas] = useState<DetailRuas | null>(null);
  const [laporan, setLaporan] = useState<Laporan | null>(null);

  async function muatData() {
    const map = peta.current;
    if (!map?.getSource("ruas")) return;
    if (map.getZoom() < ZOOM_MIN_DATA) {
      setPesan("Perbesar peta untuk melihat laporan dan ruas trotoar");
      return;
    }
    const b = map.getBounds();
    const bbox = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map((v) => v.toFixed(5)).join(",");
    const { profil: p, semuaRuas: semua } = opsi.current;
    try {
      const [fc, lap] = await Promise.all([
        getJson<GeoJSON.FeatureCollection>(`/segments?bbox=${bbox}&profil=${p}&semua=${semua}`),
        getJson<Laporan[]>(`/reports?bbox=${bbox}&limit=500`),
      ]);
      laporanRef.current = lap;
      (map.getSource("ruas") as GeoJSONSource).setData(fc);
      (map.getSource("laporan") as GeoJSONSource).setData(titikLaporan(lap, p));
      setPesan(lap.length || fc.features.length ? null : "Belum ada laporan di area ini");
    } catch {
      setPesan("Server tidak terjangkau. Jalankan backend lalu muat ulang.");
    }
  }

  useEffect(() => {
    let batal = false;
    const q = new URLSearchParams(window.location.search);
    const fokus = q.get("lat") && q.get("lon") ? ([Number(q.get("lon")), Number(q.get("lat"))] as [number, number]) : null;

    import("maplibre-gl").then(({ Map, LngLatBounds }) => {
      if (batal || !wadah.current) return;
      const map = new Map({
        container: wadah.current,
        style: "https://tiles.openfreemap.org/styles/positron",
        center: fokus ?? PUSAT,
        zoom: fokus ? 17 : 14,
        attributionControl: { compact: true },
      });
      peta.current = map;
      map.on("load", async () => {
        const kosong: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };
        map.addSource("ruas", { type: "geojson", data: kosong });
        map.addSource("laporan", { type: "geojson", data: kosong });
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
            "line-color": WARNA,
            "line-width": ["case", ["to-boolean", ["get", "kategori"]], 7, 2],
            "line-opacity": ["case", ["to-boolean", ["get", "kategori"]], 0.9, 0.35],
          },
        });
        map.addLayer({
          id: "laporan",
          type: "circle",
          source: "laporan",
          paint: {
            "circle-color": WARNA,
            "circle-radius": ["interpolate", ["linear"], ["zoom"], 11, 6, 17, 11],
            "circle-stroke-color": "#fff",
            "circle-stroke-width": 2.5,
          },
        });
        map.on("click", "laporan", (e) => {
          const idx = e.features?.[0]?.properties?.idx;
          if (typeof idx === "number") {
            setLaporan(laporanRef.current[idx]);
            setRuas(null);
          }
        });
        map.on("click", "ruas", async (e) => {
          if (map.queryRenderedFeatures(e.point, { layers: ["laporan"] }).length) return; // titik di atas ruas
          const id = e.features?.[0]?.id;
          if (typeof id !== "number") return;
          map.setFilter("ruas-pilih", ["==", ["id"], id]);
          setLaporan(null);
          setRuas(await getJson<DetailRuas>(`/segments/${id}/score`).catch(() => null));
        });
        for (const lapis of ["laporan", "ruas"]) {
          map.on("mouseenter", lapis, () => (map.getCanvas().style.cursor = "pointer"));
          map.on("mouseleave", lapis, () => (map.getCanvas().style.cursor = ""));
        }
        map.on("moveend", muatData);

        // tanpa fokus dari URL: arahkan peta ke area yang punya laporan
        if (!fokus) {
          const semua = await getJson<Laporan[]>("/reports?limit=500").catch(() => []);
          if (semua.length) {
            const b = new LngLatBounds();
            semua.forEach((l) => b.extend([l.lon, l.lat]));
            map.fitBounds(b, { padding: 60, maxZoom: 16, duration: 0 });
          }
        }
        muatData();
      });
    });
    return () => {
      batal = true;
      peta.current?.remove();
      peta.current = null;
    };
  }, []);

  useEffect(() => {
    opsi.current = { profil, semuaRuas };
    // eslint-disable-next-line react-hooks/set-state-in-effect -- ambil ulang data peta (sistem eksternal) saat filter berubah
    muatData();
  }, [profil, semuaRuas]);

  const skorRuas = ruas?.skor.find((s) => s.profil === profil);
  const skorLaporan = laporan?.skor_profil?.[profil];

  return (
    <>
      <h1 className="page-title">Peta aksesibilitas</h1>

      <div className="row map-layout">
        <div className="map-canvas">
          <div
            ref={wadah}
            className="map-gl"
            role="region"
            aria-label="Peta laporan dan ruas trotoar berwarna sesuai skor aksesibilitas"
          />
          {pesan && (
            <div className="map-message" role="status">
              {pesan}
            </div>
          )}
          <div className="legend">
            {(Object.keys(TINGKAT) as Tingkat[]).map((t) => (
              <span key={t}>
                <i style={{ background: TINGKAT[t].warna }} />
                {TINGKAT[t].label}
              </span>
            ))}
            <span>
              <i style={{ background: WARNA_BELUM_DINILAI }} />
              Belum dinilai
            </span>
          </div>
        </div>

        <div className="map-side">
          <div className="map-side-label">Saya berjalan sebagai</div>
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
          <label className="map-toggle">
            <input type="checkbox" checked={semuaRuas} onChange={(e) => setSemuaRuas(e.target.checked)} />
            Tampilkan ruas yang belum diaudit
          </label>

          <div className="card map-detail" key={laporan?.id ?? ruas?.segment_id ?? "kosong"}>
            {laporan ? (
              <>
                {laporan.ada_foto && (
                  // eslint-disable-next-line @next/next/no-img-element -- foto teranonimisasi dari API
                  <img className="map-detail-photo" src={fotoUrl(laporan.id, true)} alt="" />
                )}
                <div className="map-detail-name">
                  {namaRuas(laporan)}{" "}
                  {skorLaporan != null && <ScoreBadge score={Math.round(skorLaporan)} />}
                </div>
                <div className="map-detail-meta">
                  {skorLaporan != null
                    ? `Skor untuk ${PROFIL_LABEL[profil].toLowerCase()}`
                    : "Belum dinilai"}{" "}
                  · {waktuRelatif(laporan.created_at)}
                </div>
                {laporan.ai_summary && <div className="map-detail-objects">{laporan.ai_summary}</div>}
                <Link className="btn btn-dark btn-sm" href={`/laporan/${laporan.id}`}>
                  Lihat detail laporan
                </Link>
              </>
            ) : ruas ? (
              <>
                <div className="map-detail-name">
                  {namaRuas(ruas)} {skorRuas && <ScoreBadge score={Math.round(skorRuas.skor)} />}
                </div>
                <div className="map-detail-meta">
                  {ruas.kota} · panjang <strong>{Math.round(ruas.panjang_m)} m</strong>
                </div>
                <div className="map-detail-objects">
                  {ruas.skor.length === 0
                    ? "Belum diaudit: belum ada laporan berskor pada ruas ini."
                    : `Rata-rata 5 laporan terbaru: ${ruas.skor
                        .map((s) => `${PROFIL_LABEL[s.profil]} ${Math.round(s.skor)}`)
                        .join(" · ")}`}
                </div>
                {ruas.temuan.length > 0 && (
                  <div className="map-detail-objects">
                    Terdeteksi: {ruas.temuan.map((t) => `${t.jumlah} ${KELAS_LABEL[t.kelas] ?? t.kelas}`).join(", ")}
                  </div>
                )}
              </>
            ) : (
              <div className="map-detail-note">
                Titik = laporan, garis = ruas trotoar. Klik titik atau garis untuk melihat skor untuk{" "}
                {PROFIL_LABEL[profil].toLowerCase()}.
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
