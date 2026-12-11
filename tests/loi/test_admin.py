from zalobot.loi import admin

SINH = {"t": 0, "loai": "sinh_ma", "ma": "123456"}


def tin(t, chu="123456", uid="u1", **k):
    return dict({"t": t, "loai": "tin", "uid": uid, "thread_loai": "rieng", "chu": chu, "gio": t * 1000, "msg_id": "m"}, **k)


def xn(t, id="hien", ten="An", cookie=True):
    return {"t": t, "loai": "xac_nhan", "id": id, "ten": ten, "cookie": cookie}


def ca(sk, **k):
    return admin.chay_ca({"bot_uid": "bot", "su_kien": [SINH] + sk})


def test_ad3a_dung_ma_xac_nhan_thanh_admin_va_ma_chi_dung_1_lan():
    r = ca([tin(5), xn(6), tin(7, uid="u2")])
    assert r["admin"] == "u1" and r["ung_vien"] == [None, "u1", None, None]


def test_ad3a_13_dang_khong_thanh_admin_sai_nguoi():
    sk = {
        "het_han": [tin(601)], "nhom": [tin(5, thread_loai="nhom")], "tu_bot": [tin(5, uid="bot")], "uid0": [tin(5, uid="0")],
        "khong_msg_id": [tin(5, msg_id=None)], "msg_id_rong": [tin(5, msg_id="")], "truoc_luc_sinh": [tin(5, gio=-1000)],
        "lan_trong_cau": [tin(5, chu="ma la 123456 nhe")], "sai_ma": [tin(5, chu="654321")],
        "bay_chu_so": [tin(5, chu="1234567")], "so_unicode": [tin(5, chu="١٢٣٤٥٦")], "khong_cookie": [tin(5), xn(6, cookie=False)],
        "id_cu": [tin(5), xn(6, id="cu")], "ten_rong": [tin(5), xn(6, ten="  ")],
    }
    for ten, s in sk.items():
        assert ca(s)["admin"] is None, ten


def test_ad3a_ma_o_nhom_huy_ma_ke_ca_lan_trong_cau():
    r = ca([tin(5, thread_loai="nhom", chu="ai biet ma 123456 khong"), tin(6)])
    assert r["admin"] is None and r["ung_vien"] == [None, None, None]


def test_ad3a_ma_moi_thay_ma_cu_va_bo_ung_vien_cu():
    r = ca([tin(5), {"t": 6, "loai": "sinh_ma", "ma": "222222"}, tin(7), xn(8)])
    assert r["ung_vien"] == [None, "u1", None, None, None] and r["admin"] is None


def test_ad3a_sai_5_lan_khoa_uid_900_giay_dung_ma_van_bi_bo_qua():
    r = ca([tin(t, chu="000000") for t in range(1, 6)] + [tin(10), tin(906), xn(907)])
    assert r["admin"] is None
    r = ca([tin(t, chu="000000") for t in range(1, 6)] + [tin(906, uid="u1"), xn(907)])
    assert r["admin"] is None  # sau 906 mã quá 600 giây: hết hạn
    r = ca([tin(t, chu="000000") for t in range(1, 5)] + [tin(10), xn(11)])
    assert r["admin"] == "u1"


def test_ad3a_30_lan_sai_trong_600_giay_khoa_chung_900_giay():
    sk = [tin(1 + i, chu="000000", uid="u%d" % i) for i in range(30)] + [tin(40, uid="ok"), xn(41)]
    assert ca(sk)["admin"] is None
    sk = [tin(1 + i, chu="000000", uid="u%d" % (i % 20)) for i in range(29)] + [tin(40, uid="ok"), xn(41)]
    assert ca(sk)["admin"] == "ok"


def test_ad3a_ung_vien_qua_600_giay_chua_xac_nhan_thi_bo_va_tu_choi():
    assert ca([tin(5), xn(606)])["admin"] is None
    assert ca([tin(5), {"t": 6, "loai": "tu_choi"}, xn(7)]) == {"admin": None, "ung_vien": [None, "u1", None, None]}


def test_ad3a_sinh_ma_dung_nguon_ngau_nhien_cua_goi():
    assert admin.sinh_ma(lambda n: 42) == "000042" and len(admin.sinh_ma()) == 6
