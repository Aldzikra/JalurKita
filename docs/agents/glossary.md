# Glosarium domain

| Istilah | Arti | Di kode |
| --- | --- | --- |
| Trotoar | Jalur pejalan kaki di sisi jalan | `segments` (ruas trotoar) |
| Ruas | Potongan jalan / trotoar dari OSM way | `segments.id`, `segment_id` |
| Temuan | Satu hasil deteksi pada gambar | `findings` |
| Laporan | Satu unggahan (warga / dashcam / streetview) | `reports` |
| PKL | Pedagang kaki lima yang memakai trotoar | kelas `pkl` |
| Motor parkir | Sepeda motor diparkir di trotoar | kelas `motor_parkir` |
| Guiding block | Ubin pemandu tunanetra: garis = arah, titik = peringatan | kelas `guiding_block` |
| Curb ramp | Landaian dari trotoar ke jalan di penyeberangan | kelas `curb_ramp` |
| Curb | Kanstin / tepi trotoar; maks. 20 cm (Permen PUPR 03/2014) | `curb_tinggi` |
| Lebar bebas | Lebar trotoar yang masih bisa dilalui setelah dikurangi halangan | `lebar_bebas_m` |
| Keparahan | Tingkat masalah 1 (ringan) – 3 (berat) | `keparahan` |
| Profil | Kebutuhan pengguna: `kursi_roda`, `tunanetra`, `lansia` | `PROFIL` |
| Skor | 0–100 per ruas per profil; hijau ≥ 75, kuning 50–74, merah < 50 | `segment_scores` |
| Tenant | Pelanggan (pemda / klien API), data terisolasi | `tenant_id` |
| Relawan | Verifikator manusia untuk temuan berkeyakinan rendah | role `relawan` |
| Tiket | Perintah perbaikan dari pemda ke petugas | `tickets` |

## Standar acuan

- Permen PUPR No. 03/PRT/M/2014: lebar 2,2 m untuk dua orang, landai maks. 1:12, curb ≤ 20 cm, kemiringan melintang 2–4°, ruang bebas vertikal ≥ 2,5 m
- Panduan ITDP Jakarta: zona jalan bebas ≥ 2 m, curb ≤ 15 cm
- Kedua sumber berbeda; sistem memakai Permen PUPR sebagai acuan utama
- UU No. 27/2022 (PDP): dasar aturan privasi
