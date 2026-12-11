"""Đợt 12 (12-1, 12-2, 12-3) trên Chrome THẬT, hồ sơ tạm, web thật: trang quản lý là một tab trong Chrome của bot.

--no-sandbox chỉ trong test; --use-mock-keychain nằm sẵn trong CO_CHROME. Zalo là trang giả (route), không ra mạng."""

import json
import logging
import threading
import time

import pytest

from tests.helpers import tam
from zalobot.loi import chay, db as kho
from zalobot.nen import chung, trang_thai
from zalobot.web import may_chu
from zalobot.zalo import dau_hieu, trinh_duyet as td


def test_12_chi_trang_zalo_moi_duoc_moc():
    assert td._la_zalo("https://chat.zalo.me/x") and td._la_zalo("https://id.zalo.me/")
    assert not any(td._la_zalo(u) for u in ("http://127.0.0.1:8780/", "about:blank", "https://chat.zalo.me.evil.tld/", "https://zalo.me/"))


@pytest.fixture()
def bo(monkeypatch):
    goc = td.tuy_chon_chrome
    monkeypatch.setattr(td, "tuy_chon_chrome",
                        lambda c, k=None: {**goc(c, k), "chromium_sandbox": False, "args": goc(c, k)["args"] + ["--no-sandbox"]})
    monkeypatch.setattr(dau_hieu, "URL_ZALO", "data:text/html,<title>zalo-gia</title>")
    monkeypatch.setattr(chung, "dua_app_len", lambda *a: None)  # test không giành focus của người đang dùng máy
    d = tam()
    db, tt = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS")
    tt.dat(phien="dang_xuat", ket_noi="song")
    may, khoa = may_chu.tao_may_chu(0, d, db, tt)
    threading.Thread(target=may.serve_forever, daemon=True).start()
    t = td.TrinhDuyet(d, chrome=chung.duong_chrome())
    try:
        t.start()
    except Exception as e:  # noqa: BLE001
        t.stop()
        may.shutdown()
        pytest.skip("Chrome không mở được ở môi trường này: " + type(e).__name__)
    bot = chay.Bot(db, t, tt)
    bot.mo_quan_ly = lambda nen=False: t.mo_quan_ly(may.server_address[1], may_chu.KhoDangNhap(d), nen=nen, cu=db.kv_lay("qly_url_cuoi"))
    yield t, bot, db, tt, "http://127.0.0.1:%d/" % may.server_address[1], d
    t.stop()
    may.shutdown()
    may.server_close()


def _cho(dk, giay=10):
    han = time.time() + giay
    while time.time() < han:
        if dk():
            return True
        time.sleep(0.1)
    return False


def _that(ctx, *cac_trang):
    """Playwright ép mọi tab báo "visible" và "có focus"; tắt giả lập focus thì document.hasFocus() nói đúng tab nào đứng trước.
    Trả các phiên CDP (phải giữ sống)."""
    giu = []
    for g in cac_trang:
        giu.append(ctx.new_cdp_session(g))
        giu[-1].send("Emulation.setFocusEmulationEnabled", {"enabled": False})
    return giu


def _hien(page):
    return page.evaluate("document.hasFocus()")


def test_12_1_12_3_mo_bot_hai_tab_quan_ly_dung_truoc_da_vao_khong_lo_link_va_sang_buoc_2(bo, caplog, capsys):
    t, bot, db, tt, goc, d = bo
    caplog.set_level(logging.DEBUG)
    zalo = t.page
    bot.mo_quan_ly()
    assert len(t.ctx.pages) == 2 and t.page is zalo and t.qly is not zalo and t.qly.url.startswith(goc)
    ql = t.qly
    assert any(c["name"] == "zb" and may_chu.KhoDangNhap(d).cookie_dung(c["value"]) for c in t.ctx.cookies(goc))
    ql.wait_for_selector("#b1", state="visible", timeout=10000)  # đã vào (không phải màn đăng nhập), đang ở "Cài lần đầu"
    assert "Quét mã QR ở tab Zalo bên cạnh" in ql.inner_text("#b1")
    giu = _that(t.ctx, zalo, ql)
    assert _cho(lambda: _hien(ql) and not _hien(zalo))  # khởi động: trang quản lý đứng trước, Zalo nằm nền
    bot.mo_quan_ly()  # bấm biểu tượng lần nữa: không thêm tab, không xin link mới
    assert len(t.ctx.pages) == 2 and t.qly is ql
    ql.click("#c1-mo")  # "Sang tab Zalo": web đặt cờ, vòng bot đưa tab Zalo lên
    assert _cho(lambda: db.kv_lay("yeu_cau_mo_cua_so"))
    bot.lam_yeu_cau()
    assert _cho(lambda: _hien(zalo) and not _hien(ql))
    db.kv_dat("yeu_cau_mo_quan_ly", 1)  # biểu tượng "Zalo Quản lý"
    bot.lam_yeu_cau()
    assert _cho(lambda: _hien(ql)) and not db.kv_lay("yeu_cau_mo_quan_ly")
    tt.dat(phien="dang_nhap", ket_noi="song")  # quét QR xong
    ql.wait_for_function("document.activeElement && document.activeElement.id === 'c2-tao'", timeout=10000)
    ra = capsys.readouterr()
    assert "?t=" not in caplog.text + ra.out + ra.err and len(giu) == 2


