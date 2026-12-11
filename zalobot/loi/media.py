"""Tệp nhận: tải về nhom/<thread>/media/<mã tin>.<đuôi> bằng urllib của stdlib, không cookie, như AGS (link CDN công khai).
Chỉ tải link https (như AGS không giới hạn tên miền: CDN Zalo có nhiều tên miền). Không trần dung lượng."""

import os
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from zalobot.nen import chung

KIEU_TEP = {"photo": "anh", "file": "tep", "voice": "voice", "video": "video"}
DUOI_MAC_DINH = {"anh": "jpg", "tep": "bin", "video": "mp4"}
KHUC = 1 << 16


def hop_le(link, them=()):
    """Chỉ https, cổng mặc định. them: host http loopback cho thêm (bộ chạy thử, mặc định không có)."""
    try:
        u = urlsplit(str(link))
        h = (u.hostname or "").lower()
        if h in them and u.scheme == "http" and not u.username:
            return True
        return u.scheme == "https" and u.port in (None, 443) and not u.username and bool(h)
    except ValueError:
        return False


def lay_that(link, f, han=60, them=()):
    """Tải link vào tệp đang mở f theo từng khúc. Ném OSError/URLError nếu lỗi. Chuyển hướng sang link không https bị chặn."""
    if not hop_le(link, them):
        raise ValueError("link_la")

    class _KhongNhayLung(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return super().redirect_request(req, fp, code, msg, headers, newurl) if hop_le(newurl, them) else None

    op = urllib.request.build_opener(_KhongNhayLung)
    with op.open(urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"}), timeout=han) as r:
        while True:
            k = r.read(KHUC)
            if not k:
                return
            f.write(k)


def duoi(ten_tep, link, kieu):
    for nguon in (ten_tep, urlsplit(str(link)).path):
        d = os.path.splitext(str(nguon or ""))[1].lstrip(".").lower()
        if re.fullmatch(r"[a-z0-9]{1,8}", d):
            return d
    return DUOI_MAC_DINH.get(kieu, "bin")


def luu(lay, link, thu_muc, ma_tin, ten_tep="", kieu=""):
    """Tải về <thu_muc>/<mã tin>.<đuôi>; ghi vào tệp tạm rồi đổi tên (lỗi giữa chừng không để tệp dở). Trả đường tuyệt đối."""
    ma = re.sub(r"[^A-Za-z0-9_-]", "", str(ma_tin))[:64]
    if not ma:
        raise ValueError("ma_tin")
    os.makedirs(thu_muc, exist_ok=True)
    dich = os.path.join(str(thu_muc), f"{ma}.{duoi(ten_tep, link, kieu)}")
    tam = dich + ".tmp"
    try:
        with open(tam, "wb") as f:
            lay(link, f)
        chung.thu_lai(lambda: os.replace(tam, dich))
    except BaseException:
        try:
            chung.thu_lai(lambda: os.path.exists(tam) and os.unlink(tam))
        except OSError:
            pass
        raise
    return dich
