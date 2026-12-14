"""Trạm bot của công cụ MCP: nhận lệnh từ server MCP qua nen.kenh, ép luật (loi.mcp.Ep), lọc, rồi mới gửi qua tầng gửi.
Không ghi nội dung tin ra ngoài bảng tin/sổ gửi. gui(thread, chu, quote) là tầng gửi (thật hoặc giả)."""

import json
import os
import secrets
import threading
import time

from zalobot.loi import hen, loc, mcp
from zalobot.loi.mcp import chuan

CAU_RATE = "rate limit send: quá %d lần/phút (đổi bằng env ZALO_RATE_SEND)"
CAU_RATE_DOC = "rate limit messages: quá %d lần/phút (đổi bằng env ZALO_RATE_READN)"
KHONG_GUI = {"luu-tru", "rieng", "nhan", ".lo-vao", "luat", "claude.md"}  # trong thư mục nhóm, không bao giờ gửi ra Zalo (NK-29; luật của admin)
LOI = {"the_sai": "thẻ lô không hợp lệ", "the_chet": "lô đã đóng", "khoa_kenh": "kênh tạm khoá", "ngoai_quyen": "ngoài quyền của lô",
       "tham_so_cam": "tham số bị cấm", "tham_so_sai": "tham số sai", "lo_khac": "không phải lô này",
       "lo_dong": "đã reply, lô đóng, không gửi thêm",
       "tin_tay": "đã có tin tay trong nhóm, không gửi",
       "rong": "tin rỗng", "msg_khac_thread": "tin trích không có trong nhóm này; gửi lại không trích",
       "tep_ngoai_vung": "tệp nằm ngoài vùng được gửi của nhóm này", "tep_khong_co": "không có tệp này",
       "khong_phai_tin_bot": "không phải tin do bot gửi trong nhóm này", "poll_khac_thread": "không phải bình chọn do bot tạo trong nhóm này",
       "qua_lo": "quá 5 tin mỗi lô", "qua_hen": "quá 5 hẹn mỗi lô", "tran_qt": "quá trần quản trị nhóm (5/giờ, 20/ngày)", "tran_ts": "quá trần tìm số (10/ngày)",
       "tran_kb": "quá trần kết bạn (1/phút, 5/ngày)", "hen_khac_thread": "không có hẹn này trong nhóm này", "trung": "tin trùng trong 60 giây", "khong_co_cong_cu": "không có công cụ này", "qua_doi": "quá 20 thay đổi mỗi lô"}


