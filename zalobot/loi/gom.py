"""Gom lô: luật chọn tin vào lô, trần 3, mỗi thread một lô chạy, nghỉ sau lỗi, hạn mức. Thuần logic, đồng hồ do người gọi đưa vào."""

GOM_GIAY, TRAN, CHO_TOI_DA, NGHI_LOI, NGHI_HAN_MUC, BAO_GIAN = 30, 3, 600, 300, 900, 3600


class Lo:
    def __init__(self, thread, tao):
        self.thread, self.tao, self.msg_ids, self.chay, self.hen = thread, tao, [], None, []


class Gom:
    def __init__(self, bat_dau, admin, bot_uid, thread, gom_giay=GOM_GIAY, tran=TRAN):
        self.bat_dau, self.admin, self.bot_uid, self.thread = bat_dau, admin, bot_uid, thread
        self.gom, self.tran = gom_giay, tran
        self.cho, self.dang_chay, self.da_chay, self.bo_lo, self.bao_admin, self.bo = {}, {}, [], [], [], {}
        self.dung_khan, self.nghi, self.loi_lien, self.han_muc_den, self.bao_cuoi = False, {}, {}, 0, None
        self.phien_mo = set()  # nhóm đang có phiên tương tác mở: lô của nhóm không chạy, tin vẫn chờ
        self.huy = []  # lô pending bị huỷ: {thread, msg_ids, tao, luc, ly_do}; ChayLo ghi vào Nhật ký rồi lấy đi

    def _huy(self, lo, ly_do, ket_qua, t=None):
        for m in lo.msg_ids:
            self._bo(m, ly_do)
        self.huy.append({"thread": lo.thread, "msg_ids": lo.msg_ids, "tao": lo.tao, "luc": t, "ket_qua": ket_qua})

    def _bo(self, msg_id, ly_do):
        self.bo[msg_id] = ly_do

    def tin(self, t, thread, msg_id, uid, gio, tay=False, lay_lai=False):
        th = self.thread.get(thread)
        if gio / 1000 < self.bat_dau - 60:
            return self._bo(msg_id, "cu")
        if lay_lai:
            return self._bo(msg_id, "lay_lai")
        if uid in (self.bot_uid, "0"):
            if tay:
                lo = self.cho.pop(thread, None)
                lo and self._huy(lo, "tin_tay", "tin_tay", t)
                return self._bo(msg_id, "tay")
            return self._bo(msg_id, "nick_bot")
        if not self.admin:
            return self._bo(msg_id, "chua_admin")
        if self.dung_khan:
            return self._bo(msg_id, "dung")
        if not th or not th.get("nghe"):
            return self._bo(msg_id, "khong_nghe")
        if th.get("phien") != "bat":
            return self._bo(msg_id, "phien_tat")
        if "tl" not in th.get("quyen", []):
            return self._bo(msg_id, "khong_tl")
        self.cho.setdefault(thread, Lo(thread, t)).msg_ids.append(msg_id)

    def them_hen(self, t, thread, hen):
        """Hẹn tới giờ vào lô của thread (lô hẹn không có tin). Trả None nếu nhận, hoặc lý do không chạy được."""
        th = self.thread.get(thread)
        if self.dung_khan:
            return "dung"
        if not self.admin:
            return "chua_admin"
        if not th or not th.get("nghe"):
            return "khong_nghe"
        if th.get("phien") != "bat":
            return "phien_tat"
        if "tl" not in th.get("quyen", []):
            return "khong_tl"
        self.cho.setdefault(thread, Lo(thread, t - self.gom)).hen.append(hen)
        return None

    def tat_phien(self, thread, t=None):
        self.thread.get(thread, {})["phien"] = "tat"
        lo = self.cho.pop(thread, None)
        lo and self._huy(lo, "phien_tat", "phien_tat", t)

    def nha_phien(self, thread, t):
        """Đóng phiên tương tác: lô chờ của nhóm tính gom lại từ lúc đóng (tin trong lúc mở vẫn nằm trong lô)."""
        self.phien_mo.discard(thread)
        lo = self.cho.get(thread)
        lo and setattr(lo, "tao", t)

    def bat_phien(self, thread):
        self.thread.get(thread, {})["phien"] = "bat"

    def dung(self, t=None):
        self.dung_khan = True
        for lo in self.cho.values():
            self._huy(lo, "dung", "dung", t)
        self.cho = {}

    def chay_lai(self):
        self.dung_khan = False

    def dat_admin(self, uid):
        self.admin = uid

    def xong(self, t, thread, ket_qua="ok"):
        if thread not in self.dang_chay:
            return
        del self.dang_chay[thread]
        if ket_qua == "han_muc":
            self.han_muc_den = t + NGHI_HAN_MUC
            if self.bao_cuoi is None or t - self.bao_cuoi >= BAO_GIAN:
                self.bao_admin.append(t)
                self.bao_cuoi = t
        elif ket_qua in ("loi", "timeout"):
            self.loi_lien[thread] = self.loi_lien.get(thread, 0) + 1
            if self.loi_lien[thread] >= 3:
                self.nghi[thread], self.loi_lien[thread] = t + NGHI_LOI, 0
        else:
            self.loi_lien[thread] = 0

    def den_han(self, lo):
        return round(max(lo.tao + self.gom, self.nghi.get(lo.thread, 0), self.han_muc_den), 6)  # tránh sai số số thực

    def buoc(self, t):
        """Huỷ lô chờ quá 600 giây rồi chạy các lô đủ điều kiện (cũ trước). Trả danh sách lô vừa chạy."""
        for th, lo in list(self.cho.items()):
            if t - lo.tao > CHO_TOI_DA and th not in self.phien_mo:
                del self.cho[th]
                self._huy(lo, "qua_cu", "bo", t)
                self.bo_lo.append({"thread": th, "msg_ids": lo.msg_ids, "luc": round(lo.tao + CHO_TOI_DA, 3), "ly_do": "qua_cu"})
        chay = []
        if self.dung_khan:
            return chay
        for lo in sorted(self.cho.values(), key=lambda x: x.tao):
            if lo.thread in self.dang_chay or lo.thread in self.phien_mo or len(self.dang_chay) >= self.tran or t < self.den_han(lo):
                continue
            lo.chay = t
            del self.cho[lo.thread]
            self.dang_chay[lo.thread] = lo
            self.da_chay.append(lo)
            chay.append(lo)
        return chay

    def thoi_diem_ke(self):
        return [self.den_han(lo) for lo in self.cho.values()] + [lo.tao + CHO_TOI_DA + 0.001 for lo in self.cho.values()]


