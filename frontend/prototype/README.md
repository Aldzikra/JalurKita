# Prototipe UI JalurKita

Prototipe interaktif satu file (`index.html`), hasil konversi dari desain Claude Design: https://claude.ai/artifact/X5Vn5E47wRR2rVAJCbxvz2

Buka langsung di browser: `xdg-open frontend/prototype/index.html` (tanpa build, tanpa server).

## Alur yang bisa dicoba

1. **Tamu → Home**: hero, statistik, Today's highlight (pelapor bernama vs anonim)
2. **Upload Report**: Take photo (bisa pilih foto asli) atau "Use demo photo" → AI analyzing → hasil (bounding box, skor 82, lebar bebas) → Submit
   - Anonim: ajakan login untuk dapat poin
   - Login: +25 pts, total dan level bertambah
3. **Log in**: validasi email/HP dan nickname, toggle tampil di highlight → Home berubah jadi dashboard pribadi
4. **Home (login)**: progress level, metrik pribadi, laporan terbaru, badge, peringkat
5. **Accessibility Map**: klik ruas di peta atau daftar untuk detail
6. **Leaderboard**: peringkat mingguan, cara dapat poin, level
7. **Statistics**: dashboard pemerintah (ikut bertambah setelah submit)

## Catatan

- Semua angka, nama, dan jalan adalah data contoh (`ROADS`, `LEADERS` di script).
- Analisis AI disimulasikan; di aplikasi nyata diganti `POST /v1/reports` + polling `GET /v1/jobs/{id}`.
- Palet: `#F4C430` kuning, `#2F2F2F` gelap, `#2E7D32` / `#FB8C00` / `#D32F2F` skor. Font: Inter + Space Grotesk.
- Ini acuan visual dan alur untuk `frontend/` (Next.js + MapLibre), bukan kode produksi.
