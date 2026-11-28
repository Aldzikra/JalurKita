/** Ikon garis 24px sederhana (gaya Material Symbols Outlined), satu warna mengikuti currentColor. */
const PATH: Record<string, string> = {
  beranda: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  peta: "M9 4l6 2 6-2v14l-6 2-6-2-6 2V6zM9 4v14M15 6v14",
  unggah: "M12 16V4m0 0l-5 5m5-5l5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3",
  peringkat: "M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM7 6H4a3 3 0 0 0 3 3M17 6h3a3 3 0 0 1-3 3",
  statistik: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  profil: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  kamera: "M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1zM12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  tumpukan: "M4 7l8-4 8 4-8 4zM4 12l8 4 8-4M4 17l8 4 8-4",
  kalender: "M4 6h16v15H4zM4 10h16M8 3v4M16 3v4",
  perisai: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
  medali: "M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12zM8.5 14l-2 7 5.5-3 5.5 3-2-7",
  kunci: "M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4",
  edit: "M4 20h4L19 9l-4-4L4 16zM14 6l4 4",
  hp: "M8 2h8a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zM11 18h2",
  laptop: "M5 5h14v10H5zM2 19h20",
  perisaiCek: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5",
  admin: "M4 6h16M4 12h16M4 18h10",
  lonceng: "M6 17V11a6 6 0 0 1 12 0v6l2 2H4zM10 21h4",
  keluar: "M15 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4M10 16l-4-4 4-4M6 12h11",
};

export function Icon({ nama, size = 24 }: { nama: keyof typeof PATH; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATH[nama]} />
    </svg>
  );
}
