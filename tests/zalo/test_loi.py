import itertools
import random

import pytest

from tests.helpers import tam
from zalobot.loi import db as kho, so_tin, vong
from zalobot.zalo import cau


def mo(ten="a.db"):
    return kho.DB(tam() / ten)


def tin(thread, mid, chu="x", gio=1, **k):
    return dict(thread=thread, msg_id=mid, uid="u", chu=chu, gio=gio, loai="rieng", **k)


def test_d1_08_da_bat_chi_luu_thread_trong_danh_sach():
    db = mo()
    db.bat_chat("a")
    v = vong.Vong(db, cau.FakeBridge())
    assert [v.luu(tin("a", "1")), v.luu(tin("b", "2")), v.luu(tin("b", "3"))] == ["luu", "dem", "dem"]
    assert db.msg_id_co_chu() == ["1"] and db.dem_khong_luu() == {"b": 2}


def test_d1_08_moi_tin_luu_het_dem_rong():
    db = mo()
    db.dat_pham_vi("moi_tin")
    v = vong.Vong(db, cau.FakeBridge())
    v.luu(tin("a", "1"))
    v.luu(tin("b", "2"))
    assert db.msg_id_co_chu() == ["1", "2"] and db.dem_khong_luu() == {}


def test_d1_08_doi_pham_vi_co_hieu_luc_tu_tin_ke():
    db = mo()
    v = vong.Vong(db, cau.FakeBridge())
    assert v.luu(tin("a", "1")) == "dem"
    db.dat_pham_vi("moi_tin")
    assert v.luu(tin("a", "2")) == "luu"


def test_tin_trung_msg_id_luu_mot_lan():
    db = mo()
    db.dat_pham_vi("moi_tin")
    v = vong.Vong(db, cau.FakeBridge())
    assert [v.luu(tin("a", "1")), v.luu(tin("a", "1"))] == ["luu", "trung"]
    assert db.so_tin() == 1


def test_pham_vi_la_gia_tri_la_bi_tu_choi():
    db = mo()
    with pytest.raises(ValueError):
        db.dat_pham_vi("het")
    assert db.pham_vi() == "da_bat"


def test_db_quyen_600():
    p = tam() / "q.db"
    kho.DB(p)
    assert oct(p.stat().st_mode & 0o777) == "0o600"


def test_sql_tham_so_khong_bi_chen():
    db = mo()
    db.bat_chat("a'); DROP TABLE tin;--")
    assert db.so_tin() == 0 and "a'); DROP TABLE tin;--" in db.da_bat()


def test_chuan_hoa_nfc_khoang_trang_chu_thuong():
    assert so_tin.chuan_hoa("  He\u0301  L\u00d4\n\tx ") == so_tin.chuan_hoa("h\u00e9 l\u00f4 x") == "h\u00e9 l\u00f4 x"


def test_d1_09_cap_id_tang_ngat_va_qua_khoi_dong_lai():
    c = so_tin.CapId(5)
    assert [c.cap(1), c.cap(1), c.cap(2)] == [1000, 1001, 2000]
    assert so_tin.CapId(2000).cap(1) == 2001


def test_cap_id_ngau_nhien_thoa_hinh_dang():
    rnd = random.Random(7)
    for _ in range(200):
        dh = [rnd.randrange(0, 8 * 10**12) for _ in range(6)]
        lon = rnd.randrange(0, 10**15)
        ids, c = [], so_tin.CapId(lon)
        ids = [c.cap(m) for m in dh]
        assert ids[0] > lon and all(b > a for a, b in itertools.pairwise(ids)) and max(ids) <= 2**53 - 1
        for i, (m, v) in enumerate(zip(dh, ids)):
            assert v >= m * 1000 and v <= max(m * 1000 + 999, (ids[i - 1] if i else lon) + 1)


def test_d1_09_khop_theo_cli_va_msg_id():
    s = so_tin.SoTin(mo())
    s.ghi_so("a", "11", "xin chào", 1000)
    assert s.khop("a", "khác hẳn", 11, "m", 999999) == "bot"
    s.gui_xong("11", "da_gui", "m9")
    assert s.khop("a", "khác", None, "m9", 5) == "bot"
    assert s.khop("a", "khác", 77, "m8", 5) == "tay"


