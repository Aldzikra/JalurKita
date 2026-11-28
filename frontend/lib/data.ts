export type Profil = "umum" | "kursi_roda" | "tunanetra" | "lansia";

export const PROFIL_LABEL: Record<Profil, string> = {
  umum: "Pejalan kaki umum",
  kursi_roda: "Kursi roda",
  tunanetra: "Tunanetra",
  lansia: "Lansia",
};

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
