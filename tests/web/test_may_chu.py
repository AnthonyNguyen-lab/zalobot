import http.client
import json
import re
import sys
import threading

import pytest

from tests.helpers import tam
from zalobot.loi import db as kho
from zalobot.nen import trang_thai
from zalobot.web import may_chu


class May:
    def __init__(self, thu_muc=None):
        self.thu_muc = thu_muc or tam()
        self.db = kho.DB(self.thu_muc / "w.db")
        self.tt = trang_thai.TrangThai(self.thu_muc / "STATUS")
        self.may, self.kho = may_chu.tao_may_chu(0, self.thu_muc, self.db, self.tt)
        self.cong = self.may.server_address[1]
        threading.Thread(target=self.may.serve_forever, daemon=True).start()

    def dung(self):
        self.may.shutdown()
        self.may.server_close()

    def goi(self, method, duong, cookie=None, host=None, origin=None, than=None, cl=None):
        c = http.client.HTTPConnection("127.0.0.1", self.cong, timeout=5)
        h = {"Host": host or f"127.0.0.1:{self.cong}"}
        if cookie:
            h["Cookie"] = cookie
        if origin:
            h["Origin"] = origin
        b = None if than is None else json.dumps(than).encode()
        if cl is not None:
            h["Content-Length"] = cl
        c.putrequest(method, duong, skip_host=True, skip_accept_encoding=True)
        for k, v in h.items():
            c.putheader(k, v)
        if b is not None and cl is None:
            c.putheader("Content-Length", str(len(b)))
        c.endheaders(b if cl is None else None)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read().decode("utf-8", "replace")

    def dang_nhap(self):
        t = self.kho.them_token()
        st, h, _ = self.goi("GET", "/?t=" + t)
        assert st == 200
        return "zb=" + re.search(r"zb=([\w-]+)", h["Set-Cookie"]).group(1), t

    @property
    def goc(self):
        return f"http://127.0.0.1:{self.cong}"


@pytest.fixture()
def may():
    m = May()
    yield m
    m.dung()


def test_d1_12_state_khong_cookie_401(may):
    assert may.goi("GET", "/api/state")[0] == 401


def test_d1_12_trang_goc_khong_cookie_khong_cap_trang(may):
    assert may.goi("GET", "/")[0] == 401


def test_d1_12_token_dung_cap_cookie_httponly_samesite_khong_het_han(may):
    _, h, _ = may.goi("GET", "/?t=" + may.kho.them_token())
    ck = h["Set-Cookie"]
    assert "HttpOnly" in ck and "SameSite=Strict" in ck
    assert int(re.search(r"Max-Age=(\d+)", ck).group(1)) >= 315360000


def test_d1_12_token_chi_dung_mot_lan(may):
    t = may.kho.them_token()
    assert "zb=" in may.goi("GET", "/?t=" + t)[1].get("Set-Cookie", "")
    assert "zb=" not in may.goi("GET", "/?t=" + t)[1].get("Set-Cookie", "")


def test_d1_12_token_sai_khong_cap_cookie(may):
    st, h, _ = may.goi("GET", "/?t=" + "x" * 32)
    assert st == 401 and "Set-Cookie" not in h


def test_d1_12_host_la_403(may):
    ck, _ = may.dang_nhap()
    assert may.goi("GET", "/api/state", ck, host="evil.example:%d" % may.cong)[0] == 403
    assert may.goi("GET", "/api/state", ck, host="localhost:%d" % may.cong)[0] == 403


def test_d1_12_state_mac_dinh_da_bat(may):
    ck, _ = may.dang_nhap()
    st, _, b = may.goi("GET", "/api/state", ck)
    assert st == 200 and json.loads(b)["pham_vi_luu"] == "da_bat"


def test_d1_12_post_pham_vi_doi_duoc(may):
    ck, _ = may.dang_nhap()
    assert may.goi("POST", "/api/pham-vi-luu", ck, origin=may.goc, than={"pham_vi_luu": "moi_tin"})[0] == 200
    assert json.loads(may.goi("GET", "/api/state", ck)[2])["pham_vi_luu"] == "moi_tin"


def test_d1_12_post_thu_tu_kiem_cookie_roi_origin(may):
    ck, _ = may.dang_nhap()
    b = {"pham_vi_luu": "moi_tin"}
    assert may.goi("POST", "/api/pham-vi-luu", None, origin=may.goc, than=b)[0] == 401
    assert may.goi("POST", "/api/pham-vi-luu", ck, than=b)[0] == 403
    assert may.goi("POST", "/api/pham-vi-luu", ck, origin="http://evil.example", than=b)[0] == 403


