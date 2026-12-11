from zalobot.loi import im_tin


def ca(sk, **k):
    v = {"nguong_ngay": 100, "nguong_dem": 1000, "thread": ["A", "B"], "tin_cuoi": {"A": 0, "B": 0}, "su_kien": sk}
    return im_tin.chay_ca(dict(v, **k))["canh_bao"]


def kiem(t, gio=10, kn="song", ph="dang_nhap"):
    return {"t": t, "loai": "kiem", "gio": gio, "ket_noi": kn, "phien": ph}


def test_d2_t7_canh_bao_mot_lan_moi_thread_cho_toi_khi_co_tin_moi():
    assert ca([kiem(50), kiem(101), kiem(200)]) == [[101, "A"], [101, "B"]]
    assert ca([kiem(101), {"t": 150, "loai": "tin", "thread": "A"}, kiem(200), kiem(260)]) == [[101, "A"], [101, "B"], [260, "A"]]


def test_d2_t7_nguong_dem_dai_hon_va_khong_canh_bao_khi_mat_ket_noi_hay_phien():
    assert ca([kiem(500, gio=23), kiem(500, gio=3)]) == []
    assert ca([kiem(1100, gio=23)]) == [[1100, "A"], [1100, "B"]]
    assert ca([kiem(500, kn="mat"), kiem(500, ph="dang_xuat")]) == []
