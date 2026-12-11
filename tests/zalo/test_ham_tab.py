"""ham_tab.js chạy THẬT trong Chrome (cờ khoá giả --use-mock-keychain, hồ sơ tạm, trang giả chat.zalo.me qua route)."""

import base64
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote

import pytest
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from zalobot.nen import chung


TEXT_JS = (Path(__file__).resolve().parents[2] / "zalobot" / "zalo" / "ham_tab.js").read_text(encoding="utf-8")
JS = "() => (" + TEXT_JS + "\n)"  # Playwright tự gọi hàm là kết quả biểu thức; bọc để lấy NGUYÊN hàm
KHOA_PHIEN = bytes(range(32))
CO_CHROME = ["--use-mock-keychain", "--password-store=basic"]


def aes(khoa, mode, du):
    c = Cipher(algorithms.AES(khoa), modes.CBC(bytes(16)))
    if mode == "enc":
        p = padding.PKCS7(128).padder()
        e = c.encryptor()
        return e.update(p.update(du) + p.finalize()) + e.finalize()
    d = c.decryptor()
    u = padding.PKCS7(128).unpadder()
    return u.update(d.update(du) + d.finalize()) + u.finalize()


def khoa_dang_nhap(q):
    n = hashlib.md5(q["zcid_ext"][0].encode()).hexdigest().upper()
    z = q["zcid"][0]
    return (n[0::2][:8] + z[0::2][:12] + z[1::2][::-1][:12]).encode()


class MayGia:
    """Giả lập Zalo: getLoginInfo (mã hoá bằng khoá suy ra từ yêu cầu) và một đường gửi."""

    def __init__(self, co_khoa=True, loi_dang_nhap=False):
        self.dang_nhap, self.gui, self.co_khoa, self.loi = 0, [], co_khoa, loi_dang_nhap
        self.sai_chu_ky = False

    def xu_ly(self, route):
        req = route.request
        h = {"access-control-allow-origin": "https://chat.zalo.me", "access-control-allow-credentials": "true"}
        if "getLoginInfo" in req.url:
            self.dang_nhap += 1
            q = parse_qs(req.url.split("?", 1)[1])
            sig = "zsecuregetlogininfo" + "".join(q[k][0] for k in sorted(k for k in q if k not in ("signkey", "nretry")))
            self.sai_chu_ky = self.sai_chu_ky or hashlib.md5(sig.encode()).hexdigest() != q["signkey"][0]
            if self.loi:
                return route.fulfill(status=200, headers=h, body=json.dumps({"error_code": 1}))
            info = {"uid": "1234", "display_name": "Nick thử", "zpw_service_map_v3": {"chat": ["https://chat.zalo.me"],
                    "group": ["https://x.evil.com"]}}
            if self.co_khoa:
                info["zpw_enk"] = base64.b64encode(KHOA_PHIEN).decode()
            du = base64.b64encode(aes(khoa_dang_nhap(q), "enc", json.dumps({"data": info}).encode())).decode()
            return route.fulfill(status=200, headers=h, body=json.dumps({"error_code": 0, "data": quote(du)}))
        params = parse_qs(req.post_data or "")["params"][0]
        self.gui.append(json.loads(aes(KHOA_PHIEN, "dec", base64.b64decode(params))))
        return route.fulfill(status=200, headers=h, body=json.dumps({"error_code": 0}))


@pytest.fixture()
def tab():
    from playwright.sync_api import sync_playwright

    chrome = chung.duong_chrome()
    with sync_playwright() as pw:
        try:  # Chrome thật của máy nếu có (hộp cát chấm cần --no-sandbox: mặc định của Playwright)
            br = pw.chromium.launch(executable_path=chrome if chrome and os.path.exists(chrome) else None, args=CO_CHROME)
        except Exception as e:  # noqa: BLE001 - hộp cát cấm ghi /private/var/folders thì Chrome không dựng được socket
            pytest.skip("Chrome không mở được ở môi trường này: " + type(e).__name__)
        yield br
        br.close()


