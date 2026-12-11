"""Chat với agent: công cụ cấu hình (lô mang quyền cau_hinh), bảng thay_doi, Hoàn tác, ô chat trên web (nơi ảo agent-web).
Không công cụ nào đổi admin, xử lý ứng viên admin, sinh mã admin hay bật Toàn quyền máy. Ai được quyền cau_hinh do ChayLo xét."""

import difflib
import json
import logging
import threading

from zalobot.loi import he_thong, khoi, luat, mcp, nhom, tuy_bien
from zalobot.nao.giao_dien import LoVao
from zalobot.zalo import cau

TRUONG = {"nghe": "nghe", "phien": "phiên", "tick": "quyền", "model": "model", "vai": "vai", "cach_noi": "cách nói", "the": "thẻ"}
TEN_Q = {"tl": "Trả lời", "so": "Sổ việc", "tc": "Đọc tin cũ", "bc": "Bình chọn", "hs": "Hồ sơ", "nh": "Đặt hẹn",
         "qt": "Quản trị nhóm", "ts": "Tìm số", "kb": "Kết bạn", "fm": "Toàn quyền máy"}
CACH_NOI = {"moi_tin": "trả lời từng tin", "goi_ten": "gọi tên, gộp câu"}
THAM_SO_NHOM = ("nghe", "phien", "quyen", "model", "vai", "cach_noi", "the")
TOI_DA_CHAT = 2000
CAM_FM = "cam_fm: bật Toàn quyền máy chỉ làm tay trên trang quản lý"
CAM_TAY = "chỉ hoàn tác tay trên trang quản lý"
LOI_NAO = {"timeout": "Quá thời gian, chưa làm xong.", "dang_nhap": "Claude chưa đăng nhập trên máy chạy bot.",
           "han_muc": "Claude đã hết hạn mức, thử lại sau.", "mat_session": "Phiên cũ không còn, hãy gửi lại."}


def _hien(khoa, v):
    if khoa in ("nghe", "phien"):
        return "bật" if v in (True, "bat") else "tắt"
    if khoa == "tick":
        return ", ".join(TEN_Q.get(q, q) for q in v) or "không có"
    if khoa == "cach_noi":
        return CACH_NOI.get(v, v)
    if khoa == "the":
        return "không thẻ" if v == "-" else v or "tự theo tên tệp"
    return (str(v)[:200] if v else ("mặc định" if khoa == "model" else "(trống)"))


def _khac_dong(a, b):
    """Hai chuỗi ngắn để so trước/sau của một tệp luật: dòng bị bỏ và dòng được thêm."""
    d = list(difflib.ndiff((a or "").splitlines(), (b or "").splitlines()))
    bo = " / ".join(x[2:] for x in d if x.startswith("- ") and x[2:].strip())[:200]
    them = " / ".join(x[2:] for x in d if x.startswith("+ ") and x[2:].strip())[:200]
    return ("(chưa có tệp)" if a is None else bo), ("(đã xoá tệp)" if b is None else them)


