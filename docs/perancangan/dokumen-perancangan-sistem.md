# Dokumen perancangan sistem JalurKita

Versi 27 Nov 2026. Versi yang bisa diedit bersama: https://claude.ai/artifact/TsXiV5GnxR17p5mQp8NVEh

## Ringkasan dan ruang lingkup

JalurKita adalah layanan (SaaS + API) yang mengaudit aksesibilitas trotoar secara otomatis dari foto dan video. Hasilnya berupa skor per ruas jalan, peta prioritas perbaikan untuk pemda, dan rute aman bagi penyandang disabilitas.

**Tujuan:**

- Mendeteksi kerusakan, halangan (PKL, motor parkir, tiang), curb ramp, dan guiding block dari citra jalanan
- Mengukur lebar bebas trotoar dan memeriksa kepatuhan terhadap Permen PUPR 03/PRT/M/2014
- Menyediakan skor aksesibilitas per ruas dan per profil disabilitas (kursi roda, tunanetra, lansia)
- Menyalurkan temuan ke alur kerja pemda (tiket perbaikan, penertiban)

**Dalam lingkup:** aplikasi pelapor warga, pipeline CV, scoring, dashboard pemda, API publik, dan routing aksesibel.

**Di luar lingkup (versi awal):** pengukuran kemiringan presisi dengan sensor khusus, integrasi langsung ke sistem anggaran pemda, dan inferensi real-time di CCTV.

## Kebutuhan sistem

| Kode | Kebutuhan fungsional | Prioritas |
| --- | --- | --- |
| F-01 | Warga mengunggah foto/video trotoar beserta GPS dan kategori laporan | MVP |
| F-02 | Sistem memburamkan wajah dan plat nomor sebelum gambar disimpan | MVP |
| F-03 | Sistem mendeteksi halangan, kerusakan, curb ramp, dan guiding block | MVP |
| F-04 | Sistem memetakan setiap temuan ke ruas jalan (map-matching OSM) | MVP |
| F-05 | Sistem menghitung skor aksesibilitas per ruas dan per profil | MVP |
| F-06 | Dashboard pemda menampilkan peta, daftar prioritas, dan ekspor laporan | MVP |
| F-07 | Temuan dengan confidence rendah masuk antrean verifikasi manusia | GEMASTIK |
| F-08 | Petugas membuat dan menutup tiket perbaikan dari temuan | GEMASTIK |
| F-09 | API publik dengan API key, kuota, dan metering per tenant | GEMASTIK |
| F-10 | Rute pejalan kaki aksesibel sesuai profil pengguna | GEMASTIK |

| Kode | Kebutuhan non-fungsional | Target |
| --- | --- | --- |
| NF-01 | Waktu proses per gambar (GPU) | < 2 detik |
| NF-02 | Unggahan diterima walau worker sibuk (antrean) | 100% tidak hilang |
| NF-03 | Isolasi data antar tenant (pemda) | Wajib |
| NF-04 | Ketersediaan layanan | 99% selama kompetisi |
| NF-05 | Akurasi deteksi kelas utama | mAP50 ≥ 0,6 pada data lokal |
| NF-06 | Aplikasi warga ringan, jalan di HP kelas menengah | Android 9+ |

## Aktor dan use case

| Aktor | Use case utama |
| --- | --- |
| Warga / pelapor | Mengirim laporan foto, melihat status laporan, mencari rute aksesibel |
| Relawan verifikator (komunitas disabilitas) | Memverifikasi temuan AI, mengoreksi label, menilai tingkat keparahan |
| Admin pemda (Dinas PU / Bina Marga) | Melihat peta skor, memprioritaskan ruas, membuat tiket, ekspor laporan |
| Petugas lapangan (Satpol PP / PU) | Menerima tiket, mengunggah bukti penanganan, menutup tiket |
| Developer pihak ketiga | Mengakses API data aksesibilitas dengan API key |

**Alur utama (laporan sampai perbaikan):**