def test_12_2_tab_quan_ly_tai_lai_khong_dem_vao_zalo_va_mo_lai_chrome_van_dung_tab(bo):
    t, bot, db, tt, goc, d = bo
    t.ctx.route("https://*.zalo.me/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<title>z</title>"))
    t.page.goto("https://chat.zalo.me/")
    bot.mo_quan_ly()
    assert _cho(lambda: t.lan_tai_trang >= 1)
    moc, giu = t.lan_tai_trang, object()
    t._ham = giu
    for _ in range(3):
        t.qly.reload()
        t.qly.wait_for_load_state()
    assert t.lan_tai_trang == moc and t._ham is giu
    t._ham = None
    t.page.reload()  # đối chứng: tab Zalo tải lại thì có đếm
    assert _cho(lambda: t.lan_tai_trang == moc + 1)
    t.ctx.close()  # Chrome chết
    assert bot.kiem_tra() == "da_mo_lai" and db.kv_lay("yeu_cau_mo_quan_ly")
    zalo = t.page
    bot.lam_yeu_cau()
    assert t.page is zalo and t.qly is not zalo and t.qly.url.startswith(goc) and not zalo.url.startswith(goc)
    assert sum(p.url.startswith(goc) for p in t.ctx.pages) == 1 and t.page.evaluate("document.title") == "zalo-gia"
    t.qly.close()  # admin lỡ đóng tab quản lý: bấm biểu tượng mở lại
    bot.mo_quan_ly()
    assert t.qly.url.startswith(goc) and not t.qly.is_closed() and t.page is zalo


def test_12_1_mo_trang_loi_khong_ghi_link_vao_log(bo, caplog):
    t, bot, db, tt, goc, d = bo
    assert t.mo_quan_ly(1, may_chu.KhoDangNhap(d)) is False  # cổng không có web
    assert "mo trang quan ly loi" in caplog.text and "?t=" not in caplog.text


def test_12_vao_bang_link_mot_lan_thi_thanh_dia_chi_bo_ma_giu_phan_thang_va_van_dang_nhap(bo):
    t, bot, db, tt, goc, d = bo
    trang = t.ctx.new_page()
    trang.goto(goc + "?t=" + may_chu.KhoDangNhap(d).them_token() + "#nhatky")
    trang.wait_for_function("location.search === ''", timeout=10000)
    assert trang.url == goc + "#nhatky"
    assert any(c["name"] == "zb" and may_chu.KhoDangNhap(d).cookie_dung(c["value"]) for c in t.ctx.cookies(goc))
    trang.reload()  # tải lại không còn mã mà vẫn vào được
    assert trang.url == goc + "#nhatky" and trang.evaluate("fetch('/api/state').then(r => r.status)") == 200


def test_12_chrome_bot_tat_goi_y_dich_trang(bo):
    t, bot, db, tt, goc, d = bo
    f = d / "chrome" / "Default" / "Preferences"
    t.stop()  # Chrome ghi lại cài đặt khi đóng: lựa chọn phải còn nguyên
    assert json.loads(f.read_text(encoding="utf-8"))["translate"]["enabled"] is False


