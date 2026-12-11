"""Đặt admin bằng mã 6 số trên web. Thuần logic: đồng hồ và nguồn ngẫu nhiên do người gọi đưa vào."""

import re
import secrets

HAN_MA, SAI_UID, KHOA_UID, SAI_CHUNG, KHOA_CHUNG = 600, 5, 900, 30, 900
SAU_CHU_SO = re.compile(r"[0-9]{6}")


def sinh_ma(nguon=secrets.randbelow):
    return "%06d" % nguon(1_000_000)


class Admin:
    def __init__(self, bot_uid):
        self.bot_uid, self.admin, self.ma, self.luc_sinh, self.ung_vien, self.luc_uv = bot_uid, None, None, 0, None, 0
        self.sai, self.khoa, self.sai_chung, self.khoa_chung = {}, {}, [], -1

    def sinh(self, t, ma):
        self.ma, self.luc_sinh, self.ung_vien = ma, t, None

    def _con(self, t):
        return self.ma is not None and t - self.luc_sinh <= HAN_MA

    def tin(self, t, uid, thread_loai, chu, gio, msg_id):
        self._het_han_uv(t)
        if not self._con(t):
            return
        if thread_loai == "nhom":
            if self.ma in str(chu):
                self.ma = None
            return
        if uid in (self.bot_uid, "0") or not isinstance(msg_id, str) or not msg_id or gio / 1000 < self.luc_sinh:
            return
        if t < self.khoa.get(uid, -1) or t < self.khoa_chung:
            return
        c = str(chu).strip()
        if not (len(c) == 6 and SAU_CHU_SO.fullmatch(c) and c.isascii()):
            return
        if c == self.ma:
            self.ung_vien, self.luc_uv, self.ma = uid, t, None
            return
        self.sai[uid] = self.sai.get(uid, 0) + 1
        if self.sai[uid] >= SAI_UID:
            self.khoa[uid], self.sai[uid] = t + KHOA_UID, 0
        self.sai_chung = [s for s in self.sai_chung if t - s <= 600] + [t]
        if len(self.sai_chung) >= SAI_CHUNG:
            self.khoa_chung = t + KHOA_CHUNG

    def _het_han_uv(self, t):
        if self.ung_vien and t - self.luc_uv > HAN_MA:
            self.ung_vien = None

    def xac_nhan(self, t, id_hop_le, ten, cookie):
        self._het_han_uv(t)
        if cookie and id_hop_le and self.ung_vien and isinstance(ten, str) and ten.strip():
            self.admin, self.ung_vien = self.ung_vien, None
            return True
        return False

    def tu_choi(self):
        self.ung_vien = None


def chay_ca(v):
    a, uv, ma_cu = Admin(v["bot_uid"]), [], None
    for e in sorted(v["su_kien"], key=lambda x: x["t"]):
        k = e["loai"]
        if k == "sinh_ma":
            a.sinh(e["t"], e["ma"])
            ma_cu = None
        elif k == "tin":
            a.tin(e["t"], e["uid"], e["thread_loai"], e["chu"], e["gio"], e.get("msg_id"))
        elif k == "xac_nhan":
            a.xac_nhan(e["t"], e["id"] == "hien", e.get("ten"), e.get("cookie", False))
        elif k == "tu_choi":
            a.tu_choi()
        a._het_han_uv(e["t"])
        uv.append(a.ung_vien)
    return {"admin": a.admin, "ung_vien": uv}
