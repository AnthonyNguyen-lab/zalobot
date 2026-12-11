import json

import pytest

from tests.helpers import tam
from zalobot.loi import chay, db as kho
from zalobot.nen import trang_thai
from zalobot.zalo import cau


class Dong:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def tao(dong=None):
    d = tam()
    db, tt, cb, dong = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS"), cau.FakeBridge(), dong or Dong()
    return chay.Bot(db, cb, tt, dong), db, tt, cb, dong


def chet(bot, cb):
    """Chrome sống rồi chết một lần (một đợt)."""
    cb.kn = "song"
    bot.kiem_tra()
    cb.kn = "mat"
    return bot.kiem_tra()


def test_d1_11_mo_lai_dung_3_lan_lan_4_web_do():
    bot, db, tt, cb, dong = tao()
    kq = []
    for _ in range(4):
        kq.append(chet(bot, cb))
        dong.t += 60
    assert kq == ["da_mo_lai"] * 3 + ["het_luot"] and cb.mo_lai == 3 and tt.lay("mo_lai") == "het_luot"


def test_d1_11_het_10_phut_thi_dem_lai():
    bot, db, tt, cb, dong = tao()
    for _ in range(3):
        chet(bot, cb)
    dong.t += 601
    assert chet(bot, cb) == "da_mo_lai"


def test_d1_11_mot_lan_chet_chi_ton_mot_luot_du_phai_thu_nhieu_lan():
    """Lỗi đo thật: 3 lần thử cách nhau 5 giây dùng hết lượt của MỘT lần Chrome chết."""
    bot, db, tt, cb, dong = tao()
    cb.reopen = lambda: (_ for _ in ()).throw(RuntimeError("chrome khong len"))
    kq = [chet(bot, cb)]
    for _ in range(40):  # 5 giây một chu kỳ, Chrome vẫn chưa lên
        dong.t += 5
        kq.append(bot.kiem_tra())
    assert kq[0] == "mo_lai_loi" and kq.count("mo_lai_loi") == 3 and kq[-1] == "het_luot"
    assert kq[1:3] == ["cho_mo_lai"] * 2  # khoảng lùi: không thử lại dồn 5 giây
    assert len(bot.cac_lan_chet) == 1


def test_d1_11_thu_lai_trong_mot_dot_roi_len_thi_chua_het_luot():
    bot, db, tt, cb, dong = tao()
    chet(bot, cb)
    dong.t += 20
    bot.kiem_tra()  # thử lại lần 2 (sau khoảng lùi)
    cb.kn = "song"
    assert bot.kiem_tra() == "song" and bot.dang_chet is False
    for _ in range(2):
        dong.t += 30
        assert chet(bot, cb) == "da_mo_lai"  # đợt 2 và 3 vẫn được mở lại


def test_d1_18_im_tin_khong_bao_gio_mo_lai_chrome():
    bot, db, tt, cb, dong = tao()
    for _ in range(50):
        dong.t += 3600
        assert bot.kiem_tra() == "song"
    assert cb.mo_lai == 0


@pytest.mark.parametrize("ph", ["dang_xuat", "doi_nick"])
def test_d1_18_phien_hong_web_do_khong_tu_mo_lai(ph):
    bot, db, tt, cb, dong = tao()
    cb.ph = ph
    assert bot.kiem_tra() == "phien_hong" and cb.mo_lai == 0 and tt.lay("phien") == ph


def test_d1_18_status_co_dem_va_hai_truong():
    bot, db, tt, cb, dong = tao()
    cb.health = lambda: {"ket_noi": "song", "phien": "dang_nhap", "lan_tai_trang": 3, "lan_lay_dang_nhap": 3}
    bot.kiem_tra()
    assert (tt.lay("lan_tai_trang"), tt.lay("lan_lay_dang_nhap"), tt.lay("ket_noi"), tt.lay("phien")) == ("3", "3", "song", "dang_nhap")


