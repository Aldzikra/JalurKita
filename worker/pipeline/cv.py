"""Pipeline CV: anonimisasi -> segmentasi -> deteksi -> lebar bebas.

Model ONNX dimuat dari MODEL_DIR:
- wajah.onnx      YuNet (opencv_zoo, face_detection_yunet_2023mar.onnx)
- plat.onnx       YOLOv9 plat nomor end2end (open-image-models, MIT), satu kelas
- detector.onnx   YOLO ekspor ultralytics, kelas = KELAS_MVP
- segformer.onnx  SegFormer Cityscapes (logits 1xCxhxw), kelas 1 = sidewalk

Bila model belum ada, alur tetap jalan: anonimisasi memburamkan seluruh gambar
(fail-safe privasi), segmentasi memakai placeholder, deteksi kosong.
"""

import os
from dataclasses import asdict, dataclass
from functools import cache

import cv2
import numpy as np
import onnxruntime as ort

MODEL_DIR = os.getenv("MODEL_DIR", "/models")
KELAS_MVP = ["motor_parkir", "pkl", "lubang_rusak", "guiding_block"]
UBIN_GUIDING_BLOCK_M = 0.30
M_PER_PX_DEFAULT = 0.01
KELAS_TROTOAR_CITYSCAPES = 1
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass
class Deteksi:
    kelas: str
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 (piksel)
    confidence: float


def _model(nama: str) -> str | None:
    path = os.path.join(MODEL_DIR, nama)
    return path if os.path.exists(path) else None


@cache
def _sesi(path: str) -> ort.InferenceSession:
    return ort.InferenceSession(path, providers=["CPUExecutionProvider"])


# ---------- anonimisasi ----------


def anonimisasi(img: np.ndarray, kotak: list[tuple[int, int, int, int]]) -> np.ndarray:
    """Buramkan area wajah/plat: kecilkan ke ≤ 8 px lalu besarkan lagi (tidak bisa dibaca)."""
    out = img.copy()
    for x1, y1, x2, y2 in kotak:
        roi = out[y1:y2, x1:x2]
        if roi.size:
            h, w = roi.shape[:2]
            s = min(1.0, 8 / max(h, w))
            kecil = cv2.resize(
                roi,
                (max(1, round(w * s)), max(1, round(h * s))),
                interpolation=cv2.INTER_AREA,
            )
            out[y1:y2, x1:x2] = cv2.resize(
                kecil, (w, h), interpolation=cv2.INTER_LINEAR
            )
    return out


def privasi_presisi() -> bool:
    """True bila model wajah & plat ada; tanpa keduanya seluruh foto diburamkan (fail-safe)."""
    return bool(_model("wajah.onnx") and _model("plat.onnx"))


