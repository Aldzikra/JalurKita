import type { Pengguna } from "@/lib/api";

/** Pencapaian dihitung dari statistik profil (tanpa tabel baru). */
export const PENCAPAIAN: {
  id: string;
  nama: string;
  ket: string;
  ikon: "kamera" | "tumpukan" | "peta" | "kalender" | "perisai" | "medali";
  target: number;
  nilai: (u: Pengguna) => number;
}[] = [
  { id: "pertama", nama: "Laporan Pertama", ket: "Kirim 1 laporan", ikon: "kamera", target: 1, nilai: (u) => u.total_reports },
  { id: "aktif", nama: "Pelapor Aktif", ket: "Kirim 10 laporan", ikon: "tumpukan", target: 10, nilai: (u) => u.total_reports },
  { id: "pemeta", nama: "Pemeta Ruas", ket: "Laporkan 5 ruas berbeda", ikon: "peta", target: 5, nilai: (u) => u.ruas_dilaporkan ?? 0 },
  { id: "bulanan", nama: "Kontributor Bulan Ini", ket: "5 laporan dalam sebulan", ikon: "kalender", target: 5, nilai: (u) => u.laporan_bulan_ini ?? 0 },
  { id: "penjaga", nama: "Penjaga Trotoar", ket: "Kumpulkan 500 poin", ikon: "perisai", target: 500, nilai: (u) => u.total_points },
  { id: "duta", nama: "Duta Aksesibilitas", ket: "Kumpulkan 2.000 poin", ikon: "medali", target: 2000, nilai: (u) => u.total_points },
];
