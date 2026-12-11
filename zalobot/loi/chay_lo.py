"""Nối gom lô -> bộ não -> ghi lô. Lõi chỉ biết BoNao (không import nao.claude). Mỗi lô chạy ở một luồng riêng."""

import json
import logging
import secrets
import threading
import time

from zalobot.loi import gom, khoi, loc, quyen
from zalobot.nao.giao_dien import LoVao

KET_QUA = {"ok": "tra_loi", "timeout": "timeout"}  # còn lại (han_muc, dang_nhap, mat_session, loi) là "loi"
TRONG = {"gui": [], "tu_choi": [], "loc": 0}


def co_trich_chuyen(khung):
    """Khung gốc của tin cho thấy tin TRÍCH DẪN hoặc CHUYỂN TIẾP (chữ của người khác đi dưới uid người gửi). Không đọc được thì coi là có."""
    try:
        goc = json.loads(khung)
    except (TypeError, ValueError, RecursionError):
        return True
    cho, dem = [goc], 0
    while cho:
        x, dem = cho.pop(), dem + 1
        if dem > 2000:
            return True
        if isinstance(x, dict):
            for k, v in x.items():
                k = str(k).lower()
                if (k in ("quote", "decorlog", "reference") or k.startswith("fw") or "forward" in k) and v not in (None, "", 0, "0", "null", {}, []):
                    return True
                cho.append(v)
        elif isinstance(x, list):
            cho += x
        elif isinstance(x, str) and x[:1] in "{[" and x:
            try:
                cho.append(json.loads(x))
            except (ValueError, RecursionError):
                pass
    return False


def ket_qua_lo(loai, tong):
    """Lô chạy xong ok thì phân theo việc đã làm: Dừng (dung), tắt phiên (phien_tat), tin tay chen vào mà chưa gửi (tin_tay),
    bị lọc (loc), gửi (tra_loi), bị chặn không gửi được (chan), còn lại im."""
    if tong.get("dung"):
        return "dung"
    if tong.get("tat"):
        return "phien_tat"
    if loai != "ok":
        return KET_QUA.get(loai, "loi")
    if tong.get("tay") and not tong["gui"]:
        return "tin_tay"
    return "loc" if tong["loc"] else "tra_loi" if tong["gui"] else "chan" if tong["tu_choi"] else "im"


