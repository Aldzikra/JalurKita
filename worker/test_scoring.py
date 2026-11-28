from pipeline.scoring import PROFIL, Temuan, kategori, penilaian, skor_foto, skor_semua_profil


def test_foto_bersih_skor_100():
    assert skor_semua_profil([]) == {p: 100 for p in PROFIL}


def test_tidak_lagi_hitam_putih():
    # satu motor parkir ringan masih layak, bukan langsung 0 seperti rumus lama
    assert kategori(skor_foto([Temuan("motor_parkir", 1, 1.0)], "kursi_roda")) == "aman"
    assert kategori(skor_foto([Temuan("motor_parkir", 2, 1.0)], "kursi_roda")) == "perhatian"
    assert kategori(skor_foto([Temuan("pkl", 3, 1.0)], "kursi_roda")) == "sulit"
    assert kategori(skor_foto([Temuan("lebar_sempit", 3, 1.0), Temuan("pkl", 3, 1.0)], "kursi_roda")) == "tidak_layak"


def test_konstruksi_dan_sampah_menurunkan_skor():
    assert skor_foto([Temuan("konstruksi", 2, 1.0)], "umum") < 75
    assert skor_foto([Temuan("sampah", 2, 1.0)], "tunanetra") < 75


def test_trotoar_sempit_lebih_berat_untuk_kursi_roda_daripada_umum():
    t = [Temuan("lebar_sempit", 3, 1.0)]
    assert skor_foto(t, "kursi_roda") < skor_foto(t, "umum")


def test_fasilitas_tidak_dihukum():
    assert skor_foto([Temuan("guiding_block", 1, 0.9), Temuan("curb_ramp", 1, 0.9)], "tunanetra") == 100


def test_confidence_rendah_menurunkan_penalti():
    assert skor_foto([Temuan("pkl", 3, 0.6)], "umum") > skor_foto([Temuan("pkl", 3, 1.0)], "umum")


def test_kategori_empat_tingkat():
    assert [kategori(s) for s in (80, 60, 30, 10)] == ["aman", "perhatian", "sulit", "tidak_layak"]


def test_trotoar_tinggi_tanpa_ramp_sulit_diakses_walau_penalti_kecil():
    # label pelapor (confidence 0,6): penaltinya kecil, tetapi kursi roda tetap tidak bisa lewat
    t = [Temuan("curb_tinggi", 2, 0.6)]
    skor = skor_semua_profil(t)
    assert skor["kursi_roda"] <= 49 and kategori(skor["kursi_roda"]) == "sulit"
    assert skor["umum"] > 49  # pejalan kaki umum masih bisa naik
    kat, alasan = penilaian(t, skor)
    assert kat == "sulit" and "terlalu tinggi" in alasan and "kursi roda" in alasan


def test_penilaian_aman_menyebut_fasilitas():
    t = [Temuan("guiding_block", 1, 1.0)]
    kat, alasan = penilaian(t, skor_semua_profil(t))
    assert kat == "aman" and "guiding block" in alasan
