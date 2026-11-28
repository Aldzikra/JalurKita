"""Tes pipeline CV dengan gambar sintetis dan model ONNX konstan buatan sendiri."""
import os as _os

_os.environ.pop("GEMINI_API_KEY", None)  # tes tidak pernah memanggil Gemini sungguhan


import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper, numpy_helper
from pipeline import cv
from pipeline.cv import Deteksi


def model_konstan(path, nilai: np.ndarray, ukuran_in: int) -> None:
    """ONNX yang selalu mengeluarkan `nilai` (input diabaikan, hanya untuk bentuk antarmuka)."""
    g = helper.make_graph(
        [
            helper.make_node(
                "Constant",
                [],
                ["out"],
                value=numpy_helper.from_array(nilai.astype(np.float32)),
            )
        ],
        "uji",
        [
            helper.make_tensor_value_info(
                "images", TensorProto.FLOAT, [1, 3, ukuran_in, ukuran_in]
            )
        ],
        [helper.make_tensor_value_info("out", TensorProto.FLOAT, list(nilai.shape))],
    )
    onnx.save(
        helper.make_model(g, opset_imports=[helper.make_opsetid("", 17)]), str(path)
    )


@pytest.fixture
def model_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(cv, "MODEL_DIR", str(tmp_path))
    return tmp_path


def test_anonimisasi_menghapus_detail_hanya_di_kotak():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 256, (100, 100, 3), dtype=np.uint8)
    out = cv.anonimisasi(img, [(10, 10, 60, 60)])
    assert out[10:60, 10:60].std() < img[10:60, 10:60].std() / 2  # noise hilang
    assert np.array_equal(out[70:, 70:], img[70:, 70:])  # di luar kotak utuh


def test_tanpa_model_privasi_buram_seluruh_gambar(model_dir):
    img = np.zeros((40, 60, 3), dtype=np.uint8)
    assert cv.kotak_privasi(img) == [(0, 0, 60, 40)]


def test_dekode_yolo_skala_balik_dan_nms():
    # gambar 320x640 (h x w) → r = 1, pad y = 160
    out = np.zeros((4 + 4, 3), dtype=np.float32)
    out[:4, 0] = [100, 200, 40, 20]
    out[4 + 0, 0] = 0.9  # motor_parkir
    out[:4, 1] = [102, 201, 40, 20]
    out[4 + 0, 1] = 0.8  # tumpang tindih → dibuang NMS
    out[:4, 2] = [300, 300, 10, 10]
    out[4 + 2, 2] = 0.1  # di bawah ambang
    det = cv.dekode_yolo(out, 1.0, (0, 160), cv.KELAS_MVP, (320, 640))
    assert len(det) == 1
    assert det[0].kelas == "motor_parkir" and det[0].confidence == pytest.approx(0.9)
    assert det[0].bbox == pytest.approx((80, 30, 120, 50))


def test_deteksi_objek_dengan_model_onnx(model_dir):
    out = np.zeros((1, 8, 2), dtype=np.float32)
    out[0, :4, 0] = [320, 320, 64, 64]  # tengah kanvas 640
    out[0, 4 + 3, 0] = 0.7  # guiding_block
    model_konstan(model_dir / "detector.onnx", out, 640)
    det = cv.deteksi_objek(np.zeros((1280, 1280, 3), dtype=np.uint8))  # r = 0,5
    assert det == [
        Deteksi(
            "guiding_block", pytest.approx((576, 576, 704, 704)), pytest.approx(0.7)
        )
    ]


def test_segmentasi_mask_seukuran_gambar(model_dir):
    logits = np.zeros((1, 19, 4, 4), dtype=np.float32)
    logits[0, cv.KELAS_TROTOAR_CITYSCAPES, 2:, :] = 5  # setengah bawah = trotoar
    model_konstan(model_dir / "segformer.onnx", logits, 512)
    mask = cv.segmentasi_trotoar(np.zeros((30, 50, 3), dtype=np.uint8))
    assert mask.shape == (30, 50) and mask.dtype == np.uint8
    assert set(np.unique(mask)) == {0, 1}
    assert mask[:14].sum() == 0 and mask[16:].all()


def test_skala_dari_guiding_block_atau_fallback():
    assert cv.skala_m_per_px([]) == (cv.M_PER_PX_DEFAULT, True)
    det = [
        Deteksi("guiding_block", (0, 0, 60, 10), 0.9),
        Deteksi("motor_parkir", (0, 0, 500, 10), 0.9),
    ]
    assert cv.skala_m_per_px(det) == (pytest.approx(0.005), False)


def test_lebar_bebas_dikurangi_halangan():
    mask = np.zeros((10, 100), dtype=np.uint8)
    mask[5:, :] = 1
    det = [
        Deteksi("motor_parkir", (0, 0, 30, 10), 0.9),
        Deteksi("lubang_rusak", (50, 0, 90, 10), 0.9),
    ]
    assert cv.lebar_bebas_m(mask, det, 0.01) == pytest.approx(0.7)


def test_proses_gambar_tanpa_model(model_dir):
    anon, hasil = cv.proses_gambar(
        np.random.default_rng(1).integers(0, 256, (64, 64, 3), dtype=np.uint8)
    )
    assert anon.shape == (64, 64, 3)
    assert (
        hasil["estimasi"] is True
        and hasil["deteksi"] == []
        and hasil["jumlah_diburamkan"] == 1
    )


def test_dekode_end2end_plat():
    # (N, 7): batch, x1, y1, x2, y2, kelas, skor; gambar 320x640 → r = 1, pad y = 160
    out = np.array([[0, 100, 200, 140, 220, 0, 0.9], [0, 0, 0, 5, 5, 0, 0.1]], dtype=np.float32)
    det = cv.dekode_end2end(out, 1.0, (0, 160), ["plat"], (320, 640))
    assert det == [Deteksi("plat", pytest.approx((100, 40, 140, 60)), pytest.approx(0.9))]
