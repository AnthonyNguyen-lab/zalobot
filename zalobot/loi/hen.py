"""Nhắc hẹn do máy giữ (bảng hen trong DB): đọc giờ/lặp, tính lần chạy kế, khoá (hẹn, giờ hẹn) chống chạy lặp.
Đồng hồ do người gọi đưa vào; không gọi Zalo, không gọi bộ não."""

import os
import re
import time
from datetime import datetime, time as gio_trong_ngay, timedelta

THU = {"T2": 0, "T3": 1, "T4": 2, "T5": 3, "T6": 4, "T7": 5, "CN": 6}
GIO_PHUT = re.compile(r"([01]?\d|2[0-3]):([0-5]\d)")
NGAY_GIO = re.compile(r"(\d{4})-(\d\d)-(\d\d) ([01]?\d|2[0-3]):([0-5]\d)")
SAU = re.compile(r"\+(\d{1,6})")
TOI_DA_CHU = 500


def doc_lap(lap):
    """'mot_lan' | 'hang_ngay' | danh sách thứ (list hoặc chuỗi cách nhau dấu phẩy) -> chuỗi lưu; sai thì ValueError."""
    if isinstance(lap, str):
        k = lap.strip().lower()
        if k in ("mot_lan", "hang_ngay"):
            return k
        lap = [x for x in re.split(r"[,\s]+", lap.strip()) if x]
    if not isinstance(lap, list) or not lap or any(not isinstance(x, str) or x.strip().upper() not in THU for x in lap):
        raise ValueError("lap")
    ds = {x.strip().upper() for x in lap}
    return ",".join(k for k in THU if k in ds)


def ke_tiep(lap, gio, sau):
    """Lần chạy đầu tiên SAU thời điểm sau (epoch) của hẹn lặp: giờ HH:MM, ngày thoả lap."""
    h, m = map(int, GIO_PHUT.fullmatch(gio).groups())
    ngay = datetime.fromtimestamp(sau).date()
    for i in range(9):
        d = ngay + timedelta(days=i)
        if lap == "hang_ngay" or d.weekday() in {THU[x] for x in lap.split(",")}:
            t = datetime.combine(d, gio_trong_ngay(h, m)).timestamp()
            if t > sau:
                return t
    raise ValueError("lap")


def doc_hen(gio, lap, bay_gio):
    """Trả (lap lưu, giờ lưu, lần chạy kế). gio: 'HH:MM', 'YYYY-MM-DD HH:MM' hay '+N' (N phút nữa); hẹn lặp chỉ nhận 'HH:MM'. Sai: ValueError."""
    lap, gio = doc_lap(lap), gio.strip() if isinstance(gio, str) else ""
    if lap != "mot_lan":
        if not GIO_PHUT.fullmatch(gio):
            raise ValueError("gio")
        return lap, gio, ke_tiep(lap, gio, bay_gio)
    if SAU.fullmatch(gio):
        ke = bay_gio + int(gio[1:]) * (1 if os.environ.get("ZALO_HEN_DON_VI") == "giay" else 60)  # đơn vị giây: cho bộ chấm
    elif GIO_PHUT.fullmatch(gio):
        ke = ke_tiep("hang_ngay", gio, bay_gio)
    elif NGAY_GIO.fullmatch(gio):
        y, mo, d, h, mi = map(int, NGAY_GIO.fullmatch(gio).groups())
        ke = datetime(y, mo, d, h, mi).timestamp()
    else:
        raise ValueError("gio")
    if ke <= bay_gio:
        raise ValueError("qua_khu")
    return lap, datetime.fromtimestamp(ke).strftime("%Y-%m-%d %H:%M"), ke


def kiem(ts, bay_gio):
    """Tham số hen_tao có hợp lệ không (thuần, cho Ep)."""
    nd = ts.get("noi_dung")
    if not isinstance(nd, str) or not nd.strip() or len(nd) > TOI_DA_CHU:
        return False
    try:
        doc_hen(ts.get("gio"), ts.get("lap"), bay_gio)
    except (ValueError, OverflowError, OSError):
        return False
    return True


