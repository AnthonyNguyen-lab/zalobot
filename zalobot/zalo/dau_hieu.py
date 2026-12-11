"""Dấu hiệu nhận biết trang Zalo Web (đăng nhập, màn QR) và các hàm kiểm chuỗi. Mọi selector nằm ở đây; so khớp TOÀN chuỗi."""

import re
from urllib.parse import urlparse

URL_ZALO = "https://chat.zalo.me"
APP_GOC = "#app-page"  # chỉ có sau khi đăng nhập xong
DANH_SACH_HOI_THOAI = "#conversationList [anim-data-id]"
HOST_API = re.compile(r"https://([a-z0-9-]+\.)*zalo\.me")
WS_URL = re.compile(r"wss://([a-z0-9-]+\.)*zalo\.me([/?][!-~]*)?")
MA_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
CHI_SO = re.compile(r"[0-9]+")
JS_UID_BOT = "() => localStorage.getItem('sh_zlast_uid')"


def kiem_chuoi(loai, chu):
    """loai: host_api | ws_url | ma_id. Dùng fullmatch (dấu $ cho lọt ký tự xuống dòng cuối)."""
    mau = {"host_api": HOST_API, "ws_url": WS_URL, "ma_id": MA_ID}.get(loai)
    return bool(mau and isinstance(chu, str) and mau.fullmatch(chu))


def ws_hop_le(url):
    return kiem_chuoi("ws_url", str(url or ""))


def so_nguyen_chuoi(v):
    """uidFrom, idTo hợp lệ: chuỗi toàn chữ số ASCII không rỗng, hoặc số nguyên >= 0 (không phải True/False). Trả chuỗi hoặc None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return str(v) if v >= 0 else None
    if isinstance(v, str) and v.isascii() and CHI_SO.fullmatch(v):
        return v
    return None


def trang_dang_nhap(url, co_app):
    """'dang_nhap' khi ở màn chat đã dựng xong; 'qr' khi ở id.zalo.me; 'cho' khi chưa rõ (đang chuyển hướng)."""
    host = (urlparse(str(url or "")).hostname or "").lower()
    if host == "id.zalo.me":
        return "qr"
    return "dang_nhap" if (host == "chat.zalo.me" and co_app) else "cho"
