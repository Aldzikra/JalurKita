# Ide dan latar belakang

## Target kompetisi

- **GEMASTIK 2027** (GEMASTIK XIX 2026 sudah final di Binus, Nov 2026). Cabang kandidat: Pengembangan Perangkat Lunak, Kota Cerdas, Bisnis TIK. Tema panduan sebelumnya menekankan kemandirian bangsa.
- **Hackathon** (2026–2027) sebagai uji demo dan pitch.

## Alasan bentuk service

Juri menilai masalah nyata, pengguna jelas, model bisnis, dan skalabilitas. Karena itu proyek dibangun sebagai SaaS + API multi-tenant dengan metering, bukan aplikasi tunggal.

## Proses seleksi ide

1. Ide CV fullstack umum: grading buah, smart parking, absensi wajah, monitoring lalu lintas, visual search, deteksi penyakit tanaman, analitik ritel, VLM inspeksi, pose estimation.
2. Disaring ke service: AgriScan, Visual QC UMKM, Smart CCTV Analytics, Waste Sorting, Road Damage Reporting.
3. Agrikultur dinilai sudah jenuh di kompetisi; smart city masih jarang. Kandidat smart city: CityEye (analitik CCTV), crowdsourced road damage, flood watch, waste enforcement, **accessible city audit**.
4. **Terpilih: Accessible City Audit → JalurKita.** Alasan: jarang digarap, dampak sosial jelas (disabilitas, lansia), selaras isu kota inklusif, dan belum ada dataset trotoar Indonesia (peluang kebaruan).

## Klaim kebaruan (dari riset literatur)

1. Dataset trotoar Indonesia berlabel pertama (PKL, motor parkir, guiding block, curb ramp), dipetakan ke Permen PUPR 03/2014
2. Audit kepatuhan regulasi, terutama "lebar bebas" setelah dikurangi okupasi
3. Skor dan rute per jenis disabilitas, termasuk tunanetra
4. Data segar dari HP warga dengan blur on-device dan saluran ke tiket pemda

Periksa konferensi IEEE Indonesia (ICITEE, ISRITI) sebelum mengklaim "yang pertama".