def test_12_tat_dich_giu_cai_dat_khac_va_khong_dung_tep_hong(tmp_path):
    f = tmp_path / "Default" / "Preferences"
    td.tat_dich(tmp_path)  # hồ sơ mới
    assert json.loads(f.read_text(encoding="utf-8")) == {"translate": {"enabled": False}}
    f.write_text('{"a": 1, "translate": {"enabled": true, "b": 2}}', encoding="utf-8")
    td.tat_dich(tmp_path)
    assert json.loads(f.read_text(encoding="utf-8")) == {"a": 1, "translate": {"enabled": False, "b": 2}}
    for la in ('5', '"x"', '[1]', 'null'):  # translate không phải đối tượng: thay, không vỡ
        f.write_text('{"translate": %s}' % la, encoding="utf-8")
        td.tat_dich(tmp_path)
        assert json.loads(f.read_text(encoding="utf-8")) == {"translate": {"enabled": False}}, la
    f.write_text("{hong", encoding="utf-8")
    td.tat_dich(tmp_path)
    assert f.read_text(encoding="utf-8") == "{hong"


def test_12_man_cai_lan_dau_phan_biet_chua_dang_nhap_va_da_dang_xuat(bo):
    t, bot, db, tt, goc, d = bo
    bot.mo_quan_ly()
    t.qly.wait_for_function("document.querySelector('#c1-tt').textContent === 'Chưa đăng nhập Zalo, quét mã QR ở tab Zalo'", timeout=10000)
    db.kv_dat("bot_uid", "1000")  # đã từng đăng nhập, giờ bị đăng xuất
    t.qly.wait_for_function("document.querySelector('#c1-tt').textContent === 'Zalo đã đăng xuất, cần quét mã QR lại'", timeout=10000)


def _cua_so(t, trang):
    s = t.ctx.new_cdp_session(trang)
    try:
        return s.send("Browser.getWindowForTarget")["bounds"]["windowState"]
    finally:
        s.detach()


def test_13_dong_cua_so_thi_mo_lai_thu_nho_va_bieu_tuong_hien_lai_dung_cho(bo):
    t, bot, db, tt, goc, d = bo
    t.ket_noi = lambda: "song" if t.alive() else "mat"
    t.phien = lambda *a: "dang_nhap" if t.alive() else None
    bot.mo_quan_ly()
    t.qly.goto(goc + "#nhatky")
    assert bot.kiem_tra() == "song" and db.kv_lay("qly_url_cuoi") == goc + "#nhatky"
    for p in list(t.ctx.pages):  # admin đóng cửa sổ
        p.close()
    assert bot.kiem_tra() == "da_mo_lai"
    bot.lam_yeu_cau()
    assert _cua_so(t, t.page) == "minimized" and t.qly.url == goc + "#nhatky"
    t._cua_so(t.page, "normal")  # B1: Chrome tự bung muộn sau khi đã thu nhỏ
    assert _cho(lambda: _cua_so(t, t.page) != "minimized")
    t.wait(100)
    assert _cho(lambda: _cua_so(t, t.page) == "minimized")
    db.kv_dat("yeu_cau_mo_cua_so", 1)  # biểu tượng "ZaloBot"
    bot.lam_yeu_cau()
    assert _cua_so(t, t.page) != "minimized" and _that(t.ctx, t.page, t.qly)
    assert _cho(lambda: _hien(t.page))
    t._cua_so(t.page, "minimized")
    db.kv_dat("yeu_cau_mo_quan_ly", 1)  # biểu tượng "Zalo Quản lý"
    bot.lam_yeu_cau()
    assert _cua_so(t, t.qly) != "minimized" and _cho(lambda: _hien(t.qly)) and t.qly.url == goc + "#nhatky"


class _AgentGia:
    """Bộ giả cho app.agent — đủ CẢ NĂM đường may_chu đọc (api_get: xem, lich_su; api_post: gui,
    da_xem_bao, hoan_tac), đúng chữ ký loi.agent.Agent để bộ giả không lệch lớp thật.

    Ca 13-5 không đo ô chat, nhưng app.js thăm dò /api/agent ngay khi mở trang (hoiApi, từ đợt 13),
    nên thiếu một đường là api_get/api_post nổ AttributeError. Trước đây ca này mở Chrome CÓ cửa sổ
    nên chạy/skip tuỳ máy; guard ép headless nên nó chạy thật và lộ lỗi bộ giả."""

    dang_lam = False

    def xem(self):
        return {"tin": [], "dang_lam": self.dang_lam}

    def lich_su(self, n=200):
        return []

    def gui(self, b):
        return 200, {"ok": True}

    def da_xem_bao(self, id_):
        return 200, {"ok": True}

    def hoan_tac(self, id_, nguon="tay", lo=""):
        return 200, ""