def chay_ca(v):
    g = Gom(v["bat_dau"], v["admin"], v["bot_uid"], v["thread"])
    ds, het, i = sorted(v["su_kien"], key=lambda e: e["t"]), v["het"], 0
    t = 0.0  # t của sự kiện là giây tương đối so với bat_dau
    while True:
        ke = [e["t"] for e in ds[i:i + 1]] + [x for x in g.thoi_diem_ke() if x > t]
        if not ke or min(ke) > het:
            break
        t = max(t, min(ke))
        g.buoc(t)  # huỷ lô quá hạn và chạy lô đến hạn TRƯỚC khi áp sự kiện cùng lúc
        while i < len(ds) and ds[i]["t"] <= t:
            e, i = ds[i], i + 1
            k = e["loai"]
            if k == "tin":
                g.tin(e["t"], e["thread"], e["msg_id"], e["uid"], e["gio"], e.get("tay", False), e.get("lay_lai", False))
            elif k == "tat_phien":
                g.tat_phien(e["thread"])
            elif k == "bat_phien":
                g.bat_phien(e["thread"])
            elif k == "dung":
                g.dung()
            elif k == "chay_lai":
                g.chay_lai()
            elif k == "xong":
                g.xong(e["t"], e["thread"], e.get("ket_qua", "ok"))
            elif k == "dat_admin":
                g.dat_admin(e["uid"])
        g.buoc(t)
    return {"lo": [{"thread": lo.thread, "msg_ids": lo.msg_ids, "chay": lo.chay} for lo in g.da_chay], "bo": g.bo,
            "bo_lo": g.bo_lo, "bao_admin": g.bao_admin}
