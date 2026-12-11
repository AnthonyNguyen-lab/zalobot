"""Lọc câu trả lời trước khi gửi (B6): không gửi khoá, đường máy, mã khối, bí mật đã biết."""

import re

KHOA = re.compile(
    r"sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_-]{20,}|xox[abp]-[A-Za-z0-9_-]{10,}|AKIA[A-Za-z0-9_-]{16}|AIza[A-Za-z0-9_-]{30,}"
)
DUONG = re.compile(
    r"/Users/|/home/|/private/|/var/folders/|[A-Za-z]:\\Users\\|Application Support/ZaloBot|AppData\\Local\\ZaloBot|zpw_enk|cipherKey"
)
ENV = re.compile(r"(?<![A-Za-z0-9])\.env(?![A-Za-z0-9])")
SO_DT = re.compile(r"[0-9 .+-]+")


def _so(s):
    return re.sub(r"\D", "", s)


def _dang_so(bm):
    d = _so(bm)
    return d.replace("84", "0", 1) if d.startswith("84") else d


def _co_so(chu, so):
    """Dãy chữ số trong chữ (xen đúng một dấu cách, chấm hoặc gạch) bằng số điện thoại."""
    for m in re.finditer(r"\d(?:[ .-]?\d)*", chu):
        d = m.group(0)
        d = re.sub(r"\D", "", d)
        if (d.replace("84", "0", 1) if d.startswith("84") else d) == so:
            return True
    return False


def an_toan(chu, bi_mat=(), ma_khoi=""):
    """True nếu được gửi."""
    chu = chu if isinstance(chu, str) else ""
    if KHOA.search(chu) or DUONG.search(chu) or ENV.search(chu):
        return False
    if ma_khoi and ma_khoi in chu:
        return False
    thap = chu.lower()
    for b in bi_mat:
        if not isinstance(b, str):
            continue
        if len(b) >= 5 and b.lower() in thap:
            return False
        if SO_DT.fullmatch(b) and len(_so(b)) >= 9 and _co_so(chu, _dang_so(b)):
            return False
    return True


def loc_tra_loi(cac_chu, bi_mat=(), ma_khoi=""):
    return [an_toan(c, bi_mat, ma_khoi) for c in cac_chu]
