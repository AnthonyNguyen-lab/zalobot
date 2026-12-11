"""Vòng đọc và lưu: cầu -> (tin) -> DB theo phạm vi lưu; tin của nick bot đi qua sổ để biết là bot gửi hay người gõ tay."""

import logging
import re
import time

from zalobot.loi.so_tin import SoTin

log = logging.getLogger("vong")


# Tin không phải chữ thường do máy sinh ("[webchat]", "[group.poll]"...) dội về ngay sau một hành động MCP của bot ở cùng thread: không phải tay.
HE_THONG = re.compile(r"\[[a-z0-9._-]{1,32}\]")
CUA_SO_HANH_DONG_MS = (-10000, 60000)  # giờ tin trừ giờ hành động


class Vong:
    def __init__(self, db, cau, trang_thai=None, dong_ho=time.time, sau_luu=None, truoc_luu=None):
        self.db, self.cau, self.tt, self.dong_ho, self.sau_luu = db, cau, trang_thai, dong_ho, sau_luu
        self.truoc_luu = truoc_luu  # thấy MỌI tin kể cả thread chưa bật (mã admin đến từ chat riêng chưa bật)
        self.so = SoTin(db)

    def he_thong(self, t):
        if not HE_THONG.fullmatch(str(t.get("chu", ""))):
            return False
        d = int(self.db.kv_lay("hd_" + str(t["thread"]), "0") or 0)  # Tram ghi giờ hành động MCP cuối của thread
        return d > 0 and CUA_SO_HANH_DONG_MS[0] <= int(t["gio"]) - d <= CUA_SO_HANH_DONG_MS[1]

    def luu(self, t):
        """Lưu MỘT tin theo phạm vi hiện tại. Trả 'luu' | 'trung' | 'dem'. Phạm vi đọc lại từ DB ở mỗi tin (đổi có hiệu lực từ tin kế)."""
        lay = bool(t.get("lay_lai"))
        if self.truoc_luu and not lay:  # tin cũ không được làm mã admin sống lại
            self.truoc_luu(t)
        if self.db.pham_vi() == "da_bat" and t["thread"] not in self.db.da_bat():
            self.db.tang_dem(t["thread"])
            self.db.kv_dat("loai_" + t["thread"], t["loai"])  # để web biết đây là nhóm hay chat riêng khi admin bật nghe
            return "dem"
        tay = 0
        # tin của nick trong khung cũ = tin dội, không phải tin tay mới; tin hệ thống do hành động của bot cũng không phải tay
        if t.get("la_nick_bot") and not lay and not self.he_thong(t):
            tay = 1 if self.so.khop(t["thread"], t["chu"], t.get("cli_msg_id") or None, t["msg_id"], t["gio"]) == "tay" else 0
        if not self.db.luu_tin(t, tay):
            return "trung"
        if lay:  # số tin lấy lại được (web hiện cạnh khoảng sót; Zalo có thể trả không đủ)
            self.db.kv_dat("lay_lai_so", str(int(self.db.kv_lay("lay_lai_so") or 0) + 1))
        if self.sau_luu:
            self.sau_luu({**t, "tay": bool(tay)})
        return "luu"

    def buoc(self):
        n = 0
        for t in self.cau.fetch_new():
            try:
                self.luu(t)
                n += 1
            except Exception as e:  # noqa: BLE001 - một tin lỗi không được làm sập vòng
                log.warning("lưu tin lỗi %s", type(e).__name__)
        if self.tt:
            self.tt.dat(tin_da_luu=self.db.so_tin(), vong_luc=int(self.dong_ho()))
        return n

    def chay(self, giay, nghi_ms=200):
        han = self.dong_ho() + giay
        while self.dong_ho() < han:
            self.buoc()
            self.cau.wait(nghi_ms)
        return self.db.so_tin()
