"use client";

import { useEffect, useState } from "react";
import type { Profil } from "@/lib/data";
import type { Tingkat } from "@/lib/format";

// /api/* di-rewrite ke backend FastAPI (next.config.ts)
export const API = "/api/v1";

export type Kategori = Tingkat;
export type StatusLaporan = "queued" | "processing" | "verifikasi" | "done" | "ditolak";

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

export type Periode = { periode: string; laporan: number; rata_skor: number | null };

/** /v1/dashboard: ringkasan pengambilan keputusan pemda (backend/app/dss.py). */
export type Dashboard = {
  total: number;
  verifikasi: number;
  hari_ini: number;
  ditindaklanjuti: number;
  rata_skor: number | null;
  ruas_diaudit: number;
  ruas_kritis: number;
  dinilai: number;
  jumlah_penilaian: Partial<Record<Tingkat, number>>;
  persen_penilaian: Record<Tingkat, number>;
  prioritas: {
    segment_id: number;
    nama: string | null;
    kota: string | null;
    skor: number;
    kategori: Tingkat;
    laporan: number;
    konfirmasi: number;
    report_id: string | null;
    ringkasan: string | null;
    tindak_lanjut_pada: string | null;
    prioritas: number;
    hambatan: string[] | null;
  }[];
  hambatan: { kelas: string; jumlah: number }[];
  tren_mingguan: Periode[];
  tren_bulanan: Periode[];
  wilayah: { wilayah: string; laporan: number; rata_skor: number | null; kritis: number }[];
  per_kecamatan_tersedia: boolean;
};

export type Notifikasi = {
  id: number;
  jenis: "analisis_selesai" | "perlu_verifikasi" | "diverifikasi" | "ditolak" | "ditindaklanjuti" | "badge";
  judul: string;
  isi: string | null;
  report_id: string | null;
  dibaca: boolean;
  dibuat: string;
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

export type Komponen = "lebar" | "hambatan" | "permukaan" | "fasilitas" | "keamanan";

/** Penjelasan skor dari worker (pipeline/scoring.py rincian(), versi 2: skor = jumlah komponen). */
export type RincianSkor = {
  versi: number;
  komponen: Record<Komponen, { label: string; maks: number }>;
  profil: Record<
    Profil,
    { komponen: Record<Komponen, number>; jumlah: number; batas: number | null; alasan_batas: string | null; skor: number }
  >;
  temuan: { kelas: string; keparahan: number; confidence: number; komponen: Komponen | null; penalti: Record<Profil, number> }[];
};

export type DetailLaporan = Laporan & {
  temuan: {
    kelas: string;
    keparahan: number;
    confidence: number;
    terverifikasi: boolean;
    sumber: "ai" | "pelapor" | "relawan";
    bbox: [number, number, number, number];
    alasan: string | null;
  }[];
  skor_ruas: { profil: Profil; skor: number; kategori: Kategori }[];
  rincian_skor: RincianSkor | null;
  penjelasan: string | null;
  model_ai: string | null;
  tindak_lanjut_pada: string | null;
  tindak_lanjut_catatan: string | null;
  bisa_hapus: boolean;
  bisa_verifikasi: boolean;
  milik_saya: boolean;
};

export type Peran = "citizen" | "volunteer" | "admin" | "super_admin" | "petugas";

export type Pengguna = {
  id: string;
  email?: string;
  role?: Peran;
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
  curb_tinggi: "Trotoar terlalu tinggi / elevasi ekstrem",
  curb_ramp_tidak_ada: "Tidak ada akses kursi roda",
  trotoar_terputus: "Jalur / guiding block terputus",
  penghalang_permanen: "Penghalang permanen",
  sampah: "Sampah",
  konstruksi: "Konstruksi",
};

export const fotoUrl = (reportId: string, kecil = false) => `${API}/reports/${reportId}/foto${kecil ? "?ukuran=kecil" : ""}`;

export const namaRuas = (r: { nama: string | null; segment_id: number | null }) =>
  r.nama ?? (r.segment_id ? `Ruas #${r.segment_id}` : "Lokasi tanpa nama jalan");

// ---------- autentikasi ----------
// Access token (15 menit) hanya di memori, tidak pernah di localStorage. Refresh token ada di
// cookie httpOnly yang tidak bisa dibaca JavaScript; dipakai otomatis oleh /auth/refresh.
let accessToken: string | null = null;
let refreshBerjalan: Promise<string | null> | null = null;
export const SESI_HABIS = "jk:sesi-habis";

export function setAccessToken(t: string | null) {
  accessToken = t;
}

/** Minta access token baru dari cookie refresh. Panggilan bersamaan berbagi satu permintaan. */
export function refreshToken(): Promise<string | null> {
  refreshBerjalan ??= fetch(`${API}/auth/refresh`, { method: "POST", credentials: "same-origin" })
    .then(async (r) => (r.ok ? ((await r.json()).access_token as string) : null))
    .catch(() => null)
    .then((t) => {
      accessToken = t;
      refreshBerjalan = null;
      return t;
    });
  return refreshBerjalan;
}

/** fetch ke API dengan Authorization; 401 → refresh sekali lalu ulangi, gagal → event sesi habis. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const kirim = () =>
    fetch(`${API}${path}`, {
      ...init,
      credentials: "same-origin",
      headers: { ...(init.headers ?? {}), ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
    });
  let res = await kirim();
  if (res.status === 401 && accessToken && !path.startsWith("/auth/")) {
    if (await refreshToken()) res = await kirim();
    else window.dispatchEvent(new Event(SESI_HABIS));
  }
  return res;
}

export async function pesanGalat(res: Response): Promise<string> {
  const body = await res.json().catch(() => null);
  const d = body?.detail;
  // 422 FastAPI: detail berupa daftar galat validasi
  return Array.isArray(d) ? "Isian belum sesuai format" : (d ?? `Permintaan gagal (${res.status})`);
}

export async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await apiFetch(path, init);
  if (!res.ok) throw new Error(await pesanGalat(res));
  return res.status === 204 ? (undefined as T) : res.json();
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
        .catch(
          (e) =>
            aktif &&
            setError(e instanceof TypeError ? "Tidak bisa terhubung ke server JalurKita." : (e as Error).message),
        );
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