class _AppGia:
    def __init__(self):
        self.admin, self.uv, self.co_ma = {"ten": "Quản Trị", "uid_che": "****1234"}, None, False
        self.agent = _AgentGia()

    def state(self):
        return {"admin": self.admin}

    def xem_admin(self):
        return {"admin": self.admin, "ung_vien": self.uv, "co_ma": self.co_ma}

    def ds_nhom(self, *a):
        return {"nhom": []}


def test_13_5_nk66_nk67_man_mo_dau_va_buoc_dat_admin(bo):
    t, bot, db, tt, goc, d = bo
    app = _AppGia()
    may, khoa = may_chu.tao_may_chu(0, d, db, tt, app)
    threading.Thread(target=may.serve_forever, daemon=True).start()
    g = "http://127.0.0.1:%d/" % may.server_address[1]
    try:
        db.kv_dat("bot_uid", "1000")
        tt.dat(phien="dang_xuat", phien_ro=0)  # bot vừa bật: phiên chưa rõ
        trang = t.ctx.new_page()
        trang.goto(g + "?t=" + khoa.them_token())
        trang.wait_for_function("!document.documentElement.classList.contains('dang-nap')", timeout=10000)
        trang.wait_for_timeout(1500)
        assert trang.evaluate("location.hash") == ""  # chưa rõ thì không đẩy sang Cài lần đầu
        tt.dat(phien="dang_nhap", phien_ro=1)
        trang.wait_for_timeout(6000)
        assert trang.evaluate("location.hash") == ""
        tt.dat(phien="dang_xuat")  # phiên đã rõ là đăng xuất, mở trang mới
        trang.goto(g)
        trang.wait_for_function("location.hash === '#caidat'", timeout=10000)
        trang.wait_for_function("document.querySelector('#c2-uv').textContent === 'Admin hiện tại: Quản Trị (****1234)'", timeout=10000)
        assert trang.evaluate("[document.querySelector('#c2-xn').hidden, document.querySelector('#c2-tc').hidden]") == [True, True]
        app.co_ma = True  # đang chờ người nhắn mã: nút hiện nhưng khoá
        trang.wait_for_function("!document.querySelector('#c2-xn').hidden && document.querySelector('#c2-xn').disabled", timeout=15000)
        app.uv = {"id": "x", "ten": "Người Mới", "uid_che": "****9999"}
        trang.wait_for_function("!document.querySelector('#c2-xn').disabled && !document.querySelector('#c2-tc').hidden", timeout=15000)
    finally:
        may.shutdown()
        may.server_close()


def test_13_5b_bo_gia_agent_du_moi_duong_may_chu_doc():
    """Chặn cứng: bộ giả _AgentGia phải trả lời được MỌI đường may_chu chạm vào app.agent.

    Lỗi thật (Planner soi 11/12): _AppGia thiếu .agent từ đợt 13, chỉ lộ khi guard ép Chrome headless
    nên ca 13-5 mới chạy thật. Ca này gọi thẳng api_get/api_post của may_chu, không cần Chrome.
    """
    app = _AppGia()
    assert may_chu.api_get(app, "/api/agent", {}) == (200, {"tin": [], "dang_lam": False})
    assert may_chu.api_get(app, "/api/agent/lich-su", {}) == (200, {"thay_doi": []})
    assert may_chu.api_post(app, "/api/agent/gui", {"chu": "chào"}) == (200, {"ok": True})
    assert may_chu.api_post(app, "/api/agent/da-xem-bao/7", {}) == (200, {"ok": True})
    assert may_chu.api_post(app, "/api/agent/hoan-tac/7", {}) == (200, {"ok": True})


def test_13_5c_chu_ky_bo_gia_agent_khop_lop_that():
    """Tên tham số phải khớp loi.agent.Agent: may_chu gọi hoan_tac(id), app.js gọi gui(b)/lich_su()."""
    import inspect

    from zalobot.loi.agent import Agent as That

    for ten in ("xem", "lich_su", "gui", "da_xem_bao", "hoan_tac"):
        assert list(inspect.signature(getattr(_AgentGia, ten)).parameters) == \
               list(inspect.signature(getattr(That, ten)).parameters), ten