def mo_tab(br, may):
    pg = br.new_page()
    pg.route("https://chat.zalo.me/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<html></html>")
             if r.request.url.rstrip("/") == "https://chat.zalo.me" else may.xu_ly(r))
    pg.route("https://wpa.chat.zalo.me/**", may.xu_ly)
    pg.goto("https://chat.zalo.me/")
    pg.evaluate("localStorage.setItem('z_uuid', '12345678-1234-1234-1234-123456789abc')")
    return pg, pg.evaluate_handle(JS)


def goi(h, op, a=None):
    return h.evaluate("(f, x) => f(x[0], x[1])", [op, a])


def test_d1_18_lay_dang_nhap_mot_lan_cho_nhieu_lenh(tab):
    may = MayGia()
    _, h = mo_tab(tab, may)
    for _ in range(20):
        assert goi(h, "me")["uid"] == "1234"
    r = goi(h, "hosts")
    assert may.dang_nhap == 1 and r["lan_lay_dang_nhap"] == 1 and not may.sai_chu_ky


def test_d1_18_tai_lai_trang_thi_lay_lai_dang_nhap(tab):
    may = MayGia()
    pg, h = mo_tab(tab, may)
    goi(h, "me")
    pg.reload()
    pg.evaluate("localStorage.setItem('z_uuid', '12345678-1234-1234-1234-123456789abc')")
    assert goi(pg.evaluate_handle(JS), "me")["lan_lay_dang_nhap"] == 1 and may.dang_nhap == 2


def test_d1_18_khoa_khong_tra_ve_python_va_khong_gan_window(tab):
    may = MayGia()
    pg = tab.new_page()
    pg.route("https://chat.zalo.me/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<html></html>"))
    pg.goto("https://chat.zalo.me/")
    truoc = set(pg.evaluate("Object.getOwnPropertyNames(window)"))
    pg, h = mo_tab(tab, may)
    chu = json.dumps([goi(h, "me"), goi(h, "hosts")])
    assert base64.b64encode(KHOA_PHIEN).decode() not in chu and "zpw_enk" not in chu and "imei" not in chu
    assert set(pg.evaluate("Object.getOwnPropertyNames(window)")) - truoc == set()


def test_d1_06_goi_gui_tin_voi_cli_do_python_cap_va_thay_imei(tab):
    may = MayGia()
    _, h = mo_tab(tab, may)
    a = {"host": "https://chat.zalo.me", "duong": "/api/message/sms", "tham": {"message": "xin chào", "clientId": 1700000000001234,
         "imei": "{imei}", "toid": "42"}}
    r = goi(h, "goi", a)
    assert r["ok"] and r["ma"] == 0
    g = may.gui[0]
    assert g["clientId"] == 1700000000001234 and g["message"] == "xin chào" and g["imei"].startswith("12345678-1234")


@pytest.mark.parametrize("host,duong", [("https://x.evil.com", "/api/message/sms"), ("https://evil.com", "/api/a"),
                                        ("http://chat.zalo.me", "/api/a"), ("https://chat.zalo.me", "/khac/a"),
                                        ("https://chat.zalo.me", "/api/../x")])
def test_d1_10_goi_tu_choi_host_hoac_duong_la(tab, host, duong):
    may = MayGia()
    _, h = mo_tab(tab, may)
    r = goi(h, "goi", {"host": host, "duong": duong, "tham": {"a": 1}})
    assert not r["ok"] and r["loi"] in ("host", "duong") and may.gui == []


def test_d1_06_thieu_zpw_enk_khong_gui(tab):
    may = MayGia(co_khoa=False)
    _, h = mo_tab(tab, may)
    r = goi(h, "goi", {"host": "https://chat.zalo.me", "duong": "/api/message/sms", "tham": {"message": "x"}})
    assert not r["ok"] and r["loi"] == "thieu_khoa" and may.gui == []


def test_d1_18_phan_hoi_loi_dang_nhap_chi_thu_lai_sau_mot_phut(tab):
    may = MayGia(loi_dang_nhap=True)
    _, h = mo_tab(tab, may)
    assert goi(h, "me")["loi"] == "getLoginInfo"
    assert goi(h, "me")["loi"] == "cho_1_phut" and may.dang_nhap == 1


def test_d1_06_op_la_bi_tu_choi(tab):
    _, h = mo_tab(tab, MayGia())
    assert goi(h, "xoa_het")["loi"] == "op"