class ChayLo:
    def __init__(self, db, bo_nao, cau_hinh, tao_mcp, dong_ho=time.time, gom_giay=gom.GOM_GIAY, ma_lo=None, dong_mcp=None, chet_the=None):
        """cau_hinh(thread) -> {"loai","ten","tick","model","thanh_vien"};
        tao_mcp(thread, lo_id, quyen, ma_khoi) -> (mcp_config, the, thu_muc_nhom, he_thong)."""
        self.db, self.nao, self.cau_hinh, self.tao_mcp, self.dong_ho = db, bo_nao, cau_hinh, tao_mcp, dong_ho
        self.gom, self.ket, self.luong, self.khoa = None, [], [], threading.Lock()
        self.gom_giay, self.dong_mcp, self.chi_tiet, self.chet_the = gom_giay, dong_mcp, [], chet_the
        self.han_gio = 300  # giây mỗi lô (LoVao.han_gio)
        self.cho_tep = None  # cho_tep(msg_ids): chờ tệp nhận đang tải xong trước khi dựng khối
        self.ma_lo = ma_lo or (lambda: secrets.token_hex(6))
        self.doc_lai_luat = lambda thread: ""  # May đặt: dòng báo đọc lại luật cho lô kế tiếp (luật vừa đổi), đúng một lần
        self.chat_rieng_admin = lambda: None  # DieuHanh đặt: thread chat riêng của admin hiện tại (fm chỉ chạy ở đó)
        self.bao_dn, self.bao_dn_cuoi = [], None  # claude mất đăng nhập: tin báo admin chờ gửi (tối đa 1 lần/giờ)

    def mo(self, bat_dau, admin, bot_uid, thread):
        self.gom = gom.Gom(bat_dau, admin, bot_uid, thread, self.gom_giay)

    def buoc(self):
        """Gọi mỗi nhịp: huỷ lô quá hạn, chạy lô đủ điều kiện. Trả số lô vừa chạy."""
        with self.khoa:
            ds = self.gom.buoc(self.dong_ho())
            huy, self.gom.huy = self.gom.huy, []
        for h in huy:  # lô bị huỷ trước khi chạy vẫn hiện ở Nhật ký
            self.db.them_lo_huy(h["thread"], h["msg_ids"], h["tao"], h["luc"] or self.dong_ho(), h["ket_qua"])
        for lo in ds:
            t = threading.Thread(target=self._chay, args=(lo,), daemon=True)
            self.luong.append(t)
            t.start()
        return len(ds)

    def _chay(self, lo):
        """Chạy một lô. Mọi lỗi bất ngờ (bộ não trả JSON sai kiểu...) vẫn đóng thẻ, ghi lô lỗi và giải phóng thread."""
        id_ = []
        try:
            self._chay_lo(lo, id_)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("chay_lo").warning("lo loi bat ngo: %s", type(e).__name__)
            self._don_loi(lo, id_[0] if id_ else None)

    def _don_loi(self, lo, id_):
        for ham in (lambda: id_ is not None and self.dong_mcp and self.dong_mcp(id_),
                    lambda: id_ is not None and self.db.xong_lo(id_, "loi", self.dong_ho(), 0, [])):
            try:
                ham()
            except Exception:  # noqa: BLE001
                pass
        with self.khoa:
            self.gom.xong(self.dong_ho(), lo.thread, "loi")
            self.ket.append((lo.thread, "loi"))
            self.chi_tiet.append({"thread": lo.thread, "ket_qua": "loi", "loai": "loi", "gui": [], "tu_choi": [], "chu": ""})

    def _chay_lo(self, lo, ghi_id):
        ch = self.cau_hinh(lo.thread)
        q, bo = quyen.bo_quyen_lo(ch["tick"])
        id_ = self.db.them_lo(lo.thread, lo.msg_ids, lo.tao, lo.chay, q, bo, ch["model"])
        ghi_id.append(id_)
        self.cho_tep and self.cho_tep(lo.msg_ids)  # tệp đang tải của các tin trong lô: chờ tối đa vài chục giây
        tin = [self.db.hang("SELECT msg_id, uid, ten, chu, media_path, lien_ket FROM tin WHERE msg_id=?", (m,)) for m in lo.msg_ids]
        tin = [{"msg_id": r[0], "uid": r[1], "ten": r[2], "chu": r[3], "media_path": r[4], "lien_ket": r[5]} for r in tin if r]
        ma = self.ma_lo()
        admin = self.gom.admin
        co_admin = bool(admin) and any(x["uid"] == admin for x in tin)  # máy nhận theo uid, không theo chữ trong tin
        fm = "fm" in q and self.duoc_fm(lo, ch, tin, admin)
        if "fm" in q and not fm:  # DB có tick fm nhưng lô không đủ điều kiện: bỏ fm, ghi Nhật ký
            q = [m for m in q if m != "fm"]
            self.db.ghi_su_kien(self.dong_ho(), "bo_fm", thread=lo.thread[:2] + "…" + lo.thread[-3:] if len(lo.thread) > 6 else "…")
        if self.duoc_cau_hinh(lo, ch, tin, admin):  # CHỈ máy gắn quyền này, theo uid và nơi, không theo chữ trong tin
            q = [*q, "cau_hinh"]
            self.db.chay("UPDATE lo SET quyen=? WHERE id=?", (json.dumps(q), id_))
        gio = time.strftime("%Y-%m-%d %H:%M (%a)", time.localtime(self.dong_ho()))
        hen = [{"id": h["id"], "noi_dung": h["noi_dung"], "tao": time.strftime("%Y-%m-%d %H:%M", time.localtime(h["tao"]))} for h in lo.hen]
        ex = {k: v for k, v in (("admin", admin if co_admin else ""), ("fm", fm)) if v}
        cfg, the, cwd, he_thong = self.tao_mcp(lo.thread, id_, q, ma, **ex)  # nap_luat ở đây: biết luật vừa đổi hay chưa
        kh, _ = khoi.khoi_tin(ma, ch["ten"], ch["loai"], admin, ch["thanh_vien"], tin, q, hen, gio, self.doc_lai_luat(lo.thread))
        skey = ("session_fm_" if fm else "session_") + lo.thread
        goi_luc = self.dong_ho()
        kq = self.nao.chay_lo(LoVao(khoi=kh, cwd=cwd, quyen=tuple(q), session=self.db.kv_lay(skey) or None, fm=fm,
                                    model=ch["model"], mcp_config=cfg, he_thong=he_thong, ma_lo=ma, han_gio=self.han_gio,
                                    truoc_giet=(lambda: self.chet_the(id_)) if self.chet_the else None))
        if kq.loai == "ok" and kq.session:
            self.db.kv_dat(skey, kq.session)
        elif kq.loai == "mat_session":  # session đã chết phía Claude: bỏ đi để lô sau mở session mới, không lỗi mãi (tiêu chí 11.1)
            self.db.kv_dat(skey, "")
        if kq.loai in ("ok", "dang_nhap"):  # web K2 đỏ khi Claude mất đăng nhập giữa phiên, xanh lại khi lô chạy được
            self.db.kv_dat("claude_dang_nhap", "1" if kq.loai == "ok" else "0")
        if kq.loai == "dang_nhap":
            bay_gio = self.dong_ho()
            with self.khoa:
                if self.bao_dn_cuoi is None or bay_gio - self.bao_dn_cuoi >= gom.BAO_GIAN:
                    self.bao_dn.append(bay_gio)
                    self.bao_dn_cuoi = bay_gio
        tong = self.dong_mcp(id_) if self.dong_mcp else TRONG
        ket = ket_qua_lo(kq.loai, tong) if self.dong_mcp else KET_QUA.get(kq.loai, "loi")
        tc = [{**x, "ly_do": "quyen_claude"} for x in kq.tu_choi]
        tc += [{"cong_cu": c, "ly_do": r} for c, r in zip(tong.get("cc") or ["?"] * len(tong["tu_choi"]), tong["tu_choi"])]
        self.db.xong_lo(id_, ket, self.dong_ho(), kq.giay, tc, len(tong["gui"]), kq.duration_ms, kq.duration_api_ms, kq.model_dung,
                        goi_luc, tong.get("dau"), max((self.gio_tin(m) for m in lo.msg_ids), default=None), kq.model_usage)
        for c in tong.get("cli", ()):
            self.db.chay("UPDATE so_gui SET lo=? WHERE cli=?", (str(id_), c))
        with self.khoa:
            self.gom.xong(self.dong_ho(), lo.thread, kq.loai if kq.loai in ("ok", "timeout", "han_muc") else "loi")
            self.ket.append((lo.thread, ket))
            self.chi_tiet.append({"thread": lo.thread, "ket_qua": ket, "loai": kq.loai, "gui": tong["gui"], "tu_choi": tc, "chu": kq.chu})

    def duoc_fm(self, lo, ch, tin, admin):
        """fm chỉ ở chat riêng của admin hiện tại, lô toàn tin của admin, không phải lô hẹn."""
        return bool(admin and ch["loai"] == "rieng" and not lo.hen and tin and all(x["uid"] == admin for x in tin)
                    and lo.thread == self.chat_rieng_admin())

    def duoc_cau_hinh(self, lo, ch, tin, admin):
        """Quyền cau_hinh: đủ điều kiện như fm (chat riêng admin hiện tại, mọi tin của admin, không phải lô hẹn), đủ mọi tin của lô,
        và không tin nào trích dẫn hay chuyển tiếp."""
        if not self.duoc_fm(lo, ch, tin, admin) or len(tin) != len(lo.msg_ids):
            return False
        for m in lo.msg_ids:
            r = self.db.hang("SELECT khung FROM tin_tho WHERE msg_id=? AND thread=?", (m, lo.thread))
            if not r or co_trich_chuyen(r[0]):
                return False
        return True

    def gio_tin(self, msg_id):
        r = self.db.hang("SELECT gio FROM tin WHERE msg_id=?", (msg_id,))
        return r[0] if r else 0

    def cho_xong(self, giay=10):
        for t in list(self.luong):
            t.join(giay)

    def an_toan(self, chu, bi_mat=(), ma_khoi=""):
        return loc.an_toan(chu, bi_mat, ma_khoi)

    def dung(self):
        self.nao.dung()

