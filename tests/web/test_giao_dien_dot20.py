"""Đợt 20 (C4): chấm đỏ báo bản mới, hộp cập nhật. Chrome headless, máy chủ giả bằng route."""

import json
from pathlib import Path

import pytest

from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung

WEB = Path(__file__).resolve().parents[2] / "zalobot" / "web"
LOAI = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}

TRANG_THAI = {"phien": "dang_nhap", "admin": {"ten": "A"}, "ten_nick": "ZaloBot", "ket_noi": "song",
              "pham_vi_luu": "da_bat", "phien_ban": "0.10.3", "dung": False}


def mo_trang(br, ban_moi=None, cap_nhat=None, tat_bot=None, ghi_post=None):
    """Trang thật; /api/state, /api/ban-moi, /api/cap-nhat trả dữ liệu giả."""
    def tra(route):
        duong = route.request.url.split("//t.test", 1)[1].split("?")[0].split("#")[0]
        if duong == "/api/state":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(TRANG_THAI))
        if duong == "/api/ban-moi":
            if ban_moi is None:
                return route.fulfill(status=404, body="")
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(ban_moi))
        if duong == "/api/tat-bot":
            ghi_post is not None and ghi_post.append(route.request.method)
            ma, nd = tat_bot or (200, {"ok": True})
            return route.fulfill(status=ma, content_type="application/json", body=json.dumps(nd))
        if duong == "/api/cap-nhat":
            if cap_nhat is None:
                return route.fulfill(status=404, body="")
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(cap_nhat))
        f = WEB / ("index.html" if duong == "/" else duong.lstrip("/"))
        if duong.startswith("/api/") or not f.is_file():
            return route.fulfill(status=404, body="")
        return route.fulfill(status=200, content_type=LOAI.get(f.suffix, "application/octet-stream"), body=f.read_bytes())

    p = br.new_page()
    p.route("**/*", tra)
    p.goto("http://t.test/")
    p.wait_for_function("() => !document.documentElement.classList.contains('dang-nap')")
    p.wait_for_timeout(400)
    return p


CO_MOI = {"ban_hien": "0.10.3", "co_moi": True, "ban": "0.12.0", "ghi_chu": "Bản mới sửa lỗi",
          "cap_nhat_duoc": True, "loi": None, "luc": 1700000000}


def test_20_4_cham_do_hien_khi_co_ban_moi(trinh_duyet):
    p = mo_trang(trinh_duyet, CO_MOI)
    p.wait_for_selector("#sb-ban-moi", state="visible")
    assert p.is_visible("#sb-ban-moi")
    assert p.inner_text("#sb-ban") == "v0.10.3"
    p.close()


def test_20_4_cham_do_an_khi_khong_co_ban_moi(trinh_duyet):
    p = mo_trang(trinh_duyet, dict(CO_MOI, co_moi=False, ban="0.10.3"))
    p.wait_for_timeout(600)
    assert not p.is_visible("#sb-ban-moi")
    p.close()


def test_20_4_ghi_chu_la_chu_khong_chay_ma(trinh_duyet):
    """Ghi chú gán bằng textContent: thẻ <img onerror> phải hiện nguyên chữ và KHÔNG chạy."""
    xau = 'Bản mới <img src=x onerror="window.__x=1"> và <b>đậm</b>'
    p = mo_trang(trinh_duyet, dict(CO_MOI, ghi_chu=xau))
    p.wait_for_selector("#sb-ban-moi", state="visible")
    p.click("#sb-ban-moi")
    p.wait_for_selector("#hop-cap-nhat", state="visible")
    assert p.inner_text("#hcn-ghi-chu") == xau           # còn nguyên cả thẻ, là chữ
    assert p.locator("#hcn-ghi-chu img").count() == 0     # không phần tử nào được tạo
    assert p.evaluate("() => window.__x") is None         # mã không chạy
    p.close()


def test_20_4_khong_co_nut_cap_nhat_khi_thieu_tep_cai(trinh_duyet):
    p = mo_trang(trinh_duyet, dict(CO_MOI, cap_nhat_duoc=False))
    p.wait_for_selector("#sb-ban-moi", state="visible")
    p.click("#sb-ban-moi")
    p.wait_for_selector("#hop-cap-nhat", state="visible")
    assert not p.is_visible("#hcn-cap-nhat")
    assert p.is_visible("#hcn-thieu-tep")
    assert "cập nhật tay" in p.inner_text("#hcn-thieu-tep")
    p.close()


def test_20_4_bam_cap_nhat_hoi_xac_nhan_trong_trang(trinh_duyet):
    """Xác nhận bằng hộp của trang (không confirm() của trình duyệt)."""
    p = mo_trang(trinh_duyet, CO_MOI)
    p.wait_for_selector("#sb-ban-moi", state="visible")
    p.click("#sb-ban-moi")
    p.wait_for_selector("#hop-cap-nhat", state="visible")
    assert p.is_visible("#hcn-cap-nhat")
    p.click("#hcn-cap-nhat")
    p.wait_for_selector("#hcn-xac-nhan", state="visible")
    assert p.is_visible("#hcn-dong-y") and p.is_visible("#hcn-huy")
    p.click("#hcn-huy")
    p.wait_for_selector("#hcn-xac-nhan", state="hidden")
    p.close()