def test_d1_09_khop_theo_chu_trong_60_giay_va_hong_khong_dung():
    s = so_tin.SoTin(mo())
    s.ghi_so("a", "1", "Xin  Chào", 1000)
    assert s.khop("a", "xin chào", None, "x", 61000) == "bot"
    assert s.khop("a", "xin chào", None, "x", 61001) == "tay"
    assert s.khop("b", "xin chào", None, "x", 2000) == "tay"
    s.gui_xong("1", "hong")
    assert s.khop("a", "xin chào", None, "x", 2000) == "tay"


def test_d1_09_cli_la_cua_dong_hong_thi_khong_khop_theo_chu():
    s = so_tin.SoTin(mo())
    s.ghi_so("a", "1", "abc", 1000)
    s.gui_xong("1", "hong")
    s.ghi_so("a", "2", "abc", 1000)
    assert s.khop("a", "abc", 1, "z", 1500) == "tay"
    assert s.khop("a", "abc", 9, "z", 1500) == "bot"


def test_chua_ro_chi_dung_trong_60_giay_dong_khong_bi_tieu():
    s = so_tin.SoTin(mo())
    s.ghi_so("a", "1", "abc", 1000)
    s.gui_xong("1", "chua_ro")
    assert s.khop("a", "zzz", 1, "m", 61000) == "bot"
    assert s.khop("a", "zzz", 1, "m", 61001) == "tay"
    assert s.khop("a", "abc", None, "m", 2000) == "bot"
    assert s.khop("a", "abc", None, "m", 2001) == "bot"


def test_d1_09_so_song_qua_khoi_dong_lai():
    p = tam() / "s.db"
    so_tin.SoTin(kho.DB(p)).ghi_so("a", "1", "abc", 1000)
    assert so_tin.SoTin(kho.DB(p)).khop("a", "x", 1, "m", 1) == "bot"


def test_vong_danh_dau_tin_tay_cua_nick_bot():
    db = mo()
    db.dat_pham_vi("moi_tin")
    v = vong.Vong(db, cau.FakeBridge())
    v.so.ghi_so("a", "7", "bot nói", 1000)
    v.luu(tin("a", "m1", "bot nói", 1500, la_nick_bot=True, cli_msg_id="7"))
    v.luu(tin("a", "m2", "người gõ", 1600, la_nick_bot=True, cli_msg_id="8"))
    v.luu(tin("a", "m3", "người khác", 1700, la_nick_bot=False))
    cac = {r["msg_id"]: r["tay"] for r in db.cac_hang("SELECT msg_id, tay FROM tin")}
    assert cac == {"m1": 0, "m2": 1, "m3": 0}


def test_tin_he_thong_doi_ve_sau_hanh_dong_mcp_khong_la_tay_chu_go_tay_va_he_thong_ngoai_cua_so_van_chan():
    db = mo()
    db.dat_pham_vi("moi_tin")
    thay = []
    v = vong.Vong(db, cau.FakeBridge(), sau_luu=lambda t: thay.append((t["msg_id"], t["tay"])))
    db.kv_dat("hd_a", 1000)  # Tram ghi giờ hành động MCP (create_note...) của thread a
    v.luu(tin("a", "w1", "[webchat]", 1500, la_nick_bot=True, cli_msg_id="9"))  # Zalo dội ngay sau create_note
    v.luu(tin("a", "t1", "người gõ tay", 1600, la_nick_bot=True, cli_msg_id="10"))  # chữ thường: vẫn tay
    v.luu(tin("a", "w2", "[webchat]", 1000 + 61000, la_nick_bot=True, cli_msg_id="11"))  # quá 60 giây sau hành động: tay
    v.luu(tin("b", "w3", "[webchat]", 1500, la_nick_bot=True, cli_msg_id="12"))  # thread khác không có hành động: tay
    assert thay == [("w1", False), ("t1", True), ("w2", True), ("w3", True)]