def test_d1_11_khoang_sot_tin_ghi_khi_mo_lai():
    bot, db, tt, cb, dong = tao()
    chet(bot, cb)
    assert tt.lay("khoang_sot") == f"{chay.gio(1000.0)}-"  # đầu cuối MỞ: chưa đọc lại được
    bot.kiem_tra()  # FakeBridge.reopen đã nối lại: đọc lại được ở lúc này
    assert tt.lay("khoang_sot") == f"{chay.gio(1000.0)}-{chay.gio(dong.t)}"


def test_d1_11_dot_4_het_luot_dat_khoang_sot_moi_khong_giu_gia_tri_dot_3():
    """Lỗi Planner đo: đợt 4 web đỏ nhưng khoang_sot còn giá trị của đợt 3."""
    bot, db, tt, cb, dong = tao()
    cb.kn = "song"
    bot.kiem_tra()
    ket = []
    for _ in range(4):
        dong.t += 100
        cb.kn = "song"
        bot.kiem_tra()  # sống tới lúc này: dấu sống cuối của đợt chết kế
        song_cuoi = dong.t
        dong.t += 7
        cb.kn = "mat"
        kq = bot.kiem_tra()
        ket.append((kq, tt.lay("khoang_sot"), song_cuoi))
        dong.t += 3
        bot.kiem_tra()  # đợt 1-3: Chrome mở lại, đọc lại được thì đóng khoảng
    assert [k[0] for k in ket] == ["da_mo_lai"] * 3 + ["het_luot"]
    for kq, sot, song_cuoi in ket:
        assert sot == f"{chay.gio(song_cuoi)}-"  # mỗi đợt: đầu = lúc sống cuối trước đợt đó, đầu cuối mở
    assert ket[3][1] != ket[2][1] and tt.lay("mo_lai") == "het_luot"
    assert tt.lay("khoang_sot") == ket[3][1]  # web đỏ vẫn mở: không đọc lại được nên không đóng


def test_d1_11_tat_het_bot_roi_mo_lai_ghi_khoang_sot_tu_dau_song_cuoi():
    """Lỗi đo thật: bot tắt 5 phút rồi mở lại mà khoang_sot rỗng."""
    d = tam()
    dong = Dong(1000.0)
    db, tt, cb = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS"), cau.FakeBridge()
    b1 = chay.Bot(db, cb, tt, dong)
    b1.kiem_tra()
    dong.t += 5
    b1.kiem_tra()
    b1.dung()
    assert tt.lay("khoang_sot", "") == ""
    dong.t += 300
    b2 = chay.Bot(db, cb, tt, dong)
    b2.kiem_tra()
    assert tt.lay("khoang_sot") == f"{chay.gio(1005.0)}-{chay.gio(1305.0)}"


def test_d1_11_bot_chet_dot_ngot_dung_dau_song_cuoi_va_khoi_dong_nhanh_thi_khong_bao_sot():
    d = tam()
    dong = Dong(1000.0)
    db, tt, cb = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS"), cau.FakeBridge()
    chay.Bot(db, cb, tt, dong).kiem_tra()  # không gọi dung(): chết đột ngột
    dong.t += 4
    chay.Bot(db, cb, tt, dong).kiem_tra()
    assert tt.lay("khoang_sot", "") == ""


def test_yeu_cau_mo_cua_so_duoc_xu_ly_mot_lan():
    bot, db, tt, cb, dong = tao()
    chuyen = []
    cb.dua_len_truoc = lambda: chuyen.append(1)
    db.kv_dat("yeu_cau_mo_cua_so", 1)
    bot.kiem_tra()
    bot.kiem_tra()
    assert chuyen == [1] and db.kv_lay("yeu_cau_mo_cua_so") == ""


def test_nhan_dien_bot_luu_uid_trong_db_khong_len_status():
    bot, db, tt, cb, dong = tao()
    bot.kiem_tra()
    assert db.kv_lay("bot_uid") == "1000" and "1000" not in (tt.duong.read_text() if tt.duong.exists() else "")