# ---------- C6: nút Tắt bot ----------

CHU_DA_TAT = "Bot đã tắt. Bấm biểu tượng ZaloBot để bật lại."


def mo_hop_tat(p, nut="#sb-nut-tat"):
    p.click(nut)
    p.wait_for_selector("#hop-tat-bot", state="visible")


def test_20_6_bam_tat_roi_tat_bot_mot_lan_chua_co_post(trinh_duyet):
    post = []
    p = mo_trang(trinh_duyet, ghi_post=post)
    mo_hop_tat(p)
    assert "Tắt hẳn ZaloBot?" in p.inner_text("#hop-tat-bot")
    p.click("#htb-tat")
    assert p.inner_text("#htb-tat") == "Bấm lần nữa để tắt"
    assert post == [] and not p.is_visible("#khung-da-tat")
    p.close()


def test_20_6_bam_lan_nua_trong_5_giay_dung_1_post_va_hien_khung(trinh_duyet):
    post = []
    p = mo_trang(trinh_duyet, ghi_post=post)
    mo_hop_tat(p)
    p.click("#htb-tat")
    p.click("#htb-tat")
    p.wait_for_selector("#khung-da-tat", state="visible")
    assert post == ["POST"]
    assert p.inner_text("#khung-da-tat").strip() == CHU_DA_TAT
    assert not p.is_visible("#hop-tat-bot")
    p.close()


def test_20_6_qua_5_giay_ve_buoc_1(trinh_duyet):
    post = []
    p = mo_trang(trinh_duyet, ghi_post=post)
    p.clock.install()
    mo_hop_tat(p)
    p.click("#htb-tat")
    assert p.inner_text("#htb-tat") == "Bấm lần nữa để tắt"
    p.clock.fast_forward(5500)
    p.wait_for_function("() => document.querySelector('#htb-tat').textContent === 'Tắt bot'")
    p.click("#htb-tat")  # lại là lần bấm thứ nhất của hai bước
    assert post == [] and not p.is_visible("#khung-da-tat")
    p.close()


def test_20_6_api_409_khong_hien_khung_ma_hien_loi_trong_hop(trinh_duyet):
    post = []
    p = mo_trang(trinh_duyet, tat_bot=(409, {"loi": "đang cập nhật, chờ xong rồi tắt"}), ghi_post=post)
    mo_hop_tat(p)
    p.click("#htb-tat")
    p.click("#htb-tat")
    p.wait_for_selector("#htb-loi", state="visible")
    assert "đang cập nhật" in p.inner_text("#htb-loi")
    assert post == ["POST"] and not p.is_visible("#khung-da-tat") and p.is_visible("#hop-tat-bot")
    p.close()


def test_20_6_nut_dung_khan_cap_giu_nguyen_nhan(trinh_duyet):
    p = mo_trang(trinh_duyet)
    assert p.get_attribute("#sb-nut-dung", "aria-label") == "Dừng khẩn cấp"
    assert p.get_attribute("#sb-nut-tat", "aria-label") == "Tắt bot"
    ids = p.eval_on_selector_all("#sidebar .sb-day button", "els => els.map(e => e.id)")
    assert ids.index("sb-nut-tat") > ids.index("sb-nut-dung")
    p.close()


def test_20_6_nut_cai_dat_di_dung_duong_hai_buoc(trinh_duyet):
    post = []
    p = mo_trang(trinh_duyet, ghi_post=post)
    p.click("#sb-cai")
    p.wait_for_selector("#cd-tat-bot", state="visible")
    mo_hop_tat(p, "#cd-tat-bot")
    p.click("#htb-tat")
    assert post == []
    p.click("#htb-tat")
    p.wait_for_selector("#khung-da-tat", state="visible")
    assert post == ["POST"]
    p.close()


def test_20_6_sau_khung_hoi_state_va_giu_khung_ca_khi_bot_khong_tra_loi(trinh_duyet):
    p = mo_trang(trinh_duyet)
    p.clock.install()
    dem = []
    p.on("request", lambda r: r.url.endswith("/api/state") and dem.append(1))
    mo_hop_tat(p)
    p.click("#htb-tat")
    p.click("#htb-tat")
    p.wait_for_selector("#khung-da-tat", state="visible")
    dem.clear()
    for _ in range(14):
        p.clock.fast_forward(3000)
        p.wait_for_timeout(60)
    assert len(dem) >= 8  # hỏi liên tục (nhịp 3 giây của khung cộng nhịp 5 giây có sẵn của trang)
    assert p.is_visible("#khung-da-tat")
    p.close()
