"""Đợt 20: tự cập nhật (C3: KiemBan, /api/ban-moi)."""

import json
import http.server
import threading
from pathlib import Path
import pytest

from tests.web.test_api_dot2 import goi, may  # noqa: F401 - fixture dùng chung
from zalobot.loi.cap_nhat import KiemBan, REPO


class MayChuGia(http.server.HTTPServer):
    pass


class HandlerGia(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == f"/repos/{REPO}/releases/latest":
            self.send_response(self.server.code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(self.server.tra).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


@pytest.fixture()
def gh_gia(monkeypatch):
    srv = MayChuGia(("127.0.0.1", 0), HandlerGia)
    srv.code = 200
    srv.tra = {
        "tag_name": "v0.12.0",
        "body": "Ghi chú phát hành mới",
        "assets": [
            {"name": "ZaloBot-0.12.0.zip", "browser_download_url": "https://github.com/AnthonyNguyen-lab/zalobot/releases/download/v0.12.0/ZaloBot-0.12.0.zip"},
            {"name": "ZaloBot-0.12.0.zip.sha256", "browser_download_url": "https://github.com/AnthonyNguyen-lab/zalobot/releases/download/v0.12.0/ZaloBot-0.12.0.zip.sha256"}
        ]
    }
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()


def test_20_3_kiem_ban_co_moi_va_khong_doi(gh_gia):
    # Dùng hàm mo giả trực tiếp gọi máy chủ giả mà không qua url_hop_le của urllib,
    # vì KiemBan.kiem() gọi `self.mo(req, timeout=10)`
    import urllib.request
    cong = gh_gia.server_address[1]

    class MoGia:
        def __init__(self, c):
            self.cong = c
        def __call__(self, req, timeout=10):
            # đổi https://api.github.com/... thành http://127.0.0.1:cong/...
            url = req.full_url.replace("https://api.github.com", f"http://127.0.0.1:{self.cong}")
            return urllib.request.urlopen(url, timeout=timeout)

    kb = KiemBan("0.10.3", mo=MoGia(cong), dong_ho=lambda: 1000.0)
    res = kb.kiem(ep=True)
    assert res["co_moi"] is True
    assert res["ban"] == "0.12.0"
    assert res["cap_nhat_duoc"] is True
    assert "Ghi chú" in res["ghi_chu"]
    assert res["loi"] is None

    # Nhịp 600 giây: gọi lại ngay không gọi mạng (trả kết quả cũ)
    ban_dau = kb.luc
    res2 = kb.kiem(ep=False)
    assert res2["ban"] == "0.12.0"
    assert kb.luc == ban_dau


def test_20_3_api_ban_moi_can_cookie(may, monkeypatch):
    from zalobot.loi import cap_nhat
    from zalobot.loi.cap_nhat import KiemBan
    from zalobot import __version__
    import json

    dem = 0
    def mo_dem(req, timeout=10):
        nonlocal dem
        dem += 1
        data = {
            "tag_name": "v0.12.0",
            "body": "Ghi chu",
            "assets": [
                {"name": "ZaloBot-0.12.0.zip", "browser_download_url": "https://github.com/AnthonyNguyen-lab/zalobot/releases/download/v0.12.0/ZaloBot-0.12.0.zip"},
                {"name": "ZaloBot-0.12.0.zip.sha256", "browser_download_url": "https://github.com/AnthonyNguyen-lab/zalobot/releases/download/v0.12.0/ZaloBot-0.12.0.zip.sha256"}
            ]
        }
        class Resp:
            def read(self, n=-1):
                return json.dumps(data).encode("utf-8")
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
        return Resp()

    monkeypatch.setattr(cap_nhat, '_mot_kiem_ban', KiemBan(__version__, mo=mo_dem))

    cong, ck, app = may
    # Có cookie -> 200
    st, r = goi(cong, ck, "GET", "/api/ban-moi")
    assert st == 200
    assert "ban_hien" in r
    assert "co_moi" in r
    assert dem == 1

    # Không cookie -> 401
    st, r = goi(cong, "", "GET", "/api/ban-moi")
    assert st == 401
    assert dem == 1


def test_20_3_kiem_ban_nhip_loi_va_tu_choi_mang_that(monkeypatch):
    """(3) Không gọi mạng thật, đếm số lần gọi mo; (4) mảng lỗi URLError -> nhịp 600s + can_kiem_ngay theo NHIP_LOI."""
    from urllib.error import URLError

    dem = 0
    def mo_dem(req, timeout=10):
        nonlocal dem
        dem += 1
        raise URLError("mat mang")

    thoi_gian = 1000.0
    kb = KiemBan("0.10.3", mo=mo_dem, dong_ho=lambda: thoi_gian)

    # 3 lần gọi liên tiếp trong vòng 600 giây -> mo chỉ bị gọi 1 lần (các lần sau trả kết quả cũ từ cache lan_thu)
    for _ in range(3):
        r = kb.kiem(ep=False)
        assert r["loi"] is not None
    assert dem == 1

    # Kiểm tra can_kiem_ngay sau lỗi: trong 3600 giây đầu sau lần thử lỗi -> False
    thoi_gian = 1000.0 + 500.0
    assert kb.can_kiem_ngay() is False

    # Sau 3600 giây kể từ lần thử lỗi -> True (để thử lại tối đa 1 lần/giờ)
    thoi_gian = 1000.0 + 3700.0
    assert kb.can_kiem_ngay() is True

    # Monkeypatch singleton kiem_ban_dung_chung hoac kiem tra ZALOBOT_GH_API
    from zalobot.loi import cap_nhat
    monkeypatch.setattr(cap_nhat, "_mot_kiem_ban", KiemBan("0.10.3", mo=mo_dem))
    assert cap_nhat.kiem_ban_dung_chung().mo is mo_dem
