"""Web hiển thị khoảng có thể sót tin (đầu cuối đóng hoặc MỞ), chạy app.js THẬT trong Chrome (hồ sơ tạm, --no-sandbox chỉ trong test)."""

import re
from pathlib import Path

import pytest

from zalobot.nen import chung

WEB = Path(__file__).resolve().parents[2] / "zalobot" / "web"
TRANG = {"phien": "dang_nhap", "ket_noi": "song", "pham_vi_luu": "da_bat", "ten_nick": "Bot", "khoang_sot": "", "mo_lai": ""}


@pytest.fixture(scope="module")
def trang():
    from playwright.sync_api import sync_playwright

    html = re.sub(r"<script[^>]*src=[^>]*></script>", "", (WEB / "index.html").read_text(encoding="utf-8"))
    pw = sync_playwright().start()
    try:
        br = pw.chromium.launch(executable_path=chung.duong_chrome() or None,
                                args=["--use-mock-keychain", "--password-store=basic", "--no-sandbox"])
    except Exception as e:  # noqa: BLE001
        pw.stop()
        pytest.skip("Chrome không mở được ở môi trường này: " + type(e).__name__)
    p = br.new_page()
    p.set_content(html)
    p.add_script_tag(content=(WEB / "app.js").read_text(encoding="utf-8"))
    yield p
    br.close()
    pw.stop()


def chu_sot(p, **s):
    return p.evaluate("s => { ve(s); const e = document.querySelector('#k1-sot'); return [e.hidden, e.textContent]; }", {**TRANG, **s})


def test_khong_co_khoang_sot_thi_an(trang):
    assert chu_sot(trang)[0] is True


def test_khoang_sot_dong_hien_tu_den(trang):
    an, chu = chu_sot(trang, khoang_sot="2025-12-05 17:08:12-2025-12-05 17:08:17")
    assert an is False and "2025-12-05 17:08:12 đến 2025-12-05 17:08:17" in chu


def test_khoang_sot_dau_cuoi_mo_hien_tu_toi_nay(trang):
    an, chu = chu_sot(trang, khoang_sot="2025-12-05 17:10:33-", ket_noi="mat", mo_lai="het_luot")
    assert an is False and "từ 2025-12-05 17:10:33 tới nay" in chu and "dừng tự mở lại" in chu and "undefined" not in chu


def test_d2_khoang_sot_hien_so_tin_lay_lai_va_khong_noi_du(trang):
    _, chu = chu_sot(trang, khoang_sot="2025-12-05 17:08:12-2025-12-05 17:08:17", lay_lai_so=3)
    assert "Đã lấy lại 3 tin" in chu and "không gửi lại đủ" in chu and "undefined" not in chu


def test_d2_t11_status_that_tu_chay_bot_vao_web_co_ngay_gio(trang):
    """Bot thật mất phiên rồi có lại (giờ epoch giả): dòng khoang_sot trong tệp STATUS có ngày, web dựng đúng khoảng đó."""
    from tests.helpers import tam
    from zalobot.loi import chay, db as kho
    from zalobot.nen import trang_thai
    from zalobot.zalo import cau

    class Dong:
        t = 1700000000.0

        def __call__(self):
            return self.t

    d, dong, cb = tam(), Dong(), cau.FakeBridge()
    tt = trang_thai.TrangThai(d / "STATUS")
    bot = chay.Bot(kho.DB(d / "a.db"), cb, tt, dong)
    cb.kn, cb.ph = "song", "dang_nhap"
    bot.kiem_tra()
    cb.ph = "dang_xuat"
    bot.kiem_tra()
    dong.t += 500
    cb.ph = "dang_nhap"
    bot.kiem_tra()
    dong_status = next(x for x in (d / "STATUS").read_text().splitlines() if x.startswith("khoang_sot: "))
    sot = dong_status[len("khoang_sot: "):]
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d-\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", sot)
    tu, den = sot[:19], sot[20:]
    an, chu = chu_sot(trang, khoang_sot=sot)
    assert an is False and f"trong khoảng {tu} đến {den}" in chu


def test_ad2_web_do_khi_chua_admin_dom_that(trang):
    """app.js THẬT trong Chrome: chưa có admin -> thẻ tên admin là pill đỏ 'Chưa có admin'; có admin -> hết đỏ."""
    cho = {**TRANG, "claude": {"dang_nhap": True}, "model_mac_dinh": "sonnet", "goi_hom_nay": 0, "dung": False}
    doc = "s => { ve(s); const e = document.querySelector('#k3-ten'); return [e.className, e.textContent]; }"
    assert trang.evaluate(doc, {**cho, "admin": None}) == ["pill bad", "Chưa có admin"]
    assert trang.evaluate(doc, {**cho, "admin": {"ten": "Quản trị", "uid_che": "12…34"}}) == ["", "Quản trị"]
