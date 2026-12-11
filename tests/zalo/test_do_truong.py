import json

from tests.helpers import tam
from zalobot.loi import db as kho
from zalobot.zalo import cau, do_truong

ENV = {"ZALOBOT_THREAD_THU": "7000123456"}


def mo():
    return kho.DB(tam() / "d.db"), cau.FakeBridge("1000")


def test_d1_17_gui_ma_giu_cli_khi_zalo_doi_lai_dung_cli():
    db, c = mo()
    kq = do_truong.chay("gui_ma", "7000123456", c, db, ENV, lambda: 1.7e9, gio_cho=1)
    assert kq["ket_qua"] == "ok" and kq["giu_ma"] is True and kq["cli_gui"] == kq["cli_doi"] and kq["co_msg_id"]
    assert [x[3] for x in c.da_gui] == kq["cli_gui"] and len(kq["cli_gui"]) == 2


def test_d1_17_gui_ma_phat_hien_zalo_khong_giu_cli():
    db, c = mo()
    c.dui_lai = False
    t = {"n": 0}

    def dong():
        t["n"] += 5
        return 1.7e9 + t["n"]

    kq = do_truong.chay("gui_ma", "7000123456", c, db, ENV, dong, gio_cho=30)
    assert kq["giu_ma"] is False and kq["ket_qua"] == "khong_ro"


def test_d1_17_gui_ma_ghi_so_truoc_khi_gui_va_tin_dui_khop_la_bot():
    db, c = mo()
    do_truong.chay("gui_ma", "7000123456", c, db, ENV, lambda: 1.7e9, gio_cho=1)
    dong = db.cac_hang("SELECT trang_thai FROM so_gui")
    assert [d[0] for d in dong] == ["da_gui", "da_gui"]
    assert db.hang("SELECT COUNT(*) FROM tin WHERE tay=1")[0] == 0


def test_d1_17_ket_qua_khong_chua_chu_tin_uid_tho_hay_khoa():
    db, c = mo()
    c.dat_phien(cookie="COOKIE-BI-MAT", imei="IMEI-BI-MAT")
    chu = json.dumps(do_truong.chay("gui_ma", "7000123456", c, db, ENV, lambda: 1.7e9, gio_cho=1))
    for x in ("7000123456", "thu ma", "COOKIE-BI-MAT", "IMEI-BI-MAT", "1000"):
        assert x not in chu
    assert do_truong.che("7000123456") == "****3456"


def test_d1_17_gui_loi_thi_ket_qua_loi_va_dong_so_hong():
    db, c = mo()
    c.hong = True
    kq = do_truong.chay("gui_ma", "7000123456", c, db, ENV, lambda: 1.7e9, gio_cho=1)
    assert kq["ket_qua"] == "loi" and db.hang("SELECT COUNT(*) FROM so_gui WHERE trang_thai='hong'")[0] == 2


def test_d1_17_anh_png_nho_hop_le_duoi_50kb():
    png = do_truong.anh_png_nho()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) < 50_000


def test_d1_17_ghi_ket_qua_quyen_600_va_noi_them():
    p = tam() / "tham-do.md"
    do_truong.ghi_ket_qua(p, {"phep": "tim", "ket_qua": "ok"}, "2026-12-05 10:00")
    do_truong.ghi_ket_qua(p, {"phep": "anh", "ket_qua": "loi"}, "2026-12-05 10:01")
    assert p.read_text().count("- 2026-12-05") == 2 and oct(p.stat().st_mode & 0o777) == "0o600"


class GoiGia(cau.FakeBridge):
    def __init__(self, tra):
        super().__init__("1000")
        self.tra, self.goi_ds = tra, []

    def goi(self, loai, duong, tham=None, **them):
        self.goi_ds.append((loai, duong, tham, them))
        return self.tra


def test_d1_17_tim_dung_tham_so_reaction_va_ket_qua_theo_error_code():
    db = kho.DB(tam() / "t.db")
    db.dat_pham_vi("moi_tin")
    db.luu_tin(dict(msg_id="555", thread="7000123456", uid="9", chu="x", gio=5, loai="rieng", cli_msg_id="777"))
    c = GoiGia({"ok": True, "ma": 0})
    kq = do_truong.chay("tim", "7000123456", c, db, ENV, lambda: 1.7e9)
    loai, duong, tham, _ = c.goi_ds[0]
    assert kq["ket_qua"] == "ok" and (loai, duong) == ("reaction", "/api/message/reaction") and tham["toid"] == "7000123456"
    assert json.loads(tham["react_list"][0]["message"])["rMsg"][0] == {"gMsgID": 555, "cMsgID": 777, "msgType": 1}
    assert do_truong.chay("tim", "7000123456", GoiGia({"ok": True, "ma": 114}), db, ENV, lambda: 1.7e9)["ket_qua"] == "loi"


def test_d1_17_tim_chua_co_tin_thi_bao_loi_khong_goi():
    db = kho.DB(tam() / "t.db")
    c = GoiGia({"ok": True, "ma": 0})
    assert do_truong.chay("tim", "7000123456", c, db, ENV, lambda: 1.7e9)["ma_loi"] == "chua_co_tin_moi_nhat" and c.goi_ds == []


def test_d1_17_trich_va_anh_goi_dung_duong():
    db = kho.DB(tam() / "t.db")
    db.dat_pham_vi("moi_tin")
    db.luu_tin(dict(msg_id="555", thread="7000123456", uid="9", chu="x", gio=5, loai="rieng", cli_msg_id="777"))
    c = GoiGia({"ok": True, "ma": 0})
    assert do_truong.chay("trich", "7000123456", c, db, ENV, lambda: 1.7e9)["ket_qua"] == "ok"
    assert c.goi_ds[0][1] == "/api/message/quote" and c.goi_ds[0][2]["qmsgId"] == "555"
    c2 = GoiGia({"ok": True, "ma": 0, "du_lieu": {"data": {"photoId": "p", "normalUrl": "u", "hdUrl": "h", "thumbUrl": "t"}}})
    assert do_truong.chay("anh", "7000123456", c2, db, ENV, lambda: 1.7e9)["ket_qua"] == "ok"
    assert [x[1] for x in c2.goi_ds] == ["/api/message/photo_original/upload", "/api/message/photo_original/send"]