def test_status_quyen_600_va_khong_chen_dong_gia():
    d = tam()
    tt = trang_thai.TrangThai(d / "STATUS")
    tt.dat(ket_noi="song\nphien: gia", ten="a\r\nb")
    chu = (d / "STATUS").read_text()
    assert "\nphien: gia" not in chu and oct((d / "STATUS").stat().st_mode & 0o777) == "0o600"


def test_vong_chay_doc_khung_va_luu():
    bot, db, tt, cb, dong = tao()
    db.dat_pham_vi("moi_tin")
    cb.nap_khung([{"chu": json.dumps({"cmd": 501, "data": {"msgs": [{"msgId": "1", "uidFrom": "2000", "idTo": "1000",
                                                                       "content": "hi", "ts": "5"}]}})}])
    assert bot.vong.buoc() == 1 and db.so_tin() == 1


def test_d1_12_ten_nick_len_status_ca_khi_db_da_co_bot_uid():
    """Lỗi đo thật: lần chạy thứ hai DB đã có bot_uid nên nhan_dien_bot thoát sớm, ten_nick rỗng suốt phiên."""
    d = tam()
    db, tt, cb = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS"), cau.FakeBridge()
    chay.Bot(db, cb, tt, Dong()).kiem_tra()
    tt2 = trang_thai.TrangThai(d / "STATUS2")
    cb2 = cau.FakeBridge()
    cb2.doc.bot_uid = ""
    chay.Bot(db, cb2, tt2, Dong()).kiem_tra()
    assert tt2.lay("ten_nick") == "Bot" and cb2.doc.bot_uid == "1000"


def test_d1_12_ten_nick_rong_thi_thu_lai_sau_mot_phut_chu_khong_moi_chu_ky():
    bot, db, tt, cb, dong = tao()
    goi = []
    cb.get_bot_profile = lambda: (goi.append(1), ("1000", "" if len(goi) < 3 else "Tên thật"))[1]
    bot.kiem_tra()
    for _ in range(10):
        dong.t += 5
        bot.kiem_tra()
    assert len(goi) == 1 and tt.lay("ten_nick", "") == ""
    dong.t += 60
    bot.kiem_tra()
    dong.t += 60
    bot.kiem_tra()
    assert tt.lay("ten_nick") == "Tên thật" and db.kv_lay("bot_ten") == "Tên thật"


def test_d1_18_dang_xuat_chrome_con_song_khong_mo_lai():
    bot, db, tt, cb, dong = tao()
    cb.kn, cb.ph = "mat", "dang_xuat"  # trang QR id.zalo.me: ket_noi báo mat nhưng Chrome còn sống
    for _ in range(5):
        dong.t += 100
        assert bot.kiem_tra() == "phien_hong"
    assert cb.mo_lai == 0 and tt.lay("mo_lai", "") != "het_luot"


def test_d1_18_doi_nick_chrome_con_song_khong_mo_lai():
    bot, db, tt, cb, dong = tao()
    cb.kn, cb.ph = "mat", "doi_nick"
    assert bot.kiem_tra() == "phien_hong" and cb.mo_lai == 0


def test_d1_11_lan_thu_cuoi_vua_mo_duoc_an_han_truoc_khi_het_luot():
    bot, db, tt, cb, dong = tao()
    cb.kn = "song"
    bot.kiem_tra()
    kq = []
    for cho in (0, 16, 45):  # lần thử 1, 2, 3 theo khoảng lùi 0/15/45
        cb.kn = "mat"  # Chrome vừa mở vẫn đang tải
        dong.t += cho
        kq.append(bot.kiem_tra())
    assert kq == ["da_mo_lai"] * 3
    cb.kn = "mat"
    dong.t += 5
    assert bot.kiem_tra() == "cho_mo_lai"  # Chrome vừa mở lần 3, chưa kết luận
    assert tt.lay("mo_lai", "") != "het_luot"
    dong.t += 60
    assert bot.kiem_tra() == "het_luot"


class _Trang:
    def __init__(self, url):
        self.url = url

    def is_closed(self):
        return False

    class _Loc:
        def count(self):
            return 0

    def locator(self, _):
        return self._Loc()