class Tram:
    def __init__(self, db, gui, bi_mat=(), the_he=0, rate_send=None, dong_ho=time.time, rate_doc=None):
        self.db, self.gui, self.bi_mat, self.dong_ho = db, gui, tuple(bi_mat), dong_ho
        self.ep = mcp.Ep(the_he, mcp.rate_tu_env(os.environ.get("ZALO_RATE_SEND")) if rate_send is None else rate_send,
                         mcp.rate_tu_env(os.environ.get("ZALO_RATE_READN"), mcp.RATE_DOC_MAC_DINH) if rate_doc is None else rate_doc)
        self.ep.co_tin = lambda thread, msg_id: isinstance(msg_id, str) and bool(
            self.db.hang("SELECT 1 FROM tin WHERE thread=? AND msg_id=?", (str(thread), msg_id)))
        self.ep.co_gui = lambda thread, msg_id: isinstance(msg_id, str) and bool(self.db.hang(
            "SELECT 1 FROM so_gui WHERE thread=? AND msg_id=? AND trang_thai='da_gui' AND nhan='bot'", (str(thread), msg_id)))
        self.hen = hen.Hen(db, dong_ho)
        self.ep.co_hen = self.hen.co
        self.ep.dem_lenh = lambda loai, giay: self.db.hang("SELECT COUNT(*) FROM lenh_ngoai WHERE loai=? AND luc>?", (loai, self.dong_ho() - giay))[0]
        self.ep.co_poll = lambda thread, poll_id: isinstance(poll_id, str) and self.db.kv_lay("poll_" + poll_id) == str(thread)
        self.the_kenh, self.khoa, self.ghi = secrets.token_urlsafe(24), threading.Lock(), {}
        self.hanh_dong = None  # hanh_dong(thread, công cụ, tham số) -> chữ kết quả (react, undo, poll_*, hồ sơ); lỗi thì ném
        self.cau_hinh = None  # cau_hinh(thread, id lô, công cụ, tham số) -> {"ok", ...} (Agent.lam)
        self.dang_chan = None  # dang_chan(thread) -> True khi lô đang chạy của nơi có tin thử không --gui (DieuHanh nối)
        self.gui_tep, self.thu_muc_nhom = None, None  # gui_tep(thread, đường tuyệt đối); thu_muc_nhom(thread) -> thư mục nhóm

    def mo_lo(self, id_, thread, quyen, ma_khoi="", admin=""):
        """Đăng ký lô, trả thẻ lô (chỉ đưa cho server MCP qua tệp cấu hình 600)."""
        the = secrets.token_urlsafe(24)
        with self.khoa:
            self.ep.them_lo(id_, thread, quyen, the, self.ep.the_he, self.dong_ho(), admin)
            self.ghi[id_] = {"thread": thread, "gui": [], "tu_choi": [], "loc": 0, "ma_khoi": ma_khoi, "cli": [], "dau": None, "cc": [],
                             "tay": False, "dung": False, "tat": False, "the_he": self.ep.the_he}
        return the

    def dong_lo(self, id_):
        """Đóng lô, trả {"gui": [{"thread","chu"}], "tu_choi": [mã], "loc": số}."""
        with self.khoa:
            self.ep.dong_lo(id_, self.dong_ho())
            g = self.ghi.pop(id_, {"gui": [], "tu_choi": [], "loc": 0, "cli": [], "dau": None, "cc": []})
            g["dung"] = g.get("dung") or g.get("the_he", self.ep.the_he) != self.ep.the_he
            return g

    def chet_the(self, id_):
        """Làm thẻ lô chết NGAY (mọi lệnh sau đó bị từ chối), chưa lấy kết quả: gọi trước khi dừng cả cây tiến trình của lô."""
        with self.khoa:
            self.ep.dong_lo(id_, self.dong_ho())

    def dung_thread(self, thread):
        """Tắt phiên: đóng mọi lô của thread (thẻ chết, mọi lệnh sau đó bị từ chối)."""
        with self.khoa:
            for lo in self.ep.lo.values():
                if lo["thread"] == str(thread):
                    lo["dong"], lo["dung_luc"] = True, self.dong_ho()
                    if lo["id"] in self.ghi:
                        self.ghi[lo["id"]]["tat"] = True

    def tin_tay(self, thread):
        with self.khoa:
            self.ep.tin_tay.append((self.dong_ho(), str(thread)))
            for g in self.ghi.values():
                g["tay"] = g["tay"] or g["thread"] == str(thread)

    def dung_khan(self):
        with self.khoa:
            self.ep.the_he += 1

    def xu_ly(self, dl):
        """dl: {"lo": thẻ, "cong_cu", "tham_so"} (đã qua kiểm thẻ kênh). Trả {"ok": bool, "chu"|"loi": str}."""
        the, cc, ts = dl.get("lo"), dl.get("cong_cu"), dl.get("tham_so")
        with self.khoa:
            kq = self._xet_tep(the, cc, ts) or self.ep.goi(self.dong_ho(), the, cc, ts)
            lo = self.ep.lo.get(the)
            g = self.ghi.get(lo["id"]) if lo else None
            if g is not None and g["dau"] is None:
                g["dau"] = self.dong_ho()
            if kq != "ok":
                if g is not None:
                    g["tu_choi"].append(kq)
                    g["cc"].append(str(cc)[:40])
                return {"ok": False, "loi": CAU_RATE % self.ep.rate if kq == "rate" else
                        CAU_RATE_DOC % self.ep.rate_doc if kq == "rate_doc" else LOI.get(kq, kq)}
            thread, uid_admin, id_lo = lo["thread"], lo["admin"], lo["id"]
            if cc in mcp.NGOAI and cc != "note_list":  # (note_list là lệnh đọc, không tính) tính lệnh NGAY khi được duyệt (thử mà Zalo từ chối vẫn tính: nick có thể bị khoá)
                self.db.chay("INSERT INTO lenh_ngoai(luc, loai, cong_cu, thread) VALUES(?, ?, ?, ?)",
                             (self.dong_ho(), mcp.LOAI_NGOAI.get(cc, "qt"), cc, str(thread)))
        if cc in mcp.CAU_HINH:
            return self.cau_hinh(thread, id_lo, cc, ts) if self.cau_hinh else {"ok": False, "loi": LOI["khong_co_cong_cu"]}
        if cc in mcp.HEN:
            if cc != "hen_xem" and self.dang_chan and self.dang_chan(thread):  # 17-0g: hẹn tạo trong lô thử sẽ chạy thật về sau
                return {"ok": True, "chu": "tin thử: không đặt/xoá hẹn thật"}
            return self._hen(thread, uid_admin, cc, ts)
        if cc in mcp.NGOAI:
            chu = {"change_group_name": ts.get("name"), "create_note": ts.get("text"), "edit_note": ts.get("title"), "friend_send_request": ts.get("msg")}.get(cc)
            if chu and not loc.an_toan(chu, self.bi_mat, g["ma_khoi"] if g else ""):
                with self.khoa:
                    g["loc"] += 1
                return {"ok": False, "loi": "nội dung bị lọc, không gửi"}
            return self._hanh_dong(thread, cc, ts)
        if cc in mcp.HANH_DONG:
            if cc == "poll_create" and not loc.an_toan(ts["question"] + "\n" + "\n".join(ts["options"]), self.bi_mat, g["ma_khoi"] if g else ""):
                with self.khoa:
                    g["loc"] += 1
                return {"ok": False, "loi": "nội dung bị lọc, không gửi"}
            return self._hanh_dong(thread, cc, ts)
        if cc == "send":
            dau = len(g["cli"])
            chu = ts.get("message") or ""
            if chu.strip() and not loc.an_toan(chu, self.bi_mat, g["ma_khoi"] if g else ""):
                with self.khoa:
                    g["loc"] += 1
                return {"ok": False, "loi": "tin bị lọc, không gửi"}
            if chu.strip():  # chữ thành một tin trước, rồi mỗi tệp một tin
                cli = self.gui(thread, chu, ts.get("quote_msg_id"))
                with self.khoa:
                    g["gui"].append({"thread": thread, "chu": chu})
                    g["cli"] += [str(c) for c in cli or ()]
            r = self._gui_tep(the, thread, g, ts.get("files") or [])
            ids = [m for m in (self._msg_id(c) for c in g["cli"][dau:]) if m]
            return {**r, "chu": "đã gửi" + (" msg_id=" + ",".join(ids) if ids else "")} if r["ok"] else r
        if cc == "messages":
            return {"ok": True, "chu": json.dumps(self._doc(thread, ts), ensure_ascii=False)}
        if cc == "group_members_info":
            return self._hanh_dong(thread, cc, ts)
        return {"ok": True, "chu": "ok"}

    def _hen(self, thread, uid, cc, ts):
        """hen_tao/hen_xem/hen_xoa: chỉ đụng bảng hen của thread của lô (Ep đã kiểm quyền, admin, tham số)."""
        if cc == "hen_tao":
            ma, gio, lap, ke = self.hen.tao(thread, uid, ts["gio"], ts["lap"], ts["noi_dung"])
            return {"ok": True, "chu": f"đã hẹn id={ma} ({lap} {gio}); tới giờ máy gọi lại nhóm này"}
        if cc == "hen_xoa":
            self.hen.xoa(thread, ts["id"])
            return {"ok": True, "chu": "đã xoá hẹn " + str(ts["id"])}
        return {"ok": True, "chu": json.dumps([{k: h[k] for k in ("id", "gio", "lap", "noi_dung", "ke", "truoc")} for h in self.hen.xem(thread)],
                                              ensure_ascii=False)}

    def _msg_id(self, cli):
        r = self.db.hang("SELECT msg_id FROM so_gui WHERE cli=?", (str(cli),))
        return r[0] if r and r[0] else ""

    def _hanh_dong(self, thread, cc, ts):
        """Việc ngoài send: làm qua tầng Zalo (DieuHanh.hanh_dong). Zalo lỗi thì báo bộ não, không gửi lại."""
        self.db.kv_dat("hd_" + str(thread), int(self.dong_ho() * 1000))  # để Vong nhận ra tin hệ thống dội về là của hành động này, không phải tay
        try:
            return {"ok": True, "chu": self.hanh_dong(thread, cc, ts)}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "loi": f"không làm được {cc}: {str(e)[:80] or type(e).__name__}"}

    def _xet_tep(self, the, cc, ts):
        """send có files: mọi đường (sau realpath) phải nằm trong thư mục nhóm của lô và ngoài KHONG_GUI, không thì CẢ LỆNH bị từ chối (0 gửi, cả chữ)."""
        tep = ts.get("files") if cc == "send" and isinstance(ts, dict) else None
        lo = self.ep.lo.get(the)
        if not isinstance(tep, list) or not tep or lo is None or not self.gui_tep or not self.thu_muc_nhom:
            return "tep_ngoai_vung" if isinstance(tep, list) and tep and lo is not None and not self.gui_tep else None
        goc = os.path.realpath(self.thu_muc_nhom(lo["thread"]))
        for x in tep:
            if not isinstance(x, str) or not os.path.isabs(x):
                return "tham_so_sai"
            r = os.path.realpath(x)
            if not r.startswith(goc + os.sep):
                return "tep_ngoai_vung"
            if r[len(goc) + 1:].split(os.sep)[0].casefold() in KHONG_GUI:  # casefold: đĩa mac/Windows không phân biệt hoa thường
                return "tep_ngoai_vung"
            if not os.path.isfile(r):
                return "tep_khong_co"
        return None

    def _con_song(self, the):
        with self.khoa:
            lo = self.ep.lo.get(the)
            return bool(lo and not lo["dong"] and lo["the_he"] == self.ep.the_he)

    def _gui_tep(self, the, thread, g, tep):
        """Mỗi tệp một tin. Trước MỖI tệp xét lại thẻ lô (Dừng, tắt phiên, hết giờ giữa chừng thì 0 tệp đi tiếp)."""
        for x in tep:
            if not self._con_song(the):
                return {"ok": False, "loi": LOI["the_chet"]}
            ten = os.path.basename(x)
            try:
                cli = self.gui_tep(thread, os.path.realpath(x))
            except Exception as e:  # noqa: BLE001 - Zalo từ chối (quá 25 MB...) hay lỗi khác: báo bộ não và báo lại trong nhóm
                ly_do = str(e)[:80] or type(e).__name__
                try:
                    if self._con_song(the):  # Dừng giữa lúc đang tải tệp: không gửi cả tin báo lỗi (NK-30)
                        self.gui(thread, f"không gửi được tệp {ten}: {ly_do}")
                except Exception:  # noqa: BLE001
                    pass
                return {"ok": False, "loi": f"không gửi được tệp {ten}: {ly_do}"}
            with self.khoa:
                g["gui"].append({"thread": thread, "chu": "", "tep": ten})
                g["cli"] += [str(c) for c in cli or ()]
        return {"ok": True, "chu": "đã gửi"}

    def _doc(self, thread, ts):
        n, truoc, text = ts.get("limit", 20), ts.get("truoc_msg_id"), ts.get("text")
        sql, tham = "SELECT msg_id, uid, ten, chu, gio FROM tin WHERE thread=? AND loai IS NOT 'thu_hoi'", [thread]
        if truoc:
            sql += " AND gio < COALESCE((SELECT gio FROM tin WHERE msg_id=? AND thread=?), 0)"
            tham += [str(truoc), thread]
        if text and text.strip():  # ponytail: lọc bằng Python để không phân biệt hoa thường cả chữ Việt; quét cả nhóm, đủ cho nhóm nhỏ
            k = chuan(text)
            r = [x for x in self.db.cac_hang(sql + " ORDER BY gio DESC", tham) if k in chuan(x[3] or "")][:n]
        else:
            r = self.db.cac_hang(sql + " ORDER BY gio DESC LIMIT ?", (*tham, n))
        return [{"msg_id": a, "uid": b, "ten": c, "chu": d, "gio": e} for a, b, c, d, e in reversed(r)]


