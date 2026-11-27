"""Pipeline CV: anonimisasi -> segmentasi -> deteksi -> lebar bebas.

Model dimuat dari folder MODEL_DIR (ONNX). Selama model belum dilatih,
fungsi deteksi mengembalikan daftar kosong agar alur end-to-end tetap jalan.
"""
import os
from dataclasses import dataclass

import cv2
import numpy as np

MODEL_DIR = os.getenv("MODEL_DIR", "/models")
KELAS_MVP = ["motor_parkir", "pkl", "lubang_rusak", "guiding_block"]
UBIN_GUIDING_BLOCK_M = 0.30


@dataclass
class Deteksi:
    kelas: str
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 (piksel)
    confidence: float


def anonimisasi(img: np.ndarray, kotak: list[tuple[int, int, int, int]]) -> np.ndarray:
    """Blur area wajah/plat. `kotak` berasal dari detektor wajah & plat."""
    out = img.copy()
    for x1, y1, x2, y2 in kotak:
        roi = out[y1:y2, x1:x2]
        if roi.size:
            out[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (51, 51), 0)
    return out


def segmentasi_trotoar(img: np.ndarray) -> np.ndarray:
    """TODO: ganti dengan SegFormer/SAM 2. Sementara: mask setengah bawah."""
    mask = np.zeros(img.shape[:2], dtype=np.uint8)
    mask[img.shape[0] // 2 :, :] = 1
    return mask


def deteksi_objek(img: np.ndarray) -> list[Deteksi]:
    """TODO: muat {MODEL_DIR}/detector.onnx dengan onnxruntime."""
    path = os.path.join(MODEL_DIR, "detector.onnx")
    if not os.path.exists(path):
        return []
    raise NotImplementedError("Inferensi ONNX belum diimplementasikan")


def lebar_bebas_m(mask: np.ndarray, deteksi: list[Deteksi], m_per_px: float) -> float:
    """Lebar trotoar pada baris tengah mask, dikurangi lebar halangan yang memotongnya."""
    rows = np.where(mask.any(axis=1))[0]
    if len(rows) == 0:
        return 0.0
    y = int(rows[len(rows) // 2])
    cols = np.where(mask[y])[0]
    total_px = cols.max() - cols.min() + 1
    halangan_px = sum(
        d.bbox[2] - d.bbox[0]
        for d in deteksi
        if d.kelas in ("motor_parkir", "pkl") and d.bbox[1] <= y <= d.bbox[3]
    )
    return max(0.0, (total_px - halangan_px) * m_per_px)


def proses_gambar(path: str) -> dict:
    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"gambar tidak terbaca: {path}")
    img = anonimisasi(img, [])  # TODO: kotak dari detektor wajah/plat
    mask = segmentasi_trotoar(img)
    det = deteksi_objek(img)
    m_per_px = 0.01  # TODO: kalibrasi dari ubin guiding block / depth
    return {
        "deteksi": [d.__dict__ for d in det],
        "lebar_bebas_m": round(lebar_bebas_m(mask, det, m_per_px), 2),
    }
