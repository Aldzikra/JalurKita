export type Profil = "kursi_roda" | "tunanetra" | "lansia";

export type Road = {
  id: string;
  name: string;
  score: number;
  path: string;
  risk: "Rendah" | "Sedang" | "Tinggi";
  width: string;
  objects: string;
  reports: number;
  profilScores: Record<Profil, number>;
};

export const PROFIL_LABEL: Record<Profil, string> = {
  kursi_roda: "Kursi roda",
  tunanetra: "Tunanetra",
  lansia: "Lansia",
};

export const ROADS: Road[] = [
  {
    id: "asia",
    name: "Jl. Asia Afrika",
    score: 82,
    path: "M20 180 L680 180",
    risk: "Rendah",
    width: "1,4 m",
    objects: "1 motor parkir, guiding block",
    reports: 41,
    profilScores: { kursi_roda: 78, tunanetra: 84, lansia: 85 },
  },
  {
    id: "braga",
    name: "Jl. Braga",
    score: 64,
    path: "M240 20 L240 440",
    risk: "Sedang",
    width: "1,1 m",
    objects: "PKL, paving retak",
    reports: 27,
    profilScores: { kursi_roda: 61, tunanetra: 68, lansia: 63 },
  },
  {
    id: "dago",
    name: "Jl. Dago",
    score: 21,
    path: "M480 20 L480 440",
    risk: "Tinggi",
    width: "0,5 m",
    objects: "4 motor parkir, ubin rusak, sampah",
    reports: 92,
    profilScores: { kursi_roda: 18, tunanetra: 24, lansia: 21 },
  },
  {
    id: "merdeka",
    name: "Jl. Merdeka",
    score: 91,
    path: "M20 440 L680 440",
    risk: "Rendah",
    width: "2,3 m",
    objects: "curb ramp, guiding block",
    reports: 18,
    profilScores: { kursi_roda: 92, tunanetra: 90, lansia: 91 },
  },
  {
    id: "cihampelas",
    name: "Jl. Cihampelas",
    score: 28,
    path: "M20 20 L680 20",
    risk: "Tinggi",
    width: "0,6 m",
    objects: "konstruksi, tiang, PKL",
    reports: 73,
    profilScores: { kursi_roda: 25, tunanetra: 30, lansia: 29 },
  },
];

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

export const DAILY_REPORTS = [
  { day: "Sen", value: 38 },
  { day: "Sel", value: 52 },
  { day: "Rab", value: 47 },
  { day: "Kam", value: 61 },
  { day: "Jum", value: 58 },
  { day: "Sab", value: 72 },
  { day: "Min", value: 64 },
];

export const STATS = {
  totalReports: 3421,
  todayReports: 64,
  averageScore: 61,
  highRisk: 742,
};

export type DemoFinding = {
  label: string;
  confidence: number;
  tone: "safe" | "warn" | "danger";
  box: { left: string; top: string; width: string; height: string };
  labelPosition: "top" | "bottom";
};

export const DEMO_FINDINGS: DemoFinding[] = [
  {
    label: "motor_parkir",
    confidence: 0.94,
    tone: "warn",
    box: { left: "22%", top: "52%", width: "14%", height: "30%" },
    labelPosition: "top",
  },
  {
    label: "lubang_rusak",
    confidence: 0.81,
    tone: "danger",
    box: { left: "44%", top: "78%", width: "12%", height: "12%" },
    labelPosition: "top",
  },
  {
    label: "guiding_block",
    confidence: 0.88,
    tone: "safe",
    box: { left: "30%", top: "40%", width: "6%", height: "58%" },
    labelPosition: "bottom",
  },
];

export const DEMO_RESULT = {
  score: 82,
  width: "1,4 meter",
  summary:
    "Trotoar ini masih dapat dilalui. Satu motor parkir menempati sebagian trotoar. Perkiraan lebar bebas yang tersisa:",
};

export const HIGHLIGHTS = {
  best: {
    name: "Jl. Merdeka",
    score: 91,
    features: "Trotoar lebar · Tanpa halangan · Ramah kursi roda · Permukaan baik",
    reporter: "rina_jalan",
  },
  worst: {
    name: "Jl. Dago",
    score: 21,
    features: "Motor parkir · Paving rusak · Trotoar sempit · PKL · Sampah",
  },
};
