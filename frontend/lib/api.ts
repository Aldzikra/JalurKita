"use client";

import { useEffect, useState } from "react";
import type { Profil } from "@/lib/data";

// /api/* di-rewrite ke backend FastAPI (next.config.ts)
export const API = "/api/v1";

export type Kategori = "hijau" | "kuning" | "merah";

export type RuasSorotan = {
  segment_id: number;
  nama: string | null;
  kota: string;
  skor: number;
  kategori: Kategori;
  dihitung_pada: string;
  kelas: string[] | null;
  report_id: string | null;
};

export type Statistik = {
  total: number;
  hari_ini: number;
  selesai: number;
  gagal: number;
  ruas_diaudit: number;
  rata_skor: number | null;
  hijau: number;
  kuning: number;
  merah: number;
  harian: { tanggal: string; jumlah: number }[];
  terburuk: { segment_id: number; nama: string | null; kota: string; skor: number; laporan: number }[];
  sorotan: { hari_ini: boolean; terbaik: RuasSorotan | null; terburuk: RuasSorotan | null };
};

export type Laporan = {
  id: string;
  sumber: string;
  status: "queued" | "processing" | "done";
  created_at: string;
  lon: number;
  lat: number;
  segment_id: number | null;
  nama: string | null;
  kota: string | null;
  skor: number | null;
  kategori: Kategori | null;
  ada_foto: boolean;
  kelas: string[];
};

export type Deteksi = { kelas: string; bbox: [number, number, number, number]; confidence: number };

export type HasilJob = {
  report_id: string;
  segment_id: number | null;
  jumlah_temuan: number;
  deteksi: Deteksi[];
  lebar_bebas_m: number;
  estimasi: boolean;
  ukuran: [number, number];
};

export type DetailRuas = {
  segment_id: number;
  nama: string | null;
  kota: string;
  panjang_m: number;
  skor: { profil: Profil; skor: number; kategori: Kategori; dihitung_pada: string }[];
  temuan: { kelas: string; jumlah: number }[];
};

export const KELAS_LABEL: Record<string, string> = {
  motor_parkir: "Motor parkir",
  pkl: "PKL",
  lubang_rusak: "Lubang / paving rusak",
  guiding_block: "Guiding block",
  lebar_sempit: "Lebar bebas sempit",
};

export const fotoUrl = (reportId: string) => `${API}/reports/${reportId}/foto`;

export const namaRuas = (r: { nama: string | null; segment_id: number | null }) =>
  r.nama ?? (r.segment_id ? `Ruas #${r.segment_id}` : "Di luar ruas terpetakan");

export async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Permintaan gagal (${res.status})`);
  }
  return res.json();
}

/** Ambil data saat mount; `ulangMs` untuk muat ulang berkala (data live). */
export function useApi<T>(path: string, ulangMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let aktif = true;
    const muat = () =>
      getJson<T>(path)
        .then((d) => {
          if (aktif) {
            setData(d);
            setError(null);
          }
        })
        .catch(() => aktif && setError("Tidak bisa terhubung ke server JalurKita."));
    muat();
    const t = ulangMs ? setInterval(muat, ulangMs) : undefined;
    return () => {
      aktif = false;
      if (t) clearInterval(t);
    };
  }, [path, ulangMs]);

  return { data, error, loading: !data && !error };
}

export function waktuRelatif(iso: string): string {
  const detik = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  const rtf = new Intl.RelativeTimeFormat("id", { numeric: "auto" });
  if (detik < 60) return "baru saja";
  if (detik < 3600) return rtf.format(-Math.floor(detik / 60), "minute");
  if (detik < 86400) return rtf.format(-Math.floor(detik / 3600), "hour");
  return rtf.format(-Math.floor(detik / 86400), "day");
}