@pytest.mark.parametrize("url", ["https://id.zalo.me/account", "https://id.zalo.me/account?continue=https%3A%2F%2Fchat.zalo.me%2F"])
def test_d1_18_ket_hop_trinh_duyet_that_trang_qr_khong_mo_lai(url):
    from zalobot.zalo import trinh_duyet as td

    d = tam()
    cb = td.TrinhDuyet(d, chrome="/x/chrome", dong_ho=Dong())
    cb.page, cb.ws_mo = _Trang(url), 0
    mo = []
    cb.reopen = lambda: mo.append(1)
    dong = Dong()
    bot = chay.Bot(kho.DB(d / "a.db"), cb, trang_thai.TrangThai(d / "STATUS"), dong)
    for _ in range(5):  # kể cả sau hơn 60 giây không có WebSocket
        dong.t += 30
        cb.dong_ho = dong
        assert bot.kiem_tra() == "phien_hong"
    assert mo == []


def test_d1_18_ket_noi_kiem_hostname_khong_kiem_chuoi_con():
    from zalobot.zalo import trinh_duyet as td

    cb = td.TrinhDuyet(tam(), chrome="/x/chrome")
    cb.ws_mo = 1  # có WebSocket nhưng tab đang ở trang QR có continue=chat.zalo.me
    cb.page = _Trang("https://id.zalo.me/account?continue=https%3A%2F%2Fchat.zalo.me%2F")
    assert cb.ket_noi() == "mat"
    cb.page = _Trang("https://chat.zalo.me/")
    assert cb.ket_noi() == "song"


def test_d2_t8_quang_chuyen_huong_cho_30_giay_roi_moi_tinh_la_chet():
    bot, db, tt, cb, dong = tao()
    cb.kn = "song"
    bot.kiem_tra()
    cb.kn, cb.ph = "mat", None  # Chrome còn sống, trang đang chuyển hướng, phiên chưa rõ
    kq = []
    for cho in (0, 10, 19):  # 0, 10, 29 giây kể từ lúc bắt đầu chờ
        dong.t += cho
        kq.append(bot.kiem_tra())
    assert kq == ["cho_phien"] * 3 and cb.mo_lai == 0
    dong.t += 1  # đủ 30 giây vẫn chưa rõ phiên: tính một đợt chết
    assert bot.kiem_tra() == "da_mo_lai"


def test_d2_t9_mat_phien_mo_khoang_sot_tu_luc_mat_va_dong_khi_doc_lai():
    bot, db, tt, cb, dong = tao()
    cb.kn = "song"
    bot.kiem_tra()
    dong.t += 100
    cb.ph = "dang_xuat"
    assert bot.kiem_tra() == "phien_hong" and tt.lay("khoang_sot") == f"{chay.gio(dong.t)}-"
    dong.t += 500
    cb.ph = "dang_nhap"
    assert bot.kiem_tra() == "song" and tt.lay("khoang_sot").endswith(f"-{chay.gio(dong.t)}")


def test_d2_t11_khoang_sot_co_ngay_gio_may():
    assert len(chay.gio(1700000000.0)) == 19 and chay.gio(1700000000.0)[4] == "-" and chay.gio(1700000000.0)[10] == " "


def test_chua_tung_dang_nhap_thi_dang_xuat_khong_mo_khoang_sot_da_tung_thi_mo():
    d = tam()
    db, tt, dong = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS"), Dong()
    cb = cau.FakeBridge()
    cb.ph = "dang_xuat"
    bot = chay.Bot(db, cb, tt, dong)
    for kn in ("song", "mat"):  # Zalo web đang ở trang QR, có hay chưa có kết nối
        cb.kn = kn
        assert bot.kiem_tra() == "phien_hong" and tt.lay("khoang_sot", "") == "" and bot.cac_khoang == []
    db.kv_dat("bot_uid", "1000")
    assert bot.kiem_tra() == "phien_hong" and tt.lay("khoang_sot") == f"{chay.gio(dong.t)}-"