def kotak_privasi(img: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Kotak wajah + plat. Tanpa salah satu model → seluruh gambar (fail-safe)."""
    h, w = img.shape[:2]
    wajah_path, plat_path = _model("wajah.onnx"), _model("plat.onnx")
    if not (wajah_path and plat_path):
        return [(0, 0, w, h)]
    yunet = cv2.FaceDetectorYN.create(wajah_path, "", (w, h), 0.6)
    _, wajah = yunet.detect(img)
    kotak = [
        (x, y, x + bw, y + bh)
        for x, y, bw, bh in (wajah[:, :4] if wajah is not None else [])
    ]
    kotak += [d.bbox for d in _yolo(_sesi(plat_path), img, ["plat"], conf=0.25)]
    # bulatkan keluar + potong ke batas gambar agar slicing aman
    return [
        (
            max(0, int(x1)),
            max(0, int(y1)),
            min(w, int(np.ceil(x2))),
            min(h, int(np.ceil(y2))),
        )
        for x1, y1, x2, y2 in kotak
    ]


# ---------- YOLO ----------


def letterbox(
    img: np.ndarray, ukuran: int = 640
) -> tuple[np.ndarray, float, tuple[int, int]]:
    """Resize dengan rasio tetap + padding abu-abu → tensor NCHW RGB 0..1."""
    h, w = img.shape[:2]
    r = ukuran / max(h, w)
    nw, nh = round(w * r), round(h * r)
    px, py = (ukuran - nw) // 2, (ukuran - nh) // 2
    kanvas = np.full((ukuran, ukuran, 3), 114, dtype=np.uint8)
    kanvas[py : py + nh, px : px + nw] = cv2.resize(
        img, (nw, nh), interpolation=cv2.INTER_LINEAR
    )
    x = (
        cv2.cvtColor(kanvas, cv2.COLOR_BGR2RGB)
        .transpose(2, 0, 1)[None]
        .astype(np.float32)
        / 255
    )
    return x, r, (px, py)


def dekode_yolo(
    out: np.ndarray,
    r: float,
    pad: tuple[int, int],
    kelas: list[str],
    ukuran_img: tuple[int, int],
    conf: float = 0.25,
    iou: float = 0.45,
) -> list[Deteksi]:
    """Keluaran ultralytics (4+nc, N): cx, cy, w, h, skor kelas → Deteksi di koordinat gambar asli."""
    pred = out.T
    skor_kelas = pred[:, 4:]
    ids = skor_kelas.argmax(1)
    skor = skor_kelas[np.arange(len(pred)), ids]
    pilih = skor >= conf
    pred, ids, skor = pred[pilih], ids[pilih], skor[pilih]
    if not len(pred):
        return []
    cx, cy, bw, bh = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
    x1 = (cx - bw / 2 - pad[0]) / r
    y1 = (cy - bh / 2 - pad[1]) / r
    xywh = np.stack([x1, y1, bw / r, bh / r], 1)
    keep = cv2.dnn.NMSBoxesBatched(
        xywh.tolist(), skor.tolist(), ids.tolist(), conf, iou
    )
    h, w = ukuran_img
    hasil = []
    for i in np.array(keep).flatten():
        bx, by, bw_, bh_ = xywh[i]
        bbox = (
            float(np.clip(bx, 0, w)),
            float(np.clip(by, 0, h)),
            float(np.clip(bx + bw_, 0, w)),
            float(np.clip(by + bh_, 0, h)),
        )
        hasil.append(Deteksi(kelas[ids[i]], bbox, float(skor[i])))
    return hasil


def _yolo(
    sesi: ort.InferenceSession, img: np.ndarray, kelas: list[str], conf: float = 0.25
) -> list[Deteksi]:
    ukuran = sesi.get_inputs()[0].shape[-1]
    x, r, pad = letterbox(img, ukuran if isinstance(ukuran, int) else 640)
    out = sesi.run(None, {sesi.get_inputs()[0].name: x})[0]
    if out.ndim == 2 and out.shape[1] == 7:  # ekspor end2end (NMS di dalam model)
        return dekode_end2end(out, r, pad, kelas, img.shape[:2], conf)
    return dekode_yolo(out[0], r, pad, kelas, img.shape[:2], conf)


def dekode_end2end(
    out: np.ndarray,
    r: float,
    pad: tuple[int, int],
    kelas: list[str],
    ukuran_img: tuple[int, int],
    conf: float = 0.25,
) -> list[Deteksi]:
    """Keluaran (N, 7): batch, x1, y1, x2, y2, id kelas, skor (mis. open-image-models YOLOv9)."""
    h, w = ukuran_img
    hasil = []
    for _, x1, y1, x2, y2, k, skor in out:
        if skor < conf:
            continue
        bbox = (
            float(np.clip((x1 - pad[0]) / r, 0, w)),
            float(np.clip((y1 - pad[1]) / r, 0, h)),
            float(np.clip((x2 - pad[0]) / r, 0, w)),
            float(np.clip((y2 - pad[1]) / r, 0, h)),
        )
        hasil.append(Deteksi(kelas[int(k)], bbox, float(skor)))
    return hasil


def deteksi_objek(img: np.ndarray) -> list[Deteksi]:
    path = _model("detector.onnx")
    return _yolo(_sesi(path), img, KELAS_MVP) if path else []


# ---------- segmentasi ----------


def segmentasi_trotoar(img: np.ndarray) -> np.ndarray:
    """Mask biner trotoar seukuran gambar. Tanpa model: setengah bawah (placeholder)."""
    h, w = img.shape[:2]
    path = _model("segformer.onnx")
    if not path:
        mask = np.zeros((h, w), dtype=np.uint8)
        mask[h // 2 :, :] = 1
        return mask
    sesi = _sesi(path)
    rgb = (
        cv2.cvtColor(cv2.resize(img, (512, 512)), cv2.COLOR_BGR2RGB).astype(np.float32)
        / 255
    )
    x = ((rgb - IMAGENET_MEAN) / IMAGENET_STD).transpose(2, 0, 1)[None]
    logits = sesi.run(None, {sesi.get_inputs()[0].name: x})[0][0]
    kecil = (logits.argmax(0) == KELAS_TROTOAR_CITYSCAPES).astype(np.uint8)
    return cv2.resize(kecil, (w, h), interpolation=cv2.INTER_NEAREST)


# ---------- skala & lebar ----------


def skala_m_per_px(deteksi: list[Deteksi]) -> tuple[float, bool]:
    """(meter/piksel, estimasi). Dari lebar bbox guiding block = 1 ubin 30 cm; tanpa itu konstanta."""
    # ponytail: anggap lebar bbox = lebar satu ubin dan abaikan perspektif;
    # ganti dengan homografi / depth monokular bila akurasi lebar kurang
    lebar = [
        d.bbox[2] - d.bbox[0]
        for d in deteksi
        if d.kelas == "guiding_block" and d.bbox[2] > d.bbox[0]
    ]
    if not lebar:
        return M_PER_PX_DEFAULT, True
    return UBIN_GUIDING_BLOCK_M / float(np.median(lebar)), False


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


def proses_gambar(img: np.ndarray) -> tuple[np.ndarray, dict]:
    """Gambar asli → (gambar teranonimisasi, hasil). Analisis hanya memakai gambar teranonimisasi."""
    kotak = kotak_privasi(img)
    anon = anonimisasi(img, kotak)
    mask = segmentasi_trotoar(anon)
    det = deteksi_objek(anon)
    m_per_px, estimasi = skala_m_per_px(det)
    return anon, {
        "deteksi": [asdict(d) for d in det],
        "lebar_bebas_m": round(lebar_bebas_m(mask, det, m_per_px), 2),
        "m_per_px": m_per_px,
        "estimasi": estimasi,
        "jumlah_diburamkan": len(kotak),
        "model_deteksi": _model("detector.onnx") is not None,
        "ukuran": list(img.shape[:2]),  # [tinggi, lebar] untuk menggambar bbox di klien
    }
