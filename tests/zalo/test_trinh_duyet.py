import inspect
import json
from pathlib import Path

import pytest

import tests

from tests.helpers import tam
from zalobot.zalo import cau, do_truong, trinh_duyet as td


class Ham:
    def __init__(self, tra):
        self.tra, self.goi = list(tra), []

    def evaluate(self, js, x):
        self.goi.append(x)
        r = self.tra.pop(0) if len(self.tra) > 1 else self.tra[0]
        if isinstance(r, Exception):
            raise r
        return r


class Trang:
    def __init__(self, tra):
        self.ham, self.url, self.tao = Ham(tra), "https://chat.zalo.me/", 0

    def evaluate_handle(self, js):
        self.tao += 1
        return self.ham

    def is_closed(self):
        return False


def tab(tra):
    t = td.TrinhDuyet(tam(), chrome="/khong/co", bot_uid="1000")
    t.page = Trang(tra)
    t._hosts = {"chat": ["https://chat.zalo.me"], "group": ["https://g.chat.zalo.me"], "reaction": [], "file": []}
    return t


def test_d1_06_send_ket_qua_khong_phai_object_danh_dau_hong():
    t = tab([None])
    with pytest.raises(cau.SendUnconfirmed):
        t.send("42", "xin chào", False, 1700000000000001)
    assert t.hong
    with pytest.raises(cau.UnsafeSendError):
        t.send("42", "tiếp", False, 1700000000000002)


def test_d1_06_send_thanh_cong_tra_cli_do_python_cap():
    t = tab([{"ok": True, "ma": 0, "lan_lay_dang_nhap": 1}])
    assert t.send("42", "xin chào", False, 1700000000000001) == "1700000000000001"
    a = t.page.ham.goi[0][1]
    assert a["duong"] == "/api/message/sms" and a["tham"]["clientId"] == 1700000000000001 and a["tham"]["imei"] == "{imei}"


def test_d1_06_send_nhom_dung_host_nhom_va_duong_nhom():
    t = tab([{"ok": True, "ma": 0}])
    t.send("42", "a", True, 5)
    a = t.page.ham.goi[0][1]
    assert a["host"] == "https://g.chat.zalo.me" and a["duong"] == "/api/group/sendmsg" and a["tham"]["grid"] == "42"


def test_d1_06_send_zalo_tu_choi_la_chua_gui_khong_hong_cau():
    t = tab([{"ok": True, "ma": 114}])
    with pytest.raises(cau.UnsafeSendError):
        t.send("42", "a", False, 5)
    assert not t.hong


def test_d1_06_send_khong_ro_la_khong_gui_lai():
    t = tab([{"ok": False, "khong_ro": True, "loi": "mang"}])
    with pytest.raises(cau.SendUnconfirmed):
        t.send("42", "a", False, 5)
    assert t.hong


@pytest.mark.parametrize("thread,cli", [("4a", 1), ("42", True), ("42", "5"), ("", 1)])
def test_d1_06_send_tu_choi_dich_hoac_cli_sai_truoc_khi_goi(thread, cli):
    t = tab([{"ok": True, "ma": 0}])
    with pytest.raises(cau.UnsafeSendError):
        t.send(thread, "a", False, cli)
    assert t.page.ham.goi == []


def test_d1_10_host_la_bi_loc_truoc_khi_vao_ham_tab():
    t = td.TrinhDuyet(tam(), chrome="/khong/co")
    t.page = Trang([{"ok": True, "chat": ["https://chat.zalo.me", "https://evil.com", "https://zalo.me.evil.com"], "group": []}])
    assert t.hosts()["chat"] == ["https://chat.zalo.me"]


def test_d1_18_tai_trang_dem_va_tao_lai_ham():
    t = tab([{"ok": True, "lan_lay_dang_nhap": 1}])
    t.lenh("me")
    t.lenh("me")
    assert t.page.tao == 1
    t._tai_trang()
    t.lenh("me")
    assert t.page.tao == 2 and t.lan_tai_trang == 1


def test_d1_18_loi_context_bi_huy_thi_tao_lai_ham_mot_lan():
    t = tab([RuntimeError("Execution context was destroyed"), {"ok": True}])
    assert t.lenh("me") == {"ok": True}


def test_d1_18_health_co_bo_dem():
    t = tab([{"ok": True, "lan_lay_dang_nhap": 2}])
    t.lenh("me")
    t._tai_trang()
    h = t.health()
    assert h["lan_tai_trang"] == 1 and h["lan_lay_dang_nhap"] == 2 and h["ket_noi"] in ("song", "mat")


def test_d1_15_ho_so_phai_nam_trong_thu_muc_du_lieu_khong_trung():
    d = tam()
    assert td.kiem_ho_so(d / "chrome", d)
    with pytest.raises(td.LoiHoSo):
        td.kiem_ho_so(d, d)
    with pytest.raises(td.LoiHoSo):
        td.kiem_ho_so(tam() / "chrome", d)
    with pytest.raises(td.LoiHoSo):
        td.kiem_ho_so(d / ".." / "x", d)


