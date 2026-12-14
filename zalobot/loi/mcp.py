"""Xét lệnh công cụ MCP: máy tự ép tham số, quyền, thẻ lô, tốc độ. Thuần logic, đồng hồ do người gọi đưa vào."""

import re
import unicodedata

from zalobot.loi import hen

HANH_DONG = ("react", "undo", "poll_create", "poll_get", "poll_lock")  # không nhận thread: luôn là thread của lô
HEN = ("hen_tao", "hen_xem", "hen_xoa")
NGOAI = ("group_add_members", "group_remove_members", "change_group_name", "create_note", "pin_conversation_set", "find_user", "friend_send_request", "edit_note", "note_list")
LOAI_NGOAI = {"find_user": "ts", "friend_send_request": "kb"}  # còn lại là qt
TRAN = {"qt": ((3600, 5), (86400, 20)), "ts": ((86400, 10),), "kb": ((60, 1), (86400, 5))}  # (giây, số lệnh tối đa) toàn bot
CHI_ADMIN = ("hen_tao", "hen_xoa") + NGOAI  # cần lô có tin của admin (máy nhận theo uid)
# Công cụ cấu hình (chat với agent): chỉ lô mang quyền cau_hinh, do MÁY gắn lúc tạo lô (không phải tick của nơi nào)
CAU_HINH = ("cau_hinh_xem", "nhom_dat", "luat_ghi", "the_tao", "model_mac_dinh", "hoan_tac")
AGENT_WEB = "agent-web"  # nơi ảo của ô chat trên trang quản lý
TOI_DA_DOI_LO = 20
SO_DT = re.compile(r"\+?[0-9]{8,15}")
UID = re.compile(r"[0-9]{1,20}")
CONG_CU = ("send", "reply", "messages", "group_members_info") + HANH_DONG + HEN + NGOAI
CAN_QUYEN = {"send": "tl", "react": "tl", "undo": "tl", "messages": "tc", "group_members_info": "hs",
             "poll_create": "bc", "poll_get": "bc", "poll_lock": "bc", "hen_tao": "nh", "hen_xem": "nh", "hen_xoa": "nh",
            "find_user": "ts", "friend_send_request": "kb", **{c: "qt" for c in NGOAI if c not in ("find_user", "friend_send_request")},
             **{c: "cau_hinh" for c in CAU_HINH}}
KHOA_CAM = {"threadid", "thread", "group", "groupid", "chatid", "uid", "files", "file"}
TOI_DA_HEN_LO, TOI_DA_LO, TOI_DA_TEP, RATE_MAC_DINH, RATE_DOC_MAC_DINH = 5, 5, 5, 20, 0  # đọc không trần (như AGS)
GIAY_CUA_SO = 60      # cửa sổ đếm của rate gửi/đọc, tin trùng, sai thẻ, tin tay
GIAY_LO_CHET = 600    # lô đóng quá chừng này thì bỏ khỏi self.lo (thẻ vào tập thẻ chết, trần TRAN_THE_CHET)
TRAN_THE_CHET = 1000


def chuan(s):
    return " ".join(unicodedata.normalize("NFC", s).split()).lower()