class Agent:
    def __init__(self, dh):
        self.dh, self.db = dh, dh.db
        self.khoa = threading.RLock()  # đọc trước, ghi, ghi lịch sử phải liền nhau (web và công cụ chạy ở luồng khác nhau)
        self.dang_lam, self.luong = False, None
        self.dang_ht = None  # đang Hoàn tác mục này: mô tả các dòng lịch sử sinh ra trong lúc đó mở đầu bằng "Hoàn tác #id"
        r = self.db.hang("SELECT MAX(id) FROM lo")
        self.lo_cu = (r and r[0]) or 0  # lô của lần chạy trước (bot tắt giữa lô): thay đổi của chúng vẫn phải báo

    # ---- ghi lịch sử
    def ghi(self, nguon, noi, ten_noi, loai, mo_ta, truoc, sau, lo=""):
        mo_ta = f"Hoàn tác #{self.dang_ht}: {mo_ta}" if self.dang_ht else mo_ta
        return self.db.chay(
            "INSERT INTO thay_doi(gio, nguon, noi, ten_noi, loai, mo_ta, truoc, sau, lo, bao) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (self.dh.dong_ho(), nguon, noi, ten_noi, loai, mo_ta, json.dumps(truoc, ensure_ascii=False),
             json.dumps(sau, ensure_ascii=False), str(lo), 0 if nguon == "zalo" else 1)).lastrowid

    def gia_tri_nhom(self, thread):
        if thread == nhom.RIENG:  # thẻ chung của mọi chat riêng
            return {**{k: None for k in TRUONG}, "the": self.db.kv_lay("the_rieng", "")}
        o = self.dh.cau_hinh_nhom(thread)
        return {"nghe": bool(o["nghe"]), "phien": o["phien"], "tick": [q for q in TEN_Q if q in o["tick"]], "model": o["model"],
                "vai": o["vai"], "cach_noi": o.get("cach_noi", "moi_tin"), "the": o["the"]}

    def ten_noi(self, thread):
        if thread == nhom.RIENG:
            return "Mọi chat riêng"
        return khoi._sach(self.dh.cau_hinh_nhom(thread)["ten"] or self.dh.ten_tu_tin(thread) or thread, True, 60)

    def ghi_nhom(self, thread, truoc, nguon, lo=""):
        sau = self.gia_tri_nhom(thread)
        doi = [k for k in TRUONG if truoc[k] != sau[k]]
        if not doi:
            return None
        ten = self.ten_noi(thread)
        return self.ghi(nguon, thread, ten, "nhom", f"{ten}: đổi {', '.join(TRUONG[k] for k in doi)}",
                        {k: truoc[k] for k in doi}, {k: sau[k] for k in doi}, lo)

    def ghi_model(self, truoc, nguon, lo=""):
        sau = self.dh.model_mac_dinh()
        return truoc != sau and self.ghi(nguon, "", "Cả bot", "model", f"Model mặc định: {truoc} → {sau}", truoc, sau, lo)

    def ghi_luat(self, duong, truoc, sau, nguon, lo=""):
        id_ = self.ghi(nguon, duong, "Luật", "luat", ("Tạo" if truoc is None else "Xoá" if sau is None else "Sửa") + " tệp luật " + duong,
                       truoc, sau, lo)
        if nguon == "chat" and duong.startswith("the/") and not self.dang_ht:  # 16-B: thẻ đổi qua chat tự áp, admin được báo
            self.db.ghi_su_kien(self.dh.dong_ho(), "the_chat", tep=khoi._sach(duong, True, 120), id=id_,
                                viec="tạo" if truoc is None else "xoá" if sau is None else "sửa")
        return id_

    def bao_the(self, thread, loai, gan):
        """Thẻ báo của một nơi (màn Nhóm): thay_doi mới nhất về thẻ của nơi này từ chat, chưa Đã xem, chưa Hoàn tác. None nếu không có."""
        ten = "rieng.md" if loai == "rieng" else f"{thread}.md"
        for r in self.db.cac_hang("SELECT * FROM thay_doi WHERE loai='luat' AND nguon='chat' AND noi LIKE 'the/%' AND xem_bao=0 "
                                  "AND da_hoan_tac=0 ORDER BY id DESC LIMIT 50"):
            if r["noi"] == gan or (not gan and r["noi"].rsplit("/", 1)[-1] == ten):
                truoc, sau = json.loads(r["truoc"]), json.loads(r["sau"])
                return {"id": r["id"], "tep": r["noi"], "viec": "tạo" if truoc is None else "xoá" if sau is None else "sửa",
                        "gio": int(r["gio"]), "hoan_tac_duoc": self._con_nguyen(r)}
        return None

    def da_xem_bao(self, id_):
        self.db.chay("UPDATE thay_doi SET xem_bao=1 WHERE id=? AND nguon='chat'", (int(id_),))
        return 200, {"ok": True}

    # ---- công cụ của lô (Ep đã kiểm thẻ và quyền cau_hinh)
    def lam(self, thread, lo, cc, ts):
        nguon = "chat" if thread == mcp.AGENT_WEB else "zalo"
        try:
            with self.khoa:
                ham = {"cau_hinh_xem": self._cc_cau_hinh_xem, "nhom_dat": self._cc_nhom_dat, "model_mac_dinh": self._cc_model_mac_dinh,
                       "luat_ghi": self._cc_luat_ghi, "the_tao": self._cc_the_tao, "hoan_tac": self._cc_hoan_tac}[cc]
                loi, chu = ham(ts if isinstance(ts, dict) else {}, nguon, lo)
        except Exception as e:  # noqa: BLE001 - lỗi bất ngờ báo bộ não, không làm sập kênh
            logging.getLogger("agent").warning("cong cu %s loi %s", cc, type(e).__name__)
            loi, chu = f"không làm được ({type(e).__name__})", ""
        return {"ok": False, "loi": loi} if loi else {"ok": True, "chu": chu}

    def _cc_cau_hinh_xem(self, ts, nguon, lo):
        goc = luat.goc_luat(self.dh.thu_muc)
        if ts.get("duong"):
            chu = luat.doc_tep(goc, ts["duong"])
            return ("không có tệp luật này", "") if chu is None else ("", chu)
        noi = [{"noi": n["thread"], "ten": khoi._sach(n["ten"], True, 60), "loai": n["loai"], "la_chat_rieng_admin": n["la_rieng_admin"],
                "nghe": n["nghe"], "phien": n["phien"], "quyen": n["quyen"], "model": n["model"], "vai": n["vai"][:500],
                "cach_noi": n["cach_noi"], "the": n["the"] or "(tự theo tên tệp)", "the_dang_dung": n["the_dung"]} for n in self.dh.ds_nhom()["nhom"]]
        gan = [{"id": t["id"], "mo_ta": t["mo_ta"], "hoan_tac_duoc": t["hoan_tac_duoc"]} for t in self.lich_su(10)]
        return "", json.dumps({"noi": noi, "model_mac_dinh": self.dh.model_mac_dinh(), "ten_quyen": TEN_Q,
                               "luat": {"dang_dung": luat.dang_dung(goc), "tep": luat.cac_tep(goc), "the": [t["duong"] for t in luat.danh_sach_the(goc)]}, "thay_doi_gan_day": gan},
                              ensure_ascii=False)

    def _cc_nhom_dat(self, ts, nguon, lo):
        thread, b = ts.get("noi"), {k: v for k, v in ts.items() if k != "noi"}
        if not isinstance(thread, str) or thread not in self.dh.thread_biet():
            return "không có nơi này (lấy 'noi' từ cau_hinh_xem)", ""
        if not b or any(k not in THAM_SO_NHOM for k in b):
            return "tham số sai", ""
        if isinstance(b.get("quyen"), list) and "fm" in b["quyen"] and "fm" not in self.dh.cau_hinh_nhom(thread)["tick"]:
            return CAM_FM, ""
        ma, kq = self.dh.dat_nhom(thread, b, nguon, lo)
        return ("", "đã đổi") if ma == 200 else (kq.get("loi", "không đổi được"), "")

    def _cc_model_mac_dinh(self, ts, nguon, lo):
        ma, kq = self.dh.dat_model(ts.get("model"), nguon, lo)
        return ("", "đã đổi model mặc định") if ma == 200 else (kq.get("loi", "không đổi được"), "")

    def _cc_luat_ghi(self, ts, nguon, lo):
        duong, chu = ts.get("duong"), ts.get("noi_dung")
        if not isinstance(chu, str):
            return "tham số sai", ""
        loi, cu = luat.ghi_tep(self.dh.thu_muc, duong, chu)
        if loi:
            return "chưa ghi, giữ bản cũ: " + loi, ""
        if cu == chu:
            return "", "nội dung không đổi"
        self.ghi_luat(duong, cu, chu, nguon, lo)
        return "", "đã ghi " + duong

    def _cc_the_tao(self, ts, nguon, lo):
        """Tạo thẻ. Cách mới (14-B): duong = the/<thư mục con>/<tên>.md chưa tồn tại, gan = nơi (thread) gắn luôn thẻ đó.
        Cách cũ: noi + vai (thẻ the/<thread>.md cho nơi chưa có thẻ)."""
        vai = ts.get("vai")
        if not isinstance(vai, str) or len(vai) > 2000:
            return "tham số sai", ""
        goc = luat.goc_luat(self.dh.thu_muc)
        if ts.get("duong") is not None:
            duong, gan = ts["duong"], ts.get("gan")
            if not isinstance(duong, str) or not duong.startswith("the/") or not luat._duong_ghi_duoc(duong):
                return "duong phải là the/<thư mục con>/<tên>.md, tên hợp lệ", ""
            if duong in luat.cac_tep(goc):
                return "thẻ này đã có; sửa bằng luat_ghi", ""
            if gan is not None and (not isinstance(gan, str) or gan not in self.dh.thread_biet()):
                return "không có nơi này để gắn (lấy 'noi' từ cau_hinh_xem)", ""
            loi, kq = self._cc_luat_ghi({"duong": duong, "noi_dung": luat.chu_the(duong.rsplit("/", 1)[-1][:-3].replace("-", " "), vai)}, nguon, lo)
            if loi or not gan:
                return loi, kq
            ma, r = self.dh.dat_nhom(gan, {"the": duong}, nguon, lo)
            return ("", kq + "; đã gắn") if ma == 200 else (f"đã tạo thẻ nhưng chưa gắn được: {r.get('loi', '')}", "")
        thread = ts.get("noi")
        if not isinstance(thread, str) or thread not in self.dh.thread_biet() or not vai.strip():
            return "tham số sai", ""
        o = self.dh.cau_hinh_nhom(thread)
        if luat.tim_the(goc, thread, o["loai"]):
            return "nơi này đã có thẻ; sửa bằng luat_ghi", ""
        duong = "the/%s.md" % ("rieng" if o["loai"] == "rieng" else thread)
        return self._cc_luat_ghi({"duong": duong, "noi_dung": luat.chu_the(o["ten"] or self.dh.ten_tu_tin(thread), vai)}, nguon, lo)

    def _cc_hoan_tac(self, ts, nguon, lo):
        loi = self.hoan_tac(ts.get("id"), nguon, lo)[1]
        return loi, "" if loi else "đã hoàn tác"

    # ---- hoàn tác
    def _con_nguyen(self, r):
        """Giá trị hiện tại còn đúng bằng 'sau' của thay đổi này."""
        sau = json.loads(r["sau"])
        if r["loai"] == "nhom":
            hien = self.gia_tri_nhom(r["noi"])
            return all(hien[k] == v for k, v in sau.items())
        if r["loai"] == "model":
            return self.dh.model_mac_dinh() == sau
        if r["loai"] == "tro_ly":
            return self.dh.tro_ly_toan_quyen() == bool(sau)
        if r["loai"] == "tuy_bien":
            return tuy_bien.bam(self.dh.thu_muc) == sau.get("bam")
        return luat.doc_tep(luat.goc_luat(self.dh.thu_muc), r["noi"]) == sau

    def _bat_lai_fm(self, r):
        if r["loai"] != "nhom":
            return False
        return "fm" in json.loads(r["truoc"]).get("tick", []) and "fm" not in self.gia_tri_nhom(r["noi"])["tick"]

    def hoan_tac(self, id_, nguon="tay", lo=""):
        """Trả (mã HTTP, lỗi). Hoàn tác từng mục; đã bị đổi tiếp thì từ chối; không bao giờ bật lại Toàn quyền máy."""
        with self.khoa:
            s = str(id_).lstrip("#")
            r = s.isdigit() and len(s) < 12 and self.db.hang("SELECT * FROM thay_doi WHERE id=?", (int(s),))
            if not r:
                return 404, "không có thay đổi số này"
            if r["da_hoan_tac"]:
                return 409, "đã hoàn tác rồi"
            if r["loai"] == "tro_ly":
                return 409, "công tắc trợ lý toàn quyền máy chỉ đổi tay ở màn Cài đặt"
            if r["loai"] == "tuy_bien" and nguon != "tay":
                return 409, CAM_TAY
            if not self._con_nguyen(r):
                return 409, "chỗ này đã bị đổi tiếp sau đó, không hoàn tác được"
            if self._bat_lai_fm(r):
                return 409, CAM_FM
            truoc = json.loads(r["truoc"])
            self.dang_ht = r["id"]
            try:
                if r["loai"] == "nhom":
                    b = {("quyen" if k == "tick" else k): v for k, v in truoc.items()}
                    ma, kq = self.dh.dat_nhom(r["noi"], b, nguon, lo)
                    loi = "" if ma == 200 else kq.get("loi", "không hoàn tác được")
                elif r["loai"] == "model":
                    ma, kq = self.dh.dat_model(truoc, nguon, lo)
                    loi = "" if ma == 200 else kq.get("loi", "không hoàn tác được")
                elif r["loai"] == "tuy_bien":
                    loi = tuy_bien.ve_ban_chup(self.dh.thu_muc, truoc.get("chup", ""))
                else:
                    loi, cu = luat.ghi_tep(self.dh.thu_muc, r["noi"], truoc)
                    loi or self.ghi_luat(r["noi"], cu, truoc, nguon, lo)
            finally:
                self.dang_ht = None
            if loi:
                return 409, loi
            self.db.chay("UPDATE thay_doi SET da_hoan_tac=1 WHERE id=?", (r["id"],))
            return 200, ""

    # ---- cho web
    def _ra(self, r):
        truoc, sau = json.loads(r["truoc"]), json.loads(r["sau"])
        if r["loai"] == "nhom":
            truoc, sau = ("; ".join(f"{TRUONG[k]}: {_hien(k, v)}" for k, v in x.items()) for x in (truoc, sau))
        elif r["loai"] == "luat":
            truoc, sau = _khac_dong(truoc, sau)
        elif r["loai"] == "tuy_bien":
            truoc, sau = "bản chụp " + str(truoc.get("chup", "")), "đã đổi giao diện tuỳ biến hoặc luật"
        elif r["loai"] == "tro_ly":
            truoc, sau = ("bật" if truoc else "tắt"), ("bật" if sau else "tắt")
        return {"id": r["id"], "mo_ta": r["mo_ta"], "noi": r["ten_noi"], "gio": int(r["gio"]), "truoc": truoc, "sau": sau,
                "nguon": r["nguon"], "da_hoan_tac": bool(r["da_hoan_tac"]),
                "hoan_tac_duoc": not r["da_hoan_tac"] and r["loai"] != "tro_ly" and self._con_nguyen(r) and not self._bat_lai_fm(r)}

    def lich_su(self, n=200):
        return [self._ra(r) for r in self.db.cac_hang("SELECT * FROM thay_doi ORDER BY id DESC LIMIT ?", (n,))]

    def xem(self):
        tin = []
        for r in reversed(self.db.cac_hang("SELECT * FROM tin_agent ORDER BY id DESC LIMIT 100")):
            doi = self.db.cac_hang("SELECT * FROM thay_doi WHERE lo=? AND nguon='chat' ORDER BY id", (r["lo"],)) if r["ai"] == "agent" and r["lo"] else ()
            tin.append({"id": r["id"], "ai": r["ai"], "chu": r["chu"], "gio": int(r["gio"]), "loi": bool(r["loi"]),
                        "thay_doi": [self._ra(x) for x in doi]})
        return {"tin": tin, "dang_lam": self.dang_lam}

    # ---- ô chat web: một lô riêng ở nơi ảo, trả lời bằng chữ cuối của bộ não, không gửi gì lên Zalo
    def gui(self, b):
        """Trả (mã HTTP, kết quả). Gọi sau khi trang quản lý đã kiểm cookie phiên và Origin."""
        chu = b.get("chu")
        if not isinstance(chu, str) or not chu.strip() or len(chu) > TOI_DA_CHAT:
            return 400, {"loi": "tin rỗng hoặc quá dài"}
        with self.khoa:
            if self.dang_lam:
                return 409, {"loi": "agent đang làm việc trước"}
            if self.dh.may.cl.gom.dung_khan:
                return 409, {"loi": "bot đang dừng khẩn cấp"}
            self.dang_lam = True
        self._them_tin("admin", chu.strip())
        self.luong = threading.Thread(target=self._chay, args=(chu.strip(),), daemon=True)
        self.luong.start()
        return 200, {"ok": True}

    def _them_tin(self, ai, chu, loi=False, lo=""):
        self.db.chay("INSERT INTO tin_agent(ai, chu, gio, loi, lo) VALUES(?, ?, ?, ?, ?)", (ai, chu, self.dh.dong_ho(), int(loi), str(lo)))

    def _chay(self, chu):
        may, db, noi = self.dh.may, self.db, mcp.AGENT_WEB
        id_, tra, hong = "", "Agent gặp lỗi, thử lại.", True
        try:
            t, model, ma = self.dh.dong_ho(), self.dh.model_mac_dinh(), may.cl.ma_lo()
            fm = self.dh.tro_ly_toan_quyen()  # 19-1: công tắc bật (mặc định) thì lô web mang toàn quyền máy, cwd = <dữ liệu>/tuy-bien/
            id_ = db.them_lo(noi, [], t, t, ["cau_hinh"], {}, model)
            chup = tuy_bien.chup(self.dh.thu_muc, id_) if fm else None  # 19-3: chụp trước lô (không chụp DB)
            cfg, _, cwd, ht = may.tao_mcp(noi, id_, ["cau_hinh"], ma, fm=fm)
            kh = f"<admin_web ma={ma}>\n{khoi._sach(chu)}\n</admin_web ma={ma}>\n{he_thong.NHAC_WEB}"
            skey = "session_" + noi
            kq = may.nao.chay_lo(LoVao(khoi=kh, cwd=cwd, quyen=("cau_hinh",), session=db.kv_lay(skey) or None, model=model,
                                       mcp_config=cfg, he_thong=ht, ma_lo=ma, han_gio=may.cl.han_gio, fm=fm,
                                       truoc_giet=lambda: may.tram.chet_the(id_)))
            if chup:
                sau_bam = tuy_bien.bam(self.dh.thu_muc)
                if sau_bam != chup[1]:
                    self.ghi("chat", "tuy-bien/" + chup[0], "Giao diện tuỳ biến / luật", "tuy_bien",
                             "Trợ lý toàn quyền máy đã đổi tệp (tuy-bien/ hoặc luat/)", {"chup": chup[0], "bam": chup[1]}, {"bam": sau_bam}, id_)
            if kq.loai == "ok" and kq.session:
                db.kv_dat(skey, kq.session)
            elif kq.loai == "mat_session":
                db.kv_dat(skey, "")
            if kq.loai in ("ok", "dang_nhap"):
                db.kv_dat("claude_dang_nhap", "1" if kq.loai == "ok" else "0")
            tong = may.dong_lo(id_)
            hong = kq.loai != "ok" or bool(tong.get("dung"))
            tra = "Đã dừng khẩn cấp." if tong.get("dung") else (kq.chu.strip() or "Đã xong.") if kq.loai == "ok" \
                else LOI_NAO.get(kq.loai, "Agent gặp lỗi, thử lại.")
            db.xong_lo(id_, "dung" if tong.get("dung") else "tra_loi" if kq.loai == "ok" else "loi", self.dh.dong_ho(), kq.giay,
                       [{"cong_cu": c, "ly_do": r} for c, r in zip(tong.get("cc", []), tong.get("tu_choi", []))],
                       0, kq.duration_ms, kq.duration_api_ms, kq.model_dung)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("agent").warning("chat web loi %s", type(e).__name__)
            id_ and may.dong_lo(id_)
            id_ and db.xong_lo(id_, "loi", self.dh.dong_ho(), 0, [])
        finally:
            self._them_tin("agent", tra, hong, id_)
            self.dang_lam = False

    # ---- máy báo admin trên Zalo (không nhờ bộ não nhớ báo)
    def bao(self):
        """Lô Zalo đã xong mà có thay đổi: MỘT tin vào chat riêng admin. Chưa nối Zalo thì giữ tới lần sau; đang Dừng thì im."""
        ds = self.db.cac_hang("SELECT t.id, t.mo_ta FROM thay_doi t JOIN lo l ON l.id = CAST(t.lo AS INTEGER) "
                              "WHERE t.bao=0 AND (l.trang_thai='done' OR l.id<=?) ORDER BY t.id", (self.lo_cu,))
        if not ds:
            return
        dh, tt = self.dh, self.dh.tt
        dung = dh.may.cl.gom.dung_khan
        r = dh.admin.admin and dh.chat_rieng(dh.admin.admin)
        if not dung and (not r or (tt and (tt.lay("ket_noi", "song") != "song" or tt.lay("phien", "dang_nhap") != "dang_nhap"))):
            return
        for x in ds:
            self.db.chay("UPDATE thay_doi SET bao=1 WHERE id=?", (x["id"],))
        if dung:
            return
        chu = "Đã đổi cấu hình:\n" + "\n".join(f"#{x['id']} {x['mo_ta']}" for x in ds) + '\nNhắn "Hoàn tác <số>" để hoàn tác.'
        try:
            dh.gui(r, chu, nhan="bao_admin")
        except (cau.SendUnconfirmed, cau.UnsafeSendError):
            self.db.ghi_su_kien(dh.dong_ho(), "bao_thay_doi_that_bai", so=len(ds))