def test_d1_15_ho_so_chrome_ca_nhan_bi_cam():
    home = tam()
    ca_nhan = home / "Library/Application Support/Google/Chrome"
    with pytest.raises(td.LoiHoSo):
        td.kiem_ho_so(ca_nhan / "Default", ca_nhan, home=home)


def test_d1_05_tuy_chon_chrome_khong_cong_go_loi_khong_headless():
    """Hàm SẢN PHẨM: Chrome của bot có cửa sổ thật, không cổng gỡ lỗi. Guard test (tests/__init__) ép headless riêng."""
    o = tests.GOC["tuy_chon_chrome"]("/x/chrome")  # hàm gốc, trước khi guard ép headless
    chu = json.dumps(o)
    assert o["headless"] is False and "remote-debugging" not in chu and "--use-mock-keychain" in o["args"]
    assert o["chromium_sandbox"] is True and o["executable_path"] == "/x/chrome"
    assert td.tuy_chon_chrome("/x/chrome")["headless"] is True  # dưới guard thì không mở cửa sổ


def test_d1_15_cau_khong_go_phim_hay_bam_trang():
    """Hành vi: các hàm tab chỉ đọc/gọi hàm, trang giả bị chạm vào phím hoặc chuột thì nổ."""

    class Trang:
        url = "https://chat.zalo.me/"

        def __getattr__(self, ten):
            if ten in ("keyboard", "mouse", "click", "fill", "type", "press"):
                raise AssertionError("chạm trang: " + ten)
            raise AttributeError(ten)

        def is_closed(self):
            return False

    t = td.TrinhDuyet(tam(), chrome="/x/chrome")
    t.page, t.ws_mo = Trang(), 1
    assert t.ket_noi() == "song" and t.alive()


def test_d1_17_tham_do_tu_choi_thread_khac():
    kq = do_truong.chay("gui_ma", "999", None, None, {"ZALOBOT_THREAD_THU": "123"}, lambda: 0)
    assert kq["ket_qua"] == "tu_choi" and "999" not in json.dumps(kq)
    assert do_truong.chay("gui_ma", "123", None, None, {}, lambda: 0)["ket_qua"] == "tu_choi"
    assert do_truong.chay("xoa", "123", None, None, {"ZALOBOT_THREAD_THU": "123"}, lambda: 0)["ket_qua"] == "tu_choi"


def test_d1_11_trinh_duyet_co_reopen_that_khong_dung_ham_rong_cua_bridge():
    """Lỗi đo thật: Bridge.reopen mặc định trả True mà không mở gì, nên 3 lần 'mở lại' không có Chrome nào lên."""
    assert "reopen" in td.TrinhDuyet.__dict__
    t = td.TrinhDuyet(tam(), chrome="/khong/co")
    thu_tu = []
    t.stop, t.start = lambda: thu_tu.append("stop"), lambda nen=False: thu_tu.append("start")
    assert t.reopen() is True and thu_tu == ["stop", "start"]


def test_d1_11_reopen_that_sau_khi_chrome_bi_dong(monkeypatch):
    """Chrome thật, hồ sơ tạm (--no-sandbox chỉ trong test, hộp cát chấm không lồng sandbox): Chrome bị đóng, reopen cho Chrome mới sống."""
    from zalobot.nen import chung
    from zalobot.zalo import dau_hieu

    goc = td.tuy_chon_chrome
    monkeypatch.setattr(td, "tuy_chon_chrome", lambda c, k=None: {**goc(c, k), "chromium_sandbox": False,
                                                                  "args": goc(c, k)["args"] + ["--no-sandbox"]})
    monkeypatch.setattr(dau_hieu, "URL_ZALO", "data:text/html,<title>x</title>")
    t = td.TrinhDuyet(tam(), chrome=chung.duong_chrome())
    try:
        t.start()
    except Exception as e:  # noqa: BLE001
        t.stop()
        pytest.skip("Chrome không mở được ở môi trường này: " + type(e).__name__)
    try:
        assert t.alive()
        t.ctx.close()  # như admin đóng cửa sổ Chrome: tab hết sống
        assert not t.alive()
        t.reopen()
        assert t.alive() and t.page.evaluate("1+1") == 2
    finally:
        t.stop()


def test_d1_12_ten_nick_lay_tu_ho_so_khi_getlogininfo_khong_co_ten():
    t = tab([{"ok": True, "uid": "1234", "ten": ""},
             {"ok": True, "ma": 0, "du_lieu": {"data": {"profile": {"display_name": "Nick thử"}}}}])
    t._hosts["profile"] = ["https://tt-profile-wpa.chat.zalo.me"]
    assert t.get_bot_profile() == ("1234", "Nick thử")
    assert t.page.ham.goi[1][1]["duong"] == "/api/social/profile/me-v2"


