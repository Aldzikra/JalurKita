"use client";

import { useEffect, useState } from "react";
import type { Profil } from "@/lib/data";
import type { Tingkat } from "@/lib/format";

// /api/* di-rewrite ke backend FastAPI (next.config.ts)
export const API = "/api/v1";

export type Kategori = Tingkat;
export type StatusLaporan = "queued" | "processing" | "verifikasi" | "done";

export type Statistik = {
  total: number;
  hari_ini: number;
  selesai: number;
  gagal: number;
  ruas_diaudit: number;
  rata_skor: number | null;
  verifikasi: number;
  aman: number;
  perhatian: number;
  sulit: number;
  tidak_layak: number;
  harian: { tanggal: string; jumlah: number }[];
  terburuk: { segment_id: number; nama: string | null; kota: string; skor: number; laporan: number }[];
  sorotan: { hari_ini: boolean; terbaik: Laporan | null; terburuk: Laporan | null };
};

export type Laporan = {
  id: string;
  sumber: string;
  status: StatusLaporan;
  created_at: string;
  lon: number;
  lat: number;
  segment_id: number | null;
  nama: string | null;
  kota: string | null;
  accessibility_score: number | null;
  skor_profil: Record<Profil, number> | null;
  penilaian: Tingkat | null;
  alasan: string | null;
  lebar_bebas_m: number | null;
  lebar_estimasi: boolean | null;
  konfirmasi: number;
  ai_summary: string | null;
  ada_foto: boolean;
  atribusi: string | null;
  kelas: string[];
  reporter_id: string | null;
  reporter_name: string | null;
  reporter_avatar: string | null;
  reporter_badge: string | null;
  reporter_points: number | null;
};

export type DetailLaporan = Laporan & {
  temuan: {
    kelas: string;
    keparahan: number;
    confidence: number;
    terverifikasi: boolean;
    sumber: "ai" | "pelapor" | "relawan";
    bbox: [number, number, number, number];
  }[];
  skor_ruas: { profil: Profil; skor: number; kategori: Kategori }[];
  bisa_hapus: boolean;
};

export type Pengguna = {
  id: string;
  full_name: string | null;
  avatar_url: string | null;
  total_reports: number;
  total_points: number;
  badge: string;
  show_name: boolean;
  show_avatar: boolean;
  username: string | null;
  bio: string | null;
  notif_status?: boolean;
  notif_mingguan?: boolean;
  created_at: string;
  peringkat: number;
  ruas_dilaporkan?: number;
  laporan_bulan_ini?: number;
  menunggu_verifikasi?: number;
  akurasi?: number | null;
  temuan_ditinjau?: number;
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
  curb_ramp: "Ramp kursi roda",
  curb_tinggi: "Trotoar terlalu tinggi tanpa ramp",
  curb_ramp_tidak_ada: "Tidak ada akses kursi roda",
  trotoar_terputus: "Jalur / guiding block terputus",
  penghalang_permanen: "Penghalang permanen",
  sampah: "Sampah",
  konstruksi: "Konstruksi",
};

export const fotoUrl = (reportId: string) => `${API}/reports/${reportId}/foto`;

export const namaRuas = (r: { nama: string | null; segment_id: number | null }) =>
  r.nama ?? (r.segment_id ? `Ruas #${r.segment_id}` : "Di luar ruas terpetakan");

export async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const d = body?.detail;
    // 422 FastAPI: detail berupa daftar galat validasi
    throw new Error(Array.isArray(d) ? "Isian belum sesuai format" : (d ?? `Permintaan gagal (${res.status})`));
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
