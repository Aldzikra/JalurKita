# ML: dataset dan pelatihan

1. Kumpulkan foto trotoar (target awal 3.000 gambar dari 2 kota), blur wajah/plat sebelum diunggah ke alat anotasi.
   Untuk bootstrap: `MAPILLARY_TOKEN=... make dataset-buahbatu` (foto Mapillary CC BY-SA sekitar Buahbatu →
   `data/raw/buahbatu/` + `metadata.csv` berisi atribusi). Jangan memakai Google Images/Street View/Earth:
   syarat layanannya melarang scraping dan pembuatan dataset turunan.
2. Anotasi di Roboflow atau CVAT dengan kelas di `configs/dataset.yaml`, ekspor format YOLO ke `data/`.
3. Latih: `python scripts/train.py --epochs 100`
4. Model ONNX hasil ekspor disalin ke `models/detector.onnx` dan dipakai worker.

Model lain yang dibaca worker dari `models/` (tidak di-commit):

| File | Isi | Tanpa file ini |
| --- | --- | --- |
| `wajah.onnx` | YuNet, `face_detection_yunet_2023mar.onnx` dari opencv_zoo | seluruh gambar diburamkan |
| `plat.onnx` | YOLO (ekspor ultralytics) satu kelas plat nomor | seluruh gambar diburamkan |
| `segformer.onnx` | SegFormer Cityscapes, input 512, kelas 1 = sidewalk | mask placeholder setengah bawah |
| `detector.onnx` | YOLO kelas `configs/dataset.yaml` | tidak ada deteksi |

Data publik untuk bootstrap: Project Sidewalk tags (github.com/ProjectSidewalk/sidewalk-tagger-ai), RDD2022 (kerusakan jalan; tidak memuat Indonesia).