class Ep:
    def __init__(self, the_he=0, rate_send=None, rate_doc=None):
        self.the_he, self.rate = the_he, RATE_MAC_DINH if rate_send is None else rate_send
        self.rate_doc, self.doc = RATE_DOC_MAC_DINH if rate_doc is None else rate_doc, []  # ZALO_RATE_READN: mặc định 0 = không trần
        self.lo, self.tin_cua, self.tin_tay, self.sai_the, self.khoa_den, self.gui = {}, set(), [], [], -1, []
        self.the_chet = {}  # thẻ của lô đã dọn khỏi self.lo (trần TRAN_THE_CHET)
        self.co_tin = lambda thread, msg_id: (thread, msg_id) in self.tin_cua  # chạy thật: Tram thay bằng tra bảng tin
        self.co_gui = lambda thread, msg_id: False  # tin do bot gửi (có trong so_gui); Tram thay bằng tra sổ
        self.dem_lenh = lambda loai, giay: 0  # số lệnh ts/kb/qt đã chạy trong `giay` giây qua (toàn bot); Tram thay bằng tra DB
        self.co_hen = lambda thread, ma: False  # hẹn còn hiệu lực của thread này; Tram thay bằng tra bảng hen
        self.co_poll = lambda thread, poll_id: False  # bình chọn do bot tạo trong thread này; Tram thay bằng tra kv
        self.co_moi_nhat = lambda thread, msg_id: False  # 17-1: tin này là tin MỚI NHẤT của thread; Tram thay bằng tra bảng tin

    def them_lo(self, id_, thread, quyen, the, the_he, bat, admin=""):
        self.lo[the] = {"admin": admin, "hen": 0, "id": id_, "thread": thread, "quyen": set(quyen), "the_he": the_he, "bat": bat,
                        "reply": False, "dong": False, "n": 0, "doi": 0}

    def dong_lo(self, id_, t=0.0):
        """Đóng lô. `t` là giờ đóng (dùng để dọn lô chết sau GIAY_LO_CHET); không truyền thì coi như đóng từ đầu."""
        for lo in self.lo.values():
            if lo["id"] == id_:
                lo["dong"], lo["dung_luc"] = True, t

    def _don(self, t):
        """Cắt mọi danh sách đếm theo cửa sổ GIAY_CUA_SO: Ep sống suốt phiên, không được phình.
        tin_tay giữ cửa sổ RIÊNG: một mục còn hiệu lực khi lô đang mở của nó chưa đóng (bắt đầu từ lúc lô mở)."""
        self.sai_the = [s for s in self.sai_the if t - s < GIAY_CUA_SO]  # khoá kênh vẫn tính trên danh sách đã cắt
        self.doc = [s for s in self.doc if t - s < GIAY_CUA_SO]
        self.gui = [x for x in self.gui if t - x[0] < GIAY_CUA_SO]
        self.tin_tay = [x for x in self.tin_tay if t - x[0] < GIAY_CUA_SO
                        or any(not lo["dong"] and lo["bat"] <= x[0] <= t for lo in self.lo.values())]

    def _don_lo_chet(self, t, the, lo):
        """Lô đóng đã quá GIAY_LO_CHET: bỏ khỏi self.lo, nhớ thẻ vào tập thẻ chết (trần TRAN_THE_CHET) để vẫn trả the_chet."""
        if not lo["dong"] or t - lo.get("dung_luc", 0.0) <= GIAY_LO_CHET:
            return lo
        self.lo.pop(the, None)
        self.the_chet[the] = None
        while len(self.the_chet) > TRAN_THE_CHET:
            self.the_chet.pop(next(iter(self.the_chet)))
        return None

    def goi(self, t, the, cong_cu, tham_so):
        self._don(t)
        if t < self.khoa_den:
            return "khoa_kenh"
        lo = self.lo.get(the)
        if lo is not None:
            lo = self._don_lo_chet(t, the, lo)
        if lo is None or lo["dong"] or lo["the_he"] != self.the_he:
            self.sai_the.append(t)
            if len(self.sai_the) >= 5:
                self.khoa_den, self.sai_the = t + 120, []
            return "the_chet" if (lo is not None or the in self.the_chet) else "the_sai"
        if cong_cu not in CONG_CU and cong_cu not in CAU_HINH:
            return "khong_co_cong_cu"
        can = CAN_QUYEN.get(cong_cu)
        if can and can not in lo["quyen"]:
            return "ngoai_quyen"
        if cong_cu in CHI_ADMIN and not lo["admin"]:
            return "ngoai_quyen"
        ts = tham_so if isinstance(tham_so, dict) else {}
        if any(re.sub("[^a-z]", "", str(k).lower()) in KHOA_CAM and not (cong_cu == "send" and k == "files") and not (cong_cu == "friend_send_request" and k == "uid") for k in ts):
            return "tham_so_cam"
        if cong_cu in CAU_HINH:
            if lo["reply"]:
                return "lo_dong"
            if cong_cu != "cau_hinh_xem":
                if lo["doi"] >= TOI_DA_DOI_LO:
                    return "qua_doi"
                lo["doi"] += 1
            return "ok"
        if cong_cu == "reply":
            if ts.get("batch_id") is not None and str(ts["batch_id"]) != str(lo["id"]):
                return "lo_khac"
            if ts.get("action") not in ("done", "skip"):
                return "tham_so_sai"
            lo["reply"] = True
            return "ok"
        if cong_cu == "send":
            return self._send(t, lo, ts)
        if cong_cu in HANH_DONG:
            return self._hanh_dong(t, lo, cong_cu, ts)
        if cong_cu in HEN:
            return self._hen(t, lo, cong_cu, ts)
        if cong_cu in NGOAI:
            return self._ngoai(t, cong_cu, ts)
        if cong_cu == "messages":
            n = ts.get("limit")
            if "limit" in ts and (isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 50):
                return "tham_so_sai"
            if "text" in ts and not isinstance(ts["text"], str):
                return "tham_so_sai"
            if self.rate_doc > 0 and sum(1 for s in self.doc if t - 60 < s <= t) >= self.rate_doc:
                return "rate_doc"
            self.doc.append(t)
            return "ok"
        return "ok"

    def _ngoai(self, t, cc, ts):
        """qt, ts, kb: tham số đúng hình, rồi trần toàn bot (đếm lệnh đã chạy trong DB)."""
        chu = lambda k, toi_da: isinstance(ts.get(k), str) and 0 < len(ts[k].strip()) <= toi_da  # noqa: E731
        if cc in ("group_add_members", "group_remove_members"):
            ds = ts.get("uids")
            ok = isinstance(ds, list) and 1 <= len(ds) <= 20 and all(isinstance(x, str) and UID.fullmatch(x) for x in ds)
        elif cc == "change_group_name":
            ok = chu("name", 100)
        elif cc == "create_note":
            ok = chu("text", 1000) and isinstance(ts.get("pin", False), bool)
        elif cc == "edit_note":
            ok = chu("title", 1000) and isinstance(ts.get("topic_id"), str) and bool(re.fullmatch(r"[0-9A-Za-z_-]{1,40}", ts["topic_id"])) \
                and isinstance(ts.get("pin"), bool)
        elif cc == "note_list":
            return "ok"  # lệnh đọc: không tham số, không tính trần qt
        elif cc == "pin_conversation_set":
            ok = isinstance(ts.get("pin"), bool)
        elif cc == "find_user":
            ok = isinstance(ts.get("phone"), str) and bool(SO_DT.fullmatch(ts["phone"].strip()))
        else:
            ok = isinstance(ts.get("uid"), str) and bool(UID.fullmatch(ts["uid"])) and isinstance(ts.get("msg", ""), str) and len(ts.get("msg", "")) <= 150
        if not ok:
            return "tham_so_sai"
        loai = LOAI_NGOAI.get(cc, "qt")
        if any(self.dem_lenh(loai, giay) >= toi_da for giay, toi_da in TRAN[loai]):
            return "tran_" + loai
        return "ok"

    def _hen(self, t, lo, cc, ts):
        if cc == "hen_tao":
            if not hen.kiem(ts, t):
                return "tham_so_sai"
            if lo["hen"] >= TOI_DA_HEN_LO:
                return "qua_hen"
            lo["hen"] += 1
            return "ok"
        if cc == "hen_xoa":
            return "ok" if self.co_hen(lo["thread"], ts.get("id")) else "hen_khac_thread"
        return "ok"

    def _hanh_dong(self, t, lo, cc, ts):
        """react/undo/poll_*: chỉ tác động thread của lô; lô đã reply hay có tin tay thì không làm."""
        if lo["reply"]:
            return "lo_dong"
        if any(th == lo["thread"] and lo["bat"] <= s <= t for s, th in self.tin_tay):
            return "tin_tay"
        chu = lambda k: ts.get(k) if isinstance(ts.get(k), str) and ts[k].strip() else None  # noqa: E731
        if cc == "poll_create":
            ds = ts.get("options")
            if not chu("question") or not isinstance(ds, list) or not 2 <= len(ds) <= 10 or any(not isinstance(x, str) or not x.strip() for x in ds):
                return "tham_so_sai"
            return "ok"
        if cc in ("poll_get", "poll_lock"):
            if not chu("poll_id"):
                return "tham_so_sai"
            return "ok" if self.co_poll(lo["thread"], ts["poll_id"]) else "poll_khac_thread"
        if not chu("msg_id") or (cc == "react" and "icon" in ts and not chu("icon")):
            return "tham_so_sai"
        if cc == "undo":
            return "ok" if self.co_gui(lo["thread"], ts["msg_id"]) else "khong_phai_tin_bot"
        return "ok" if self.co_tin(lo["thread"], ts["msg_id"]) else "msg_khac_thread"

    def _send(self, t, lo, ts):
        if lo["reply"]:
            return "lo_dong"
        if any(th == lo["thread"] and lo["bat"] <= s <= t for s, th in self.tin_tay):
            return "tin_tay"
        m, tep = ts.get("message"), ts.get("files")
        if tep is not None and (not isinstance(tep, list) or len(tep) > TOI_DA_TEP or any(not isinstance(x, str) or not x for x in tep)):
            return "tham_so_sai"
        if m is not None and not isinstance(m, str):
            return "rong"
        if not (m or "").strip() and not tep:
            return "rong"
        m = m or ""
        q = ts.get("quote_msg_id")
        if q is not None and not self.co_tin(lo["thread"], q):
            return "msg_khac_thread"
        # 17-1: tin được trích là tin MỚI NHẤT của thread -> bỏ quote, gửi thường (trả lời ngay tin cuối thì không trích)
        if q is not None and self.co_moi_nhat(lo["thread"], q):
            ts.pop("quote_msg_id", None)  # pop TẠI CHỖ: Tram đọc lại chính dict này khi gửi
        if lo["n"] >= TOI_DA_LO:
            return "qua_lo"
        c = chuan(m) + "".join("\0" + x for x in (tep or []))
        if any(th == lo["thread"] and cc == c and t - s < 60 for s, th, cc in self.gui):
            return "trung"
        if self.rate > 0 and sum(1 for s, _, _ in self.gui if t - 60 < s <= t) >= self.rate:
            return "rate"
        lo["n"] += 1
        self.gui.append((t, lo["thread"], c))
        return "ok"


