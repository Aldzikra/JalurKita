from pipeline.scoring import KOMPONEN, PROFIL, Temuan, kategori, komponen, penilaian, rincian, skor_foto, skor_semua_profil


def test_foto_bersih_skor_100():
    assert skor_semua_profil([]) == {p: 100 for p in PROFIL}


def test_kalibrasi_kasus_nyata():
    # satu motor parkir ringan masih layak; hambatan berat menutup jalur → tidak layak
    assert kategori(skor_foto([Temuan("motor_parkir", 1, 1.0)], "kursi_roda")) == "aman"
    assert kategori(skor_foto([Temuan("pkl", 1, 1.0), Temuan("motor_parkir", 1, 1.0)], "kursi_roda")) == "sulit"
    assert kategori(skor_foto([Temuan("pkl", 3, 1.0)], "tunanetra")) == "tidak_layak"
    assert kategori(skor_foto([Temuan("lebar_sempit", 3, 1.0)], "kursi_roda")) == "tidak_layak"


def test_skor_adalah_jumlah_komponen():
    t = [Temuan("motor_parkir", 1, 1.0)]
    nilai = komponen(t, "kursi_roda")
    assert set(nilai) == set(KOMPONEN) and sum(m for _, m, _ in KOMPONEN.values()) == 100
    assert skor_foto(t, "kursi_roda") == round(sum(nilai.values()), 1)  # tanpa batas: skor = jumlah
    assert nilai["hambatan"] < 25 and nilai["lebar"] == 30


def test_rincian_menjelaskan_batas_kritis():
    r = rincian([Temuan("pkl", 3, 1.0)])
    t = r["profil"]["tunanetra"]
    assert t["skor"] == 24 and t["batas"] == 24 and "hambatan" in t["alasan_batas"]
    assert t["jumlah"] > t["skor"]  # jumlah komponen dipotong aturan aspek kritis
    assert r["temuan"][0]["komponen"] == "hambatan"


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


def test_alasan_menyebut_komponen_dan_penyebab():
    t = [Temuan("lubang_rusak", 2, 1.0), Temuan("motor_parkir", 2, 1.0)]
    kat, alasan = penilaian(t, skor_semua_profil(t))
    assert kat == "tidak_layak" and "kondisi permukaan" in alasan and "/20" in alasan and "lubang" in alasan