@pytest.mark.parametrize("cl,ma", [("-1", 400), ("abc", 400), ("", 400), ("+5", 400), ("1000000000", 413), ("65537", 413)])
def test_d1_12_content_length_tra_loi_ngay(may, cl, ma):
    ck, _ = may.dang_nhap()
    assert may.goi("POST", "/api/pham-vi-luu", ck, origin=may.goc, cl=cl)[0] == ma


def test_d1_12_pham_vi_la_bi_tu_choi(may):
    ck, _ = may.dang_nhap()
    assert may.goi("POST", "/api/pham-vi-luu", ck, origin=may.goc, than={"pham_vi_luu": "het"})[0] == 400
    assert may.db.pham_vi() == "da_bat"


def test_d1_12_cookie_song_qua_khoi_dong_lai_chi_luu_ban_bam():
    m = May()
    ck, _ = m.dang_nhap()
    thu_muc = m.thu_muc
    m.dung()
    m2 = May(thu_muc)
    try:
        assert m2.goi("GET", "/api/state", ck)[0] == 200
        gt = ck.split("=")[1].encode()
        for p in thu_muc.rglob("*"):
            if p.is_file():
                assert gt not in p.read_bytes()
                assert sys.platform == "win32" or p.stat().st_mode & 0o077 == 0  # Windows không có bit quyền kiểu POSIX (st_mode luôn 0o666); khoá bằng ACL thư mục dữ liệu
    finally:
        m2.dung()


def test_d1_12_thoat_mat_hieu_luc(may):
    ck, _ = may.dang_nhap()
    assert may.goi("POST", "/api/thoat", ck, than={})[0] == 403
    assert may.goi("POST", "/api/thoat", ck, origin=may.goc, than={})[0] == 200
    assert may.goi("GET", "/api/state", ck)[0] == 401


def test_d1_12_trang_co_khoi_va_phan_bat_buoc(may):
    ck, _ = may.dang_nhap()
    html = may.goi("GET", "/", ck)[2]
    for k in ('data-khoi="K1"', 'data-khoi="C1"', 'data-phan="thoat"', 'data-phan="pham-vi-luu"', 'data-phan="ten-nick"'):
        assert k in html
    assert not re.search(r"<canvas|<img", html)


def test_d1_12_chu_hien_khong_co_tu_cam(may):
    ck, _ = may.dang_nhap()
    chu = " ".join(may.goi("GET", p, ck)[2] for p in ("/", "/app.js"))
    chu = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", chu, flags=re.S)
    for p in (r"(?<![\wÀ-ỹ])anh(?![\wÀ-ỹ])", "(?<![\\wÀ-ỹ])ch\u1ee7(?! đề| động| yếu| nhật| ý)", r"đợt", r"Đ\d-\d", r"dot\d", "z" + "ca"):
        assert not re.search(p, chu, re.I), p


def test_d1_10_api_khong_tra_noi_dung_tin(may):
    may.db.dat_pham_vi("moi_tin")
    may.db.luu_tin(dict(msg_id="m", thread="t", uid="u", chu="BÍ MẬT-XYZ", gio=1, loai="rieng"))
    ck, _ = may.dang_nhap()
    for p in ("/api/state", "/", "/app.js"):
        assert "BÍ MẬT-XYZ" not in may.goi("GET", p, ck)[2]


def test_d1_12_state_phan_anh_trang_thai_bot(may):
    may.tt.dat(ket_noi="mat", phien="dang_xuat", ten_nick="Bot thử")
    ck, _ = may.dang_nhap()
    s = json.loads(may.goi("GET", "/api/state", ck)[2])
    assert (s["ket_noi"], s["phien"], s["ten_nick"]) == ("mat", "dang_xuat", "Bot thử")


def test_d1_12_mo_cua_so_ghi_yeu_cau(may):
    ck, _ = may.dang_nhap()
    assert may.goi("POST", "/api/mo-cua-so", ck, origin=may.goc, than={})[0] == 200
    assert json.loads(may.goi("GET", "/api/state", ck)[2])["yeu_cau_mo_cua_so"] is True


def test_chi_nghe_127_0_0_1(may):
    assert may.may.server_address[0] == "127.0.0.1"


def test_6_app_js_gan_dau_ban_khop_state_de_tab_cu_tu_tai_lai(may):
    ck, _ = may.dang_nhap()
    st, h, js = may.goi("GET", "/app.js", cookie=ck)
    ban = re.match(r'const BAN = "(\w+)";', js).group(1)
    _, _, s = may.goi("GET", "/api/state", cookie=ck)
    assert st == 200 and json.loads(s)["ban"] == ban and h["Cache-Control"] == "no-store"