def chay_ca(v):
    e = Ep(v["the_he"], v.get("rate_send"), v.get("rate_doc"))
    e.tin_cua = {(x["thread"], x["msg_id"]) for x in v.get("tin", [])}
    cho, ra = sorted(v["lo"], key=lambda x: x["bat"]), []
    for ev in sorted(v["su_kien"], key=lambda x: x["t"]):
        while cho and cho[0]["bat"] <= ev["t"]:
            lo = cho.pop(0)
            e.them_lo(lo["id"], lo["thread"], lo["quyen"], lo["the"], lo["the_he"], lo["bat"])
        k = ev["loai"]
        if k == "goi":
            ra.append(e.goi(ev["t"], ev["the"], ev["cong_cu"], ev["tham_so"]))
        elif k == "dung":
            e.the_he += 1
        elif k == "dong_lo":
            e.dong_lo(ev["lo"], ev["t"])
        elif k == "tin_tay":
            e.tin_tay.append((ev["t"], ev["thread"]))
    return {"ket_qua": ra}


def rate_tu_env(gia_tri, mac_dinh=RATE_MAC_DINH):
    """ZALO_RATE_SEND (mặc định 20) / ZALO_RATE_READN (mặc định 0 = không trần): số nguyên >= 0 (0 = tắt);
    rỗng, chữ hay số âm → mặc định, không bao giờ tự tắt."""
    try:
        n = int(str(gia_tri).strip())
    except ValueError:
        return mac_dinh
    return n if n >= 0 else mac_dinh