1. Warga memotret trotoar; aplikasi memburamkan wajah dan plat, lalu mengunggah dengan GPS
2. Sistem mendeteksi temuan dan mencocokkannya ke ruas jalan
3. Temuan berkeyakinan rendah diverifikasi relawan; yang tinggi langsung masuk
4. Skor ruas diperbarui; ruas merah muncul di daftar prioritas pemda
5. Admin membuat tiket; petugas menangani dan mengunggah foto sesudah
6. Sistem mendeteksi ulang foto sesudah dan menutup tiket bila masalah hilang

## Arsitektur sistem

```
[Aplikasi warga]  [Dashcam petugas]  [Citra jalanan publik]
          \               |                 /
           +----> API gateway (FastAPI) <--+
                  auth, API key, rate limit, metering
                          |
        +----------- Pemrosesan asinkron ------------+
        | Antrean (Redis+Celery) -> Worker CV -> Scoring engine |
        +--------------------------------------------------------+
               |                               |
     Object storage (MinIO)          PostgreSQL + PostGIS
     foto terblur, model ONNX        ruas, temuan, skor, tiket
                                               |
              +--------------------------------+---------------+
              |                                |               |
       Dashboard pemda              API publik + webhook   Routing aksesibel
```

Gateway tidak pernah menjalankan model; semua inferensi lewat antrean agar unggahan tidak hilang saat beban tinggi.

## Pipeline computer vision

1. **Anonimisasi:** deteksi wajah dan plat nomor, lalu blur. On-device (TFLite) di aplikasi, diulang di server.
2. **Segmentasi trotoar:** SegFormer atau SAM 2 menghasilkan mask area trotoar.
3. **Deteksi objek:** YOLO (v8/v11) fine-tune pada dataset lokal.
4. **Estimasi lebar:** lebar bebas = lebar total dikurangi proyeksi halangan. Skala piksel ke meter dari ubin guiding block (30 cm) atau depth monokular.
5. **Map-matching:** GPS dicocokkan ke ruas OSM terdekat (radius 15 m).

| Kelas deteksi | Contoh | Fase |
| --- | --- | --- |
| motor_parkir | Motor di badan trotoar | MVP |
| pkl | Gerobak, tenda, lapak | MVP |
| lubang_rusak | Paving lepas, lubang, retak | MVP |
| guiding_block | Ubin garis / titik, utuh atau rusak | MVP |
| curb_ramp | Ramp ada / tidak ada di penyeberangan | GEMASTIK |
| tiang_pohon | Tiang listrik, papan, pohon di jalur | GEMASTIK |
| trotoar_terputus | Trotoar berakhir tanpa sambungan | GEMASTIK |

Label pelapor/relawan (belum kelas detector, dipakai untuk skor dan penilaian): `konstruksi`, `sampah`, `curb_tinggi` (trotoar terlalu tinggi tanpa ramp), `curb_ramp_tidak_ada`, `trotoar_terputus` (termasuk guiding block berakhir tiba-tiba), `penghalang_permanen`.

**Penilaian laporan (4 tingkat):** Aman ≥ 75, Perlu Perhatian 50–74, Sulit Diakses 25–49, Tidak Layak Digunakan < 25, berdasarkan skor profil yang paling dirugikan, disertai alasan singkat. Kondisi "sulit diakses" (tabel di atas) membatasi skor profil yang terdampak berat maksimal 49.

**Status laporan:** Menunggu Analisis → Sedang Dianalisis AI → Menunggu Verifikasi (deteksi AI berkeyakinan < 0,5, ada label pelapor, atau belum bisa dinilai) → Selesai.

**Duplikat:** laporan dalam radius 15 m dan < 30 menit dari laporan lain tidak dibuat ulang; fotonya tidak disimpan dan dicatat sebagai konfirmasi warga atas laporan yang sudah ada.

**Dataset dan pelatihan:** bootstrap dari Project Sidewalk tags dan RDD2022, target awal 3.000 gambar lokal dari 2 kota (Roboflow / CVAT), active learning dari koreksi relawan, ekspor ke ONNX.

## Scoring aksesibilitas dan routing

