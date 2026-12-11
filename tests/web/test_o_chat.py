"""Trang mở mặc định, icon Luật, ô chat agent: bot chưa có API (404) thì không hiện gì; có API mới hiện nút. Chạy trang THẬT trong Chrome, máy chủ giả bằng route."""

import json
from pathlib import Path

import pytest

from zalobot.nen import chung

WEB = Path(__file__).resolve().parents[2] / "zalobot" / "web"
LOAI = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}


@pytest.fixture(scope="module")
def trinh_duyet():
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        br = pw.chromium.launch(executable_path=chung.duong_chrome() or None,
                                args=["--use-mock-keychain", "--password-store=basic", "--no-sandbox"])
    except Exception as e:  # noqa: BLE001
        pw.stop()
        pytest.skip("Chrome không mở được ở môi trường này: " + type(e).__name__)
    yield br
    br.close()
    pw.stop()


def mo_trang(br, trang_thai, duoi=""):
    """Trang thật với /api/state giả."""
    def tra(route):
        duong = route.request.url.split("//t.test", 1)[1].split("?")[0].split("#")[0]
        if duong == "/api/state":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(trang_thai))
        f = WEB / ("index.html" if duong == "/" else duong.lstrip("/"))
        if duong.startswith("/api/") or not f.is_file():
            return route.fulfill(status=404, body="")
        return route.fulfill(status=200, content_type=LOAI.get(f.suffix, "application/octet-stream"), body=f.read_bytes())

    p = br.new_page()
    p.route("**/*", tra)
    p.goto("http://t.test/" + duoi)
    p.wait_for_function("() => !document.documentElement.classList.contains('dang-nap')")
    p.wait_for_timeout(600)
    return p


@pytest.mark.parametrize("phien,admin,duoi,mo", [
    ("dang_xuat", None, "", "caidat"), ("dang_nhap", None, "", "caidat"), ("dang_xuat", {"ten": "A"}, "", "caidat"),
    ("dang_nhap", {"ten": "A"}, "", "nhom"), ("dang_xuat", None, "#nhatky", "nhatky")])
def test_trang_mo_mac_dinh_theo_tinh_trang_cai_va_co_icon_luat(trinh_duyet, phien, admin, duoi, mo):
    p = mo_trang(trinh_duyet, {"phien": phien, "admin": admin, "ket_noi": "song", "pham_vi_luu": "da_bat"}, duoi)
    assert p.is_visible("#" + mo) and p.is_visible("#man-phu") is (mo == "caidat")
    assert p.is_visible("#menu a[data-tab=luat]")
    p.close()


@pytest.mark.parametrize("ma", [404, 200])
def test_nut_chat_agent_chi_hien_khi_bot_co_api(trinh_duyet, ma):
    hoi = []

    def tra(route):
        duong = route.request.url.split("//t.test", 1)[1].split("?")[0]
        if duong == "/api/agent":
            hoi.append(1)
            return route.fulfill(status=ma, content_type="application/json", body='{"tin": [], "dang_lam": false}')
        f = WEB / ("index.html" if duong == "/" else duong.lstrip("/"))
        if duong.startswith("/api/") or not f.is_file():
            return route.fulfill(status=404, body="")
        return route.fulfill(status=200, content_type=LOAI.get(f.suffix, "application/octet-stream"), body=f.read_bytes())

    p = trinh_duyet.new_page()
    loi = []
    p.on("pageerror", lambda e: loi.append(str(e)))
    p.route("**/*", tra)
    p.goto("http://t.test/")
    p.wait_for_function("() => !document.documentElement.classList.contains('dang-nap')")
    for _ in range(50):
        if hoi:
            break
        p.wait_for_timeout(100)
    p.wait_for_timeout(300)
    assert hoi and not loi, loi
    assert p.is_visible("#sb-chat") is (ma == 200) and p.is_hidden("#chat-agent")
    assert "chưa hỗ trợ" not in p.inner_text("body")
    if ma == 200:  # bấm mở được panel
        p.click("#sb-chat")
        assert p.is_visible("#chat-agent")
    p.close()
