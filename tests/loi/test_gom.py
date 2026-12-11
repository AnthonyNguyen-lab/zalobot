from zalobot.loi import gom

TH = {"A": {"loai": "nhom", "nghe": True, "phien": "bat", "quyen": ["tl"]}, 
      "B": {"loai": "rieng", "nghe": True, "phien": "bat", "quyen": ["tl"]}}


def ca(su_kien, het=1000, admin="ad", thread=None, bat_dau=100):
    return gom.chay_ca({"bat_dau": bat_dau, "admin": admin, "bot_uid": "bot", "thread": thread or TH, "su_kien": su_kien, "het": het})


def tin(t, th="A", m="m", uid="u", **k):
    return dict({"t": t, "loai": "tin", "thread": th, "msg_id": m, "uid": uid, "gio": t * 1000}, **k)


def test_d2_gom_lo_30_giay_tu_tin_dau_gom_ba_tin_mot_lo():
    r = ca([tin(110, m="1"), tin(120, m="2"), tin(139, m="3"), tin(141, m="4"), {"t": 160, "loai": "xong", "thread": "A"}])
    assert [(x["msg_ids"], x["chay"]) for x in r["lo"]] == [(["1", "2", "3"], 140), (["4"], 171)]


def test_d2_gom_lo_ly_do_bo_theo_thu_tu_kiem():
    sk = [tin(110, m="cu", gio=1), tin(111, m="ll", lay_lai=True), tin(112, m="nb", uid="bot"), tin(113, m="kn", th="Z"),
          tin(114, m="ok", uid="u")]
    sk[0]["gio"] = 10  # giờ server cũ hơn bat_dau - 60
    r = ca(sk)
    assert r["bo"] == {"cu": "cu", "ll": "lay_lai", "nb": "nick_bot", "kn": "khong_nghe"} and r["lo"][0]["msg_ids"] == ["ok"]


def test_d2_gom_lo_chua_admin_khong_lo():
    r = ca([tin(110)], admin=None)
    assert r["lo"] == [] and r["bo"] == {"m": "chua_admin"}
    r = ca([tin(110), {"t": 120, "loai": "dat_admin", "uid": "ad"}, tin(125, m="n")], admin=None)
    assert r["bo"] == {"m": "chua_admin"} and r["lo"][0]["msg_ids"] == ["n"]


def test_d2_t1_t5_tin_tay_huy_lo_dang_gom_va_tin_sau_van_chay():
    r = ca([tin(110, m="1"), tin(115, m="t", uid="bot", tay=True), tin(200, m="2")])
    assert r["bo"] == {"1": "tin_tay", "t": "tay"} and [x["msg_ids"] for x in r["lo"]] == [["2"]]


def test_d2_gom_lo_phien_tat_va_dung():
    r = ca([tin(110, m="1"), {"t": 112, "loai": "tat_phien", "thread": "A"}, tin(113, m="2", th="B"), {"t": 114, "loai": "dung"},
            tin(120, m="3", th="B"), {"t": 130, "loai": "chay_lai"},
            {"t": 135, "loai": "bat_phien", "thread": "A"}, tin(140, m="4")])
    r2 = ca([{"t": 105, "loai": "tat_phien", "thread": "A"}, tin(110, m="x"),
             {"t": 120, "loai": "bat_phien", "thread": "A"}, tin(130, m="y")])
    assert r2["bo"] == {"x": "phien_tat"} and [x["msg_ids"] for x in r2["lo"]] == [["y"]]
    assert r["bo"] == {"1": "phien_tat", "2": "dung", "3": "dung"} and [x["msg_ids"] for x in r["lo"]] == [["4"]]


def test_d2_tran_3_va_lo_som_chay_truoc():
    th = {k: dict(TH["A"]) for k in "ABCDE"}
    r = ca([tin(110 + i, th=k, m=k) for i, k in enumerate("ABCDE")], thread=th, het=300)
    assert [(x["thread"], x["chay"]) for x in r["lo"]] == [("A", 140), ("B", 141), ("C", 142)]
    r = ca([tin(110 + i, th=k, m=k) for i, k in enumerate("ABCDE")] + [{"t": 200, "loai": "xong", "thread": "A"}], thread=th, het=300)
    assert [(x["thread"], x["chay"]) for x in r["lo"]][3:] == [("D", 200)]


def test_d2_lo_cho_qua_600_giay_bi_bo_va_hien_o_bo_lo():
    th = {k: dict(TH["A"]) for k in "ABCD"}
    sk = [tin(110, th="A", m="a"), tin(111, th="B", m="b"), tin(112, th="C", m="c"), tin(113, th="D", m="d")]
    r = ca(sk, thread=th, het=900)
    assert r["bo"]["d"] == "qua_cu" and r["bo_lo"][0]["thread"] == "D" and r["bo_lo"][0]["ly_do"] == "qua_cu"


def test_d2_ba_loi_lien_nghi_300_giay_ok_dat_lai_dem():
    xong = lambda t, k: {"t": t, "loai": "xong", "thread": "A", "ket_qua": k}
    sk = [tin(110, m="1"), xong(150, "loi"), tin(160, m="2"), xong(200, "timeout"), tin(210, m="3"), xong(250, "loi"),
          tin(260, m="4")]
    r = ca(sk, het=700)
    assert [x["chay"] for x in r["lo"]] == [140, 190, 240, 550]
    sk2 = [tin(110, m="1"), xong(150, "loi"), tin(160, m="2"), xong(200, "ok"), tin(210, m="3"), xong(250, "loi"), tin(260, m="4")]
    assert [x["chay"] for x in ca(sk2, het=700)["lo"]] == [140, 190, 240, 290]


def test_d2_han_muc_nghi_toan_bot_900_giay_va_bao_admin_moi_gio_mot_lan():
    th = {k: dict(TH["A"]) for k in "AB"}
    xong = lambda t, k, ket: {"t": t, "loai": "xong", "thread": k, "ket_qua": ket}
    sk = [tin(110, th="A", m="1"), xong(150, "A", "han_muc"), tin(800, th="B", m="2"), tin(2000, th="A", m="3"),
          xong(2100, "A", "han_muc"), tin(5000, th="A", m="5"), xong(5040, "A", "han_muc")]
    r = ca(sk, thread=th, het=6000)
    assert r["lo"][1]["chay"] == 1050 and r["bao_admin"] == [150, 5040]
