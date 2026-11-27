from pipeline.scoring import Temuan, kategori, skor_ruas


def test_ruas_bersih_skor_100():
    assert skor_ruas([], 100, "kursi_roda") == 100


def test_guiding_block_lebih_berat_untuk_tunanetra():
    t = [Temuan("guiding_block", 3, 0.9)]
    assert skor_ruas(t, 100, "tunanetra") < skor_ruas(t, 100, "kursi_roda")


def test_kategori():
    assert kategori(80) == "hijau"
    assert kategori(60) == "kuning"
    assert kategori(10) == "merah"