def bat_may_chu(tram):
    """Mở kênh UNIX socket (thư mục tạm 700, đường ngắn) phục vụ trạm. Trả (đường socket, sự kiện dừng)."""
    import tempfile

    from zalobot.nen import chung, kenh as nk

    if chung.may() == "windows":  # named pipe có DACL chỉ người dùng hiện tại (không UNIX socket, không TCP)
        h, duong, api = nk.tao_may_chu_windows()
        dung, _ = nk.chay_nen_windows(api, h, duong, tram.the_kenh, tram.xu_ly)
        return duong, dung
    sock, duong = nk.tao_may_chu_mac(tempfile.mkdtemp(prefix="zbk-"))
    dung, _ = nk.chay_nen(sock, tram.the_kenh, tram.xu_ly)
    return duong, dung


def tep_mcp(thu_muc, duong_kenh, the_kenh, the_lo, run_py, cau_hinh=False):
    """Tệp mcp-config quyền 600 trong thu_muc (thẻ nằm trong tệp, không trên dòng lệnh)."""
    from zalobot.nen import chung

    python, env_venv = chung.lenh_python({})
    cfg = {"mcpServers": {"zalo": {"command": python, "args": [run_py, "mcp"], "env": {
        **env_venv, "ZALOBOT_KENH": duong_kenh, "ZALOBOT_KENH_THE": the_kenh, "ZALOBOT_THE_LO": the_lo,
        **({"ZALOBOT_CAU_HINH": "1"} if cau_hinh else {})}}}}  # chỉ để liệt kê công cụ; quyền thật do trạm xét theo thẻ lô
    duong = os.path.join(thu_muc, "mcp-%s.json" % secrets.token_hex(4))
    chung.ghi_bi_mat(duong, json.dumps(cfg))
    return duong