def ma_so(ma):
    """'h3' hoặc '3' -> 3; sai -> None."""
    m = re.fullmatch(r"h?(\d{1,9})", str(ma).strip().lower()) if isinstance(ma, (str, int)) and not isinstance(ma, bool) else None
    return int(m.group(1)) if m else None


def hien(r):
    return {"id": "h%d" % r["id"], "thread": r["thread"], "gio": r["gio"], "lap": r["lap"], "noi_dung": r["noi_dung"],
            "ke": r["ke"], "truoc": r["truoc"], "tao": r["tao"], "trang_thai": r["trang_thai"]}


class Hen:
    def __init__(self, db, dong_ho=time.time):
        self.db, self.dong_ho = db, dong_ho

    def tao(self, thread, uid, gio, lap, noi_dung):
        t = self.dong_ho()
        lap, gio, ke = doc_hen(gio, lap, t)
        i = self.db.chay("INSERT INTO hen(thread, gio, lap, noi_dung, uid, ke, trang_thai, tao) VALUES(?, ?, ?, ?, ?, ?, 'cho', ?)",
                         (str(thread), gio, lap, noi_dung.strip(), str(uid), ke, t)).lastrowid
        return "h%d" % i, gio, lap, ke

    def xem(self, thread=None):
        """Hẹn còn hiệu lực (của một thread hoặc tất cả), theo lần chạy kế."""
        sql, tham = "SELECT * FROM hen WHERE trang_thai='cho'", ()
        if thread is not None:
            sql, tham = sql + " AND thread=?", (str(thread),)
        return [hien(r) for r in self.db.cac_hang(sql + " ORDER BY ke, id", tham)]

    def co(self, thread, ma):
        i = ma_so(ma)
        return i is not None and bool(self.db.hang("SELECT 1 FROM hen WHERE id=? AND thread=? AND trang_thai='cho'", (i, str(thread))))

    def xoa(self, thread, ma):
        i = ma_so(ma)
        n = i is not None and self.db.chay("UPDATE hen SET trang_thai='xoa' WHERE id=? AND thread=? AND trang_thai='cho'", (i, str(thread))).rowcount
        return bool(n)

    def xoa_web(self, ma):
        """Admin xoá trên web: theo mã, không cần thread."""
        i = ma_so(ma)
        n = i is not None and self.db.chay("UPDATE hen SET trang_thai='xoa' WHERE id=? AND trang_thai='cho'", (i,)).rowcount
        return bool(n)

    def den_han(self, t):
        return self.db.cac_hang("SELECT * FROM hen WHERE trang_thai='cho' AND ke<=? ORDER BY ke, id", (t,))

    def nhan(self, h):
        """Khoá (hẹn, giờ hẹn): True cho đúng MỘT người gọi; vòng khác hay lần chạy lại thấy False thì bỏ qua."""
        return self.db.chay("INSERT OR IGNORE INTO hen_chay(hen_id, gio_hen) VALUES(?, ?)", (h["id"], h["ke"])).rowcount > 0

    def doi(self, h, t, chay):
        """Dời hẹn sau khi chốt: một lần -> xong/bo_lo; lặp -> lần kế tính từ giờ hiện tại (không chạy bù)."""
        if h["lap"] == "mot_lan":
            self.db.chay("UPDATE hen SET trang_thai=?, truoc=COALESCE(?, truoc) WHERE id=? AND trang_thai='cho'",
                         ("xong" if chay else "bo_lo", h["ke"] if chay else None, h["id"]))
        else:
            self.db.chay("UPDATE hen SET ke=?, truoc=COALESCE(?, truoc) WHERE id=? AND trang_thai='cho'",
                         (ke_tiep(h["lap"], h["gio"], max(t, h["ke"])), h["ke"] if chay else None, h["id"]))
