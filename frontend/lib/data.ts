export type Profil = "kursi_roda" | "tunanetra" | "lansia";

export const PROFIL_LABEL: Record<Profil, string> = {
  kursi_roda: "Kursi roda",
  tunanetra: "Tunanetra",
  lansia: "Lansia",
};

export type Leader = {
  name: string | null;
  points: number;
  reports: number;
};

export const LEADERS: Leader[] = [
  { name: "budi.trotoar", points: 1980, reports: 86 },
  { name: "rina_jalan", points: 1240, reports: 61 },
  { name: null, points: 1105, reports: 52 },
  { name: "dimas_cv", points: 940, reports: 44 },
  { name: "sari.walks", points: 720, reports: 31 },
  { name: "ojol_peduli", points: 510, reports: 25 },
];

export type MyReport = {
  name: string;
  date: string;
  score: number;
  status: string;
  points: string;
};

export const MY_REPORTS: MyReport[] = [
  { name: "Jl. Merdeka", date: "27 Nov", score: 91, status: "Masuk sorotan", points: "+20" },
  { name: "Jl. Cihampelas", date: "26 Nov", score: 28, status: "Tiket dibuat", points: "+45" },
  { name: "Jl. Braga", date: "24 Nov", score: 64, status: "Dianalisis", points: "+15" },
  { name: "Jl. Dago", date: "22 Nov", score: 21, status: "Diperbaiki", points: "+60" },
];

export const NEW_REPORT: MyReport = {
  name: "Jl. Asia Afrika",
  date: "Hari ini",
  score: 82,
  status: "Dianalisis",
  points: "+25",
};

export const BADGES = [
  "Laporan pertama",
  "Memetakan Kec. Sumur Bandung",
  "3 perbaikan terpicu",
];

export const LOCKED_BADGE = "Terkunci: 10 perbaikan";

export const EARN_RULES = [
  { label: "Laporan diterima AI", points: "+10" },
  { label: "Setiap temuan valid", points: "+5" },
  { label: "Ruas baru yang belum dipetakan", points: "+20" },
  { label: "Laporan memicu tiket kota", points: "+30" },
  { label: "Foto setelah perbaikan", points: "+15" },
];

export const LEVELS = [
  { name: "Pejalan", min: 0 },
  { name: "Penjaga Trotoar", min: 500 },
  { name: "Duta Aksesibilitas", min: 2000 },
];