```
S(f,p) = 100 * exp( - Σ w_p(t_i) * s_i * c_i / 12 )        skor satu foto/laporan
S(r,p) = rata-rata S(f,p) dari ≤ 5 laporan berskor terbaru pada ruas r
```

r = ruas, p = profil, t = jenis temuan, s = keparahan (1–3), c = confidence. Profil: umum (pejalan kaki tanpa keterbatasan), kursi roda, tunanetra, lansia. Skor utama laporan = profil yang paling dirugikan. Laporan tanpa temuan dari model maupun pelapor tidak diberi skor (menunggu penilaian).

Revisi 28 Nov 2026: rumus lama membagi penalti dengan panjang ruas OSM (sering 10–30 m) sehingga skor hitam-putih 0/100; ditambah bobot `konstruksi` dan `sampah`. Rincian di `worker/pipeline/scoring.py`. Bobot tetap perlu divalidasi komunitas disabilitas.

| Jenis temuan | Kursi roda | Tunanetra | Lansia |
| --- | --- | --- | --- |
| Lebar bebas < 0,9 m | 5 | 2 | 3 |
| Curb ramp tidak ada | 5 | 1 | 3 |
| Guiding block rusak / terputus | 1 | 5 | 1 |
| Lubang / paving lepas | 3 | 4 | 4 |
| Motor parkir / PKL | 3 | 4 | 2 |
| Curb > 20 cm (Permen PUPR) | 4 | 1 | 3 |

Kategori: hijau ≥ 75, kuning 50–74, merah < 50. Routing: pgRouting, biaya tepi = panjang × (1 + α·(100 − S)/100); pemblokir (lebar bebas < 0,6 m untuk kursi roda) = biaya tak hingga.

## Desain basis data

Lihat `db/init.sql`. Tabel: tenants, users, api_keys, segments, reports, images, findings, verifications, segment_scores, tickets, usage_logs. Semua tabel bisnis membawa `tenant_id`; indeks GiST pada kolom `geom`.

## Desain API

| Metode | Endpoint | Fungsi |
| --- | --- | --- |
| POST | /v1/reports | Unggah foto + GPS, kembalikan job_id (202) |
| GET | /v1/jobs/{id} | Status pemrosesan |
| GET | /v1/findings?bbox=&kelas= | Temuan dalam area peta |
| POST | /v1/findings/{id}/verify | Konfirmasi / koreksi temuan |
| GET | /v1/segments/{id}/score?profil= | Skor ruas per profil |
| GET | /v1/scores/tiles/{z}/{x}/{y} | Vector tile skor |
| GET | /v1/route?from=&to=&profil= | Rute aksesibel (GeoJSON) |
| POST | /v1/tickets | Buat tiket |
| PATCH | /v1/tickets/{id} | Perbarui tiket |
| GET | /v1/usage | Pemakaian kuota |
| POST | /v1/webhooks | Daftar webhook |

## Deployment

MVP: satu VPS dengan Docker Compose (API, Redis, worker CPU, PostGIS, MinIO). GEMASTIK: node API terpisah dari node GPU, database terkelola, monitoring Prometheus + Grafana + Sentry, CI/CD GitHub Actions.

## Keamanan dan privasi

Mengikuti UU No. 27/2022 (PDP): blur ganda, gambar asli tidak disimpan, EXIF dibersihkan, RBAC + row-level security, API key di-hash, URL bertanda tangan, rate limit, retensi 90 hari untuk foto tanpa temuan.

## Roadmap

| Fase | Waktu | Isi | Gerbang keluar |
| --- | --- | --- | --- |
| Data dan model | Des 2026 – Jan 2027 | 3.000 foto beranotasi, YOLO baseline | mAP50 ≥ 0,6 |
| Service inti | Feb – Mar 2027 | API, antrean, PostGIS, dashboard | MVP jalan penuh |
| Hackathon + pilot | Apr – Mei 2027 | Demo MVP, pilot 1 kota + relawan | Data pilot siap |
| GEMASTIK 2027 | Jun – Jul 2027 | Verifikasi, tiket, API, proposal | — |
