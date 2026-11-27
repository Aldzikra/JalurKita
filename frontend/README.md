# Frontend JalurKita

Slicing prototipe `prototype/index.html` ke Next.js 16 (App Router, TypeScript). `/peta`
memakai data API backend; halaman lain masih data dummy.

## Menjalankan

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000 (API_URL=http://localhost:8000 default)
npm run build      # build produksi
npm run start      # jalankan hasil build
npm run typecheck  # cek TypeScript
```

## Halaman

| Rute | Isi |
| --- | --- |
| `/` | Beranda tamu (hero, statistik, sorotan) atau beranda pengguna setelah masuk |
| `/peta` | Peta MapLibre ruas trotoar berwarna sesuai skor (dari API), filter profil, panel detail ruas |
| `/unggah` | Alur foto → AI menganalisis → hasil (bounding box, skor, lebar bebas) → kirim |
| `/papan-peringkat` | Peringkat mingguan, cara dapat poin, level |
| `/statistik` | Dashboard pemerintah: metrik, grafik 7 hari, ruas paling tidak aman |
| `/masuk` | Form masuk demo + toggle tampil di sorotan |

## Data dan state demo

- Data contoh ada di `lib/data.ts` (ruas, skor per profil, peringkat, laporan, temuan).
- State demo (pengguna, poin, jumlah laporan, lencana) ada di
  `components/DemoProvider.tsx` dan disimpan di `localStorage` dengan kunci
  `jalurkita-demo-v1`.
- Alur yang bisa dicoba: `/unggah` → **Pakai foto demo** → tunggu 1,6 detik →
  **Kirim ke peta** → poin dan statistik bertambah. Masuk lewat `/masuk` dengan email
  apa pun dan nama panggilan `rina_jalan` untuk melihat beranda pengguna.
- Untuk mengulang demo dari awal, hapus kunci `jalurkita-demo-v1` di localStorage
  atau klik **Keluar** di beranda pengguna.

## Struktur

```
app/            halaman App Router + globals.css
components/     Header, DemoProvider, Highlights, ScoreBadge, Brand
lib/            data dummy, format skor/level, leaderboard
public/brand/   logo dan ikon dari docs/brand
prototype/      prototipe HTML asli (acuan visual)
```

## Catatan

- Teks antarmuka memakai Bahasa Indonesia sesuai `AGENTS.md`; acuan visual dan alur
  tetap dari `prototype/index.html`.
- Palet dan font sama dengan prototipe: kuning `#F4C430`, gelap `#2F2F2F`, hijau
  `#2E7D32`, oranye `#FB8C00`, merah `#D32F2F`; Inter + Space Grotesk via `next/font`.
- Foto yang dipilih hanya dipakai sebagai object URL di browser untuk pratinjau. Tidak
  ada unggahan ke server pada tahap ini.
- `/peta` memanggil `/api/v1/segments?bbox=&profil=` dan `/api/v1/segments/{id}/score`.
  `/api/*` di-rewrite ke `API_URL` di `next.config.ts`, jadi backend tidak perlu CORS.
  Basemap dari OpenFreeMap (tanpa API key). Ruas abu-abu = belum diaudit.