def test_d1_16_tuy_chon_chrome_tu_choi_kenh_la():
    for k in ("edge", "firefox", "msedge"):
        with pytest.raises(ValueError):
            td.tuy_chon_chrome("/x/chrome", kenh=k)
    assert td.tuy_chon_chrome("/x/chrome", kenh="chrome")["chromium_sandbox"] is True


def test_d1_11_reopen_dat_lai_trang_thai_hong(monkeypatch):
    t = td.TrinhDuyet(tam())
    t.hong, t._hosts, t.phan_hoi_cuoi = True, {"a": 1}, {"x": 1}
    monkeypatch.setattr(td.TrinhDuyet, "start", lambda self, nen=False: self)
    monkeypatch.setattr(td.TrinhDuyet, "stop", lambda self: None)
    t.reopen()
    assert t.hong is False and t._hosts is None and t.phan_hoi_cuoi == {}


def test_d2_lenh_tu_luong_khac_duoc_luong_chu_lam_ho():
    import threading
    from zalobot.zalo.trinh_duyet import TrinhDuyet

    td = TrinhDuyet.__new__(TrinhDuyet)
    td.__init__("/tmp/x", chrome="/khong/co")
    td._chu = threading.get_ident()
    luong_lam = []
    td._lenh_that = lambda op, a=None: (luong_lam.append(threading.get_ident()), {"ok": True, "op": op})[1]
    kq = []
    t = threading.Thread(target=lambda: kq.append(td.lenh("goi", {})))
    t.start()
    for _ in range(100):
        td._phuc_vu()
        if kq:
            break
        threading.Event().wait(0.01)
    t.join(5)
    assert kq == [{"ok": True, "op": "goi"}] and luong_lam == [td._chu]


def test_d2_tim_msg_id_trong_phan_hoi_gui():
    assert cau.tim_msg_id({"data": {"msgId": 8566155887074}}) == "8566155887074"
    assert cau.tim_msg_id({"msgId": "77"}) == "77" and cau.tim_msg_id({"data": {"msgId": "abc"}}) is None
    assert cau.tim_msg_id(None) is None


def test_d2_cua_so_chrome_bot_khong_co_dinh_kich_thuoc():
    o = td.tuy_chon_chrome(None)
    assert o.get("no_viewport") is True and "viewport" not in o


def test_d2_t8_chrome_that_quang_chuyen_huong_khong_mo_lai_chrome_chet_that_thi_mo_lai(monkeypatch):
    """Chrome thật (hồ sơ TẠM, không đụng hồ sơ ZaloBot; --no-sandbox chỉ trong test): trang chuyển hướng about:blank rồi
    id.zalo.me (route giả, không ra mạng) -> Bot không mở lại (0 lần); sau đó Chrome chết thật -> mở lại ngay."""
    from zalobot.loi import chay, db as kho
    from zalobot.nen import chung, trang_thai
    from zalobot.zalo import dau_hieu

    goc = td.tuy_chon_chrome
    monkeypatch.setattr(td, "tuy_chon_chrome",
                        lambda c, k=None: {**goc(c, k), "chromium_sandbox": False, "args": goc(c, k)["args"] + ["--no-sandbox"]})
    monkeypatch.setattr(dau_hieu, "URL_ZALO", "data:text/html,<title>x</title>")
    d, gio = tam(), [1000.0]
    t = td.TrinhDuyet(d, chrome=chung.duong_chrome(), dong_ho=lambda: gio[0])
    try:
        t.start()
    except Exception as e:  # noqa: BLE001
        t.stop()
        pytest.skip("Chrome không mở được ở môi trường này: " + type(e).__name__)
    mo_lai = []
    goc_reopen = t.reopen
    t.reopen = lambda: mo_lai.append(1) or goc_reopen()
    try:
        bot = chay.Bot(kho.DB(d / "a.db"), t, trang_thai.TrangThai(d / "STATUS"), lambda: gio[0])
        t.ctx.route("https://*.zalo.me/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<title>z</title>"))
        t.page.goto("https://chat.zalo.me/")
        assert bot.kiem_tra() == "song" and t.alive()
        t.page.goto("about:blank")  # quãng chuyển hướng, Chrome còn sống
        kq = []
        for cho in (0, 10, 19):
            gio[0] += cho
            kq.append(bot.kiem_tra())
        t.page.goto("https://id.zalo.me/")  # tới màn QR: phiên hỏng, Chrome không chết
        kq.append(bot.kiem_tra())
        assert kq == ["cho_phien"] * 3 + ["phien_hong"] and mo_lai == []
        t.ctx.close()  # Chrome chết thật
        assert bot.kiem_tra() == "da_mo_lai" and mo_lai == [1] and t.alive()
    finally:
        t.stop()
