"""Điều hành bot đợt 2: nối tin vào gom lô và mã admin, tầng gửi thật, các thao tác của web (nhóm, Dừng, model, admin, nhật ký).
Không có nội dung tin trong bất kỳ kết quả nào của lớp này."""

import hashlib
import json
import logging
import os
import re
import secrets
import threading
import time
import unicodedata
from pathlib import Path

from zalobot.loi import admin as ad, im_tin, media, mcp, nhom, quyen, tin_thu, vong
from zalobot.loi import agent, luat
from zalobot.loi.may import May, bam_che
from zalobot.loi.so_tin import CapId, SoTin
from zalobot.nen import chung
from zalobot.zalo import cau

TIM_MODEL = re.compile(r"[A-Za-z0-9._\[\]-]{1,60}")
QUYEN_DOT2 = quyen.CO  # tl, so, tc, bc, hs (tên cũ giữ cho khỏi đổi nơi dùng)
LOC_NHOM = ("tat_ca", "dang_nghe", "chua_nghe", "rieng")


def che(uid):
    s = str(uid or "")
    return s[:2] + "…" + s[-3:] if len(s) > 6 else "…"


def khong_dau(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn").replace("đ", "d")


class DieuHanh:
    def __init__(self, db, cau_zalo, bo_nao, thu_muc, tt=None, gom_giay=30, dong_ho=time.time, bi_mat=(), lay_tep=None):
        self.db, self.cau, self.nao, self.thu_muc, self.tt, self.dong_ho = db, cau_zalo, bo_nao, thu_muc, tt, dong_ho
        self.so, self.cap, self.khoa_gui = SoTin(db), CapId(int(db.kv_lay("cli_cuoi", "0") or 0), dong_ho), threading.Lock()
        self.may = May(db, bo_nao, thu_muc, self.gui, bi_mat, gom_giay, dong_ho, gui_tep=self.gui_tep, hanh_dong=self.hanh_dong)
        self.lay_tep, self.dang_tai = lay_tep or media.lay_that, {}  # lay_tep(link, tệp): tầng tải (giả được như tầng gửi)
        self.chan_thu = {}  # 17-0: thread -> {msg_id tin thử không --gui}; chỉ chặn LÔ chứa các tin đó
        self.may.cl.cho_tep = self.cho_tai
        self.bot_uid = db.kv_lay("bot_uid")
        self.admin = ad.Admin(self.bot_uid)
        self.admin.admin = db.kv_lay("admin_uid") or None
        self.uv = {"id": "", "ten": ""}
        self.bao_doi = []  # [(admin cũ, admin mới)] chờ gửi tin báo ở nhịp kế
        self.may.mo(dong_ho(), self.admin.admin, self.bot_uid)
        self.may.cl.gom.dung_khan = db.kv_lay("dung") == "1"
        self.may.cl.chat_rieng_admin = lambda: self.chat_rieng(self.admin.admin) if self.admin.admin else None
        self.hen, self.hen_bo_lo = self.may.tram.hen, []
        self.agent = agent.Agent(self)
        self.may.tram.cau_hinh = self.agent.lam
        self.may.tram.dang_chan = self._dang_chan
        try:  # ZALO_HEN_VONG: chu kỳ vòng kiểm hẹn (giây, mặc định 30); lệch tối đa 3 vòng, quá thì tính bỏ lỡ
            self.hen_vong = max(0.05, float(os.environ.get("ZALO_HEN_VONG") or 30))
        except ValueError:
            self.hen_vong = 30.0
        self._hen_khoa = threading.Lock()
        self.nang_cap_the()
        self.thu_muc_nhom_luc_khoi_dong()

    # ---- tầng gửi thật: sổ tin ghi TRƯỚC khi gửi, để tin nick bot về sau nhận ra là của bot
    def gui(self, thread, chu, quote=None, nhan="bot"):
        if self._dang_chan(thread):  # 17-0: lô này có tin thử không --gui -> ghi chan_thu, không tới kênh
            self._ghi_chan(thread, chu or "", quote or "", "[gui]")
            return []
        o = self.cau_hinh_nhom(thread)  # chat riêng chưa cấu hình: loại lấy từ nơi tin đầu tiên được thấy, không mặc định "nhóm"
        ra = []
        q = quote and self.db.hang("SELECT uid, msg_id, cli, gio, chu FROM tin WHERE thread=? AND msg_id=?", (str(thread), str(quote)))
        for phan in [str(chu)]:  # một lần gửi = một tin, không chia, không trần độ dài (như AGS; Zalo tự xử lý tin dài)
            with self.khoa_gui:
                cli = self.cap.cap()
                self.db.kv_dat("cli_cuoi", self.cap.cuoi)
            self.so.ghi_so(thread, cli, phan, int(self.dong_ho() * 1000), cau.plain(phan))
            nhan != "bot" and self.db.chay("UPDATE so_gui SET nhan=? WHERE cli=?", (nhan, str(cli)))
            try:
                self.cau.msg_id_cuoi = None
                self.cau.send(thread, phan, o["loai"] == "nhom", cli, **({"quote": dict(q)} if q else {}))
                self.so.gui_xong(cli, "da_gui", getattr(self.cau, "msg_id_cuoi", None))
                ra.append(cli)
            except cau.SendUnconfirmed as e:
                self.so.gui_xong(cli, "chua_ro")
                ph = getattr(self.cau, "phan_hoi_cuoi", None) or {}  # chỉ mã/lý do, không nội dung tin
                logging.getLogger("dieu_hanh").warning(
                    "send chua ro: %s ok=%s ma=%s loi=%s", e, ph.get("ok"), ph.get("ma"), str(ph.get("loi"))[:30])
                raise
            except cau.UnsafeSendError:
                self.so.gui_xong(cli, "hong")
                raise
        return ra

    def hanh_dong(self, thread, cc, ts):
        """react, undo, poll_*, group_members_info của lô (Tram đã kiểm quyền, thread, tin thuộc nhóm). Trả chữ cho bộ não; lỗi thì ném."""
        if self._dang_chan(thread):  # 17-0f: như gui()/gui_tep(), lô có tin thử không --gui -> không thao tác thật trên Zalo
            self._ghi_chan(thread, "[" + cc + "] " + json.dumps(ts, ensure_ascii=False)[:200], "", "[hanh_dong]")
            return "tin thử: không làm thật " + cc
        la_nhom = self.cau_hinh_nhom(thread)["loai"] == "nhom"
        if cc == "react":
            r = self.db.hang("SELECT cli FROM tin WHERE thread=? AND msg_id=?", (str(thread), ts["msg_id"]))
            self.cau.react(thread, ts["msg_id"], r["cli"] or ts["msg_id"], la_nhom, ts.get("icon") or "HEART")
            return "đã thả cảm xúc"
        if cc == "undo":
            r = self.db.hang("SELECT cli FROM so_gui WHERE thread=? AND msg_id=?", (str(thread), ts["msg_id"]))
            self.cau.undo(thread, ts["msg_id"], r["cli"], la_nhom)
            return "đã thu hồi"
        if cc == "poll_create":
            if not la_nhom:
                raise ValueError("chỉ tạo bình chọn trong nhóm")
            pid = self.cau.poll_create(thread, ts["question"], ts["options"])
            self.db.kv_dat("poll_" + pid, thread)
            return f"đã tạo bình chọn poll_id={pid}"
        if cc in ("group_add_members", "group_remove_members", "change_group_name", "create_note", "edit_note", "note_list"):
            if not la_nhom:
                raise ValueError("chỉ làm trong nhóm")
            if cc == "change_group_name":
                self.cau.group_rename(thread, ts["name"].strip())
                return "đã đổi tên nhóm"
            if cc == "create_note":
                tid = self.cau.note_create(thread, ts["text"].strip(), bool(ts.get("pin")))
                return "đã tạo ghi chú" + (" và ghim" if ts.get("pin") else "") + (f" topic_id={tid}" if tid else "")
            if cc == "note_list":
                return json.dumps(self.cau.note_list(thread), ensure_ascii=False)
            if cc == "edit_note":
                self.cau.note_edit(thread, ts["topic_id"], ts["title"].strip(), ts["pin"])
                return "đã sửa ghi chú và ghim" if ts["pin"] else "đã sửa ghi chú và bỏ ghim"
            (self.cau.group_add if cc == "group_add_members" else self.cau.group_remove)(thread, ts["uids"])
            return "đã %s %d thành viên" % ("thêm" if cc == "group_add_members" else "xoá", len(ts["uids"]))
        if cc == "pin_conversation_set":
            self.cau.pin_conversation(thread, la_nhom, ts["pin"])
            return "đã ghim hội thoại" if ts["pin"] else "đã bỏ ghim hội thoại"
        if cc == "find_user":
            r = self.cau.find_user(ts["phone"].strip())
            return json.dumps(r, ensure_ascii=False) if r else "không tìm thấy người dùng này"
        if cc == "friend_send_request":
            self.cau.friend_request(ts["uid"], ts.get("msg", ""))
            return "đã gửi lời mời kết bạn"
        if cc == "poll_get":
            return json.dumps(self.cau.poll_get(ts["poll_id"]), ensure_ascii=False)
        if cc == "poll_lock":
            self.cau.poll_lock(ts["poll_id"])
            return "đã khoá bình chọn"
        return self.ho_so_nhom(thread)

    def ho_so_nhom(self, thread):
        """group_members_info: hồ sơ các uid đã thấy trong thread (chỉ thread này). Zalo lỗi thì dùng hồ sơ đã lưu."""
        uids = [r[0] for r in self.db.cac_hang("SELECT DISTINCT uid FROM tin WHERE thread=? AND uid != '' ORDER BY uid", (str(thread),))]
        try:
            moi = self.cau.members(uids)
        except Exception as e:  # noqa: BLE001 - Zalo lỗi: trả bản đã lưu, không làm hỏng lô
            logging.getLogger("dieu_hanh").warning("lay ho so loi %s", type(e).__name__)
            moi = []
        luc = int(self.dong_ho() * 1000)
        for p in moi:
            if p["id"] in uids:  # chỉ nhận uid đã thấy trong thread này
                self.db.dat_ho_so(p["id"], luc, p["displayName"], p["zaloName"], p["avatar"])
        ra = []
        for u in uids:
            r = self.db.hang("SELECT ten_hien_thi, ten_zalo, avatar FROM ho_so WHERE uid=?", (u,))
            ra.append({"id": u, "displayName": r["ten_hien_thi"] if r else "", "zaloName": r["ten_zalo"] if r else "",
                       "avatar": r["avatar"] if r else ""})
        return json.dumps(ra, ensure_ascii=False)

    def gui_tep(self, thread, duong, nhan="bot"):
        """Gửi MỘT tệp (ảnh, video, tệp khác) vào thread: ghi sổ TRƯỚC khi gửi như gửi chữ, để khung dội của nick bot nhận ra là của bot."""
        if self._dang_chan(thread):  # 17-0: như gui(), ghi đường tệp vào sổ để đo
            self._ghi_chan(thread, "[tep] " + str(duong), "", "[gui_tep]")
            return []
        o = self.cau_hinh_nhom(thread)
        with self.khoa_gui:
            cli = self.cap.cap()
            self.db.kv_dat("cli_cuoi", self.cap.cuoi)
        self.so.ghi_so(thread, cli, "[tep]", int(self.dong_ho() * 1000))
        nhan != "bot" and self.db.chay("UPDATE so_gui SET nhan=? WHERE cli=?", (nhan, str(cli)))
        try:
            self.cau.msg_id_cuoi = None
            self.cau.send_tep(thread, duong, o["loai"] == "nhom", cli)
            self.so.gui_xong(cli, "da_gui", getattr(self.cau, "msg_id_cuoi", None))
        except cau.SendUnconfirmed:
            self.so.gui_xong(cli, "chua_ro")
            raise
        except Exception:
            self.so.gui_xong(cli, "hong")
            raise
        return [cli]

    # ---- tin đã lưu đi tiếp: mã admin, tin tay, gom lô
    def truoc_luu(self, t):
        """Thấy mọi tin, kể cả thread chưa bật: chỉ để nhận mã admin."""
        if not self.bot_uid:
            self.bot_uid = self.db.kv_lay("bot_uid")
            self.admin.bot_uid = self.bot_uid
            self.may.cl.gom.bot_uid = self.bot_uid
        if not tin_thu.la_tin_thu(t):  # 17-0: tin thử máy KHÔNG BAO GIỜ khớp admin (không cau_hinh/fm/đổi admin)
            co_uv = self.admin.ung_vien
            self.admin.tin(self.dong_ho(), t["uid"], t["loai"], t["chu"], t["gio"], t["msg_id"])
        else:
            co_uv = self.admin.ung_vien
        if self.admin.ung_vien and self.admin.ung_vien != co_uv:
            self.uv = {"id": secrets.token_hex(6), "ten": t.get("ten", "")}
            self.db.kv_dat("chat_rieng_" + t["uid"], t["thread"])  # phạm vi da_bat không lưu tin chat này: nhớ để còn báo admin
            self.dam_bao_nhom(t["thread"], "rieng", t.get("ten", ""))
        self.may.cl.gom.dat_admin(self.admin.admin)

    def sau_luu(self, t):
        """Tin đã lưu: tin tay chặn lô, rồi vào gom lô."""
        if t.get("tay"):
            self.may.tram.tin_tay(t["thread"])
        self.dam_bao_nhom(t["thread"], t["loai"], t.get("ten", "") if t["loai"] == "rieng" else "")
        t.get("uid") and t.get("ten") and self.db.dat_ho_so(t["uid"], int(self.dong_ho() * 1000), t["ten"])
        self.may.tin(t)
        if t.get("lien_ket") and t.get("kieu_tep") in ("anh", "tep", "video") and not (t.get("la_nick_bot") or t.get("lay_lai")) \
                and self.cau_hinh_nhom(t["thread"])["nghe"]:  # voice: chỉ ghi link (như AGS), không tải
            self.dang_tai[t["msg_id"]] = ev = threading.Event()
            threading.Thread(target=self.tai_tep, args=(t, ev), daemon=True).start()

    def tai_tep(self, t, ev):
        """Tải tệp nhận về nhom/<thread>/media/<mã tin>.<đuôi>, ghi media_path. Lỗi: tin vẫn có, media_path trống, Nhật ký ghi lỗi."""
        try:
            d = media.luu(self.lay_tep, t["lien_ket"], self.may.cwd(t["thread"]) / "media", t["msg_id"], t.get("ten_tep", ""), t["kieu_tep"])
            self.db.dat_media(t["msg_id"], d)
        except Exception as e:  # noqa: BLE001 - tải hỏng không được làm sập bot
            self.db.ghi_su_kien(self.dong_ho(), "tai_tep_loi", thread=che(t["thread"]), kieu_loi=type(e).__name__)
        finally:
            ev.set()
            self.dang_tai.pop(t["msg_id"], None)

    def cho_tai(self, msg_ids, giay=60):
        han = time.time() + giay
        for m in list(msg_ids):
            ev = self.dang_tai.get(m)
            ev and ev.wait(max(0, han - time.time()))

    def dam_bao_nhom(self, thread, loai, ten=""):
        """Thread đã có tin mà chưa có cấu hình: ghi mặc định (không nghe) để web liệt kê được."""
        if not self.db.kv_lay("nhom_" + str(thread)):
            nhom.dat(self.db, thread, loai=loai, ten=ten)

    def dong_bo_nhom(self):
        """Lấy danh sách nhóm của nick bot (chỉ đọc) vào cấu hình, không đổi nghe/quyền đã đặt."""
        for gid, ten in self.cau.list_groups():
            o = nhom.lay(self.db, gid)
            nhom.dat(self.db, gid, loai="nhom", ten=ten or o["ten"])

    def nhip(self):
        """Mỗi vòng của bot: chạy lô đủ điều kiện; nhóm của nick bot đồng bộ một lần khi đã đăng nhập, rồi mỗi 10 phút."""
        self.may.cl.buoc()
        if self.dong_ho() >= getattr(self, "_don_luc", 0):  # bản gốc tin giữ 30 ngày
            self._don_luc = self.dong_ho() + 3600
            self.db.don_tin_tho(int(self.dong_ho() * 1000))
        self.vong_hen()
        self.bao_admin()
        self.bao_doi_admin()
        self.agent.bao()
        self.kiem_im_tin()
        if self.dong_ho() >= getattr(self, "_nhom_luc", 0) and self.db.kv_lay("bot_uid"):
            self._nhom_luc = self.dong_ho() + 600
            try:
                self.dong_bo_nhom()
            except Exception:  # noqa: BLE001 - đồng bộ nhóm hỏng không được làm sập vòng
                pass

    def vong_hen(self):
        """Mỗi hen_vong giây: hẹn tới giờ vào lô của đúng thread (resume session nhóm). Đang Dừng thì để nguyên (im hoàn toàn).
        Lệch quá 3 vòng, hoặc nhóm không nhận được lô lúc tới giờ: KHÔNG chạy bù, dời hẹn, gom vào MỘT tin báo admin."""
        t = self.dong_ho()
        if t < getattr(self, "_hen_luc", 0) or not self._hen_khoa.acquire(blocking=False):
            return
        try:
            self._hen_luc = t + self.hen_vong
            if self.may.cl.gom.dung_khan:
                return
            for h in self.hen.den_han(t):
                if not self.hen.nhan(h):
                    continue  # giờ hẹn này đã có vòng khác chốt
                with self.may.cl.khoa:
                    ly_do = "tre" if t - h["ke"] > 3 * self.hen_vong else self.may.cl.gom.them_hen(
                        t, h["thread"], {"id": "h%d" % h["id"], "noi_dung": h["noi_dung"], "tao": h["tao"]})
                self.hen.doi(h, t, ly_do is None)
                if ly_do:
                    self.hen_bo_lo.append((h, ly_do))
                    self.db.ghi_su_kien(t, "hen_bo_lo", hen="h%d" % h["id"], ly_do=ly_do, thread=che(h["thread"]))
            self.bao_hen_bo_lo()
        finally:
            self._hen_khoa.release()

    def bao_hen_bo_lo(self):
        """MỘT tin ở chat riêng admin liệt kê các hẹn bỏ lỡ (qua tầng gửi thường). Chưa nối Zalo hay chưa có chat riêng: giữ tới lần sau."""
        if not self.hen_bo_lo or not self.admin.admin or (self.tt and (self.tt.lay("ket_noi", "song") != "song" or self.tt.lay("phien", "dang_nhap") != "dang_nhap")):
            return
        r = self.chat_rieng(self.admin.admin)
        if not r:
            return
        ds, self.hen_bo_lo = self.hen_bo_lo, []
        dong = [f"#h{h['id']} ({nhom.lay(self.db, h['thread'])['ten'] or h['thread']}, {time.strftime('%d/%m %H:%M', time.localtime(h['ke']))}): {h['noi_dung'][:30]}"
                for h, _ in ds]
        try:
            self.gui(r, "Hẹn bỏ lỡ: " + "; ".join(dong) + ". Bot không chạy bù.", nhan="bao_admin")
        except (cau.SendUnconfirmed, cau.UnsafeSendError):
            pass

    def kiem_im_tin(self, ngay=3 * 3600, dem=8 * 3600):
        """Cảnh báo thread đang nghe im quá ngưỡng (web + Nhật ký, mỗi lần im một dòng). Dùng im_tin.thread_im; không đụng Chrome."""
        if self.dong_ho() < getattr(self, "_im_luc", 0) or not self.tt:
            return
        self._im_luc = self.dong_ho() + 60
        cuoi = {}
        for th in self.thread_biet():
            r = self.db.hang("SELECT MAX(gio) FROM tin WHERE thread=? AND uid<>?", (th, tin_thu.UID))  # 17-0: tin thử không tính im tin
            if nhom.lay(self.db, th)["nghe"] and r and r[0]:
                cuoi[th] = r[0] / 1000
        t = self.dong_ho()
        song, phien = self.tt.lay("ket_noi", "song"), self.tt.lay("phien", "dang_nhap")
        if song != "song" or phien != "dang_nhap":
            self.db.kv_dat("canh_bao_im_tin", "[]")  # đứt kết nối/phiên: không phải nhóm im; web không kẹt cảnh báo cũ
            return
        ds = im_tin.thread_im(t, time.localtime(t).tm_hour, song, phien, cuoi, ngay, dem)
        da = json.loads(self.db.kv_lay("im_tin_da_ghi", "{}"))  # thread -> tin cuối lúc ghi: mỗi đợt im một dòng
        for th in ds:
            da.get(th) != cuoi[th] and self.db.ghi_su_kien(t, "im_tin", thread=che(th))
            da[th] = cuoi[th]
        self.db.kv_dat("im_tin_da_ghi", json.dumps({th: v for th, v in da.items() if th in cuoi and cuoi[th] == v}))
        self.db.kv_dat("canh_bao_im_tin", json.dumps(ds))

    def chat_rieng(self, uid):
        """Thread chat riêng của admin: nơi mã được nhắn (kv) hoặc tin riêng đã lưu."""
        r = self.db.kv_lay("chat_rieng_" + str(uid)) or self.db.hang(
            "SELECT thread FROM tin WHERE uid=? AND loai='rieng' ORDER BY gio DESC LIMIT 1", (uid,))
        return (r if isinstance(r, str) else r[0]) if r else None

    def bao_admin(self):
        """Claude hết hạn mức (gom nghỉ 900 giây) hoặc mất đăng nhập: ghi lần báo (tối đa 1 lần/giờ mỗi loại);
        gửi MỘT tin riêng cho admin."""
        with self.may.cl.khoa:
            ds, self.may.cl.gom.bao_admin = self.may.cl.gom.bao_admin, []
            dn, self.may.cl.bao_dn = self.may.cl.bao_dn, []
        chu = (["Claude đã hết hạn mức, bot nghỉ 15 phút rồi thử lại."] if ds else []) + \
              (["Claude chưa đăng nhập hoặc đăng nhập đã hết hạn. Admin hãy đăng nhập lại claude trên máy chạy bot."] if dn else [])
        if not chu or not self.admin.admin or self.may.cl.gom.dung_khan:  # đang Dừng: im hoàn toàn, bỏ luôn tin chờ
            return
        r = self.chat_rieng(self.admin.admin)
        if not r:
            return
        for c in chu:
            try:
                self.gui(r, c, nhan="bao_admin")
            except (cau.SendUnconfirmed, cau.UnsafeSendError):
                pass

    # ---- web
    def state(self):
        a = self.admin.admin
        ten = self.db.kv_lay("admin_ten")
        dau = time.mktime(time.strptime(time.strftime("%Y-%m-%d", time.localtime(self.dong_ho())), "%Y-%m-%d"))
        n = self.db.hang("SELECT COUNT(*) FROM lo WHERE chay>=?", (dau,))[0]
        return {"admin": {"ten": ten, "uid_che": che(a)} if a else None, "dung": self.may.cl.gom.dung_khan,
                "model_mac_dinh": self.model_mac_dinh(), "tro_ly_toan_quyen": self.tro_ly_toan_quyen(), "claude": {"dang_nhap": self.db.kv_lay("claude_dang_nhap", "1") == "1"},
                "goi_hom_nay": n, "im_tin": len(json.loads(self.db.kv_lay("canh_bao_im_tin", "[]")))}

    def model_mac_dinh(self):
        return self.db.kv_lay("model_mac_dinh") or "sonnet"

    def tro_ly_toan_quyen(self):
        """19-0: chưa có khoá thì BẬT. Chỉ trang quản lý (tay) đổi được; không công cụ cấu hình nào của agent chạm vào."""
        return self.db.kv_lay("tro_ly_toan_quyen") != "0"

    def dat_tro_ly_toan_quyen(self, bat, nguon="tay"):
        if not isinstance(bat, bool):
            return 400, {"loi": "bat phải là true hoặc false"}
        with self.agent.khoa:
            truoc = self.tro_ly_toan_quyen()
            self.db.kv_dat("tro_ly_toan_quyen", "1" if bat else "0")
            if truoc != bat:
                self.agent.ghi(nguon, "", "Cả bot", "tro_ly",
                               f"Trợ lý ô chat web toàn quyền máy: {'bật' if truoc else 'tắt'} → {'bật' if bat else 'tắt'}", truoc, bat)
                self.db.kv_dat("session_" + mcp.AGENT_WEB, "")  # phiên cũ mang quyền cũ: bỏ đi, lô sau mở phiên mới
        return 200, {"ok": True, "bat": bat}

    def thread_biet(self):
        r = {x[0] for x in self.db.cac_hang("SELECT thread FROM chats")} | {x[0] for x in self.db.cac_hang("SELECT thread FROM tin")}
        r |= {x[0] for x in self.db.cac_hang("SELECT thread FROM dem_bo")}
        r |= {x[0][5:] for x in self.db.cac_hang("SELECT khoa FROM kv WHERE khoa LIKE 'nhom\\_%' ESCAPE '\\'")}
        return sorted(r)

    def ds_nhom(self, q="", loc="tat_ca"):
        ra, cl = [], self.may.cl
        goc = luat.goc_luat(self.thu_muc)
        dung = luat.dang_dung(goc)
        info = luat.thong_tin_the(goc, self.nhan_cua_bo()) if dung else {}
        for th in self.thread_biet():
            o = self.cau_hinh_nhom(th)
            ten = o["ten"] or self.ten_tu_tin(th)
            if q and khong_dau(q) not in khong_dau(ten + " " + th):
                continue
            if loc == "dang_nghe" and not o["nghe"] or loc == "chua_nghe" and o["nghe"] or loc == "rieng" and o["loai"] != "rieng":
                continue
            q_lo = quyen.bo_quyen_lo(o["tick"])[0]
            if not o["nghe"]:
                tt = "khong_nghe"
            elif o["phien"] == "tat":
                tt = "tat"
            elif "tl" not in q_lo:
                tt = "khong_tl"
            elif th in cl.gom.dang_chay:
                tt = "dang_xu_ly"
            else:
                tt = "bat"
            ra.append({"thread": th, "ten": ten, "loai": o["loai"], "la_rieng_admin": self.la_rieng_admin(th), "nghe": bool(o["nghe"]), "phien": o["phien"], "quyen": q_lo,
                       "trang_thai": tt, "chua_xu_ly": self.chua_xu_ly(th) if o["phien"] == "tat" else 0,
                       "model": o["model"], "vai": o["vai"], "co_session": bool(self.db.kv_lay("session_" + th)),
                       "phien_mo": bool(self.may.phien.get(th) and self.may.phien[th].song()),
                       "cach_noi": o.get("cach_noi", "moi_tin"), **self.the_cua_noi(goc, dung, th, o, info),
                       "bao_the": self.agent.bao_the(th, o["loai"], o["the"])})
        rieng = self.db.kv_lay("the_rieng", "")
        return {"nhom": ra, "co_luat": dung, "the_ds": luat.danh_sach_the(goc) if dung else [], "the_rieng": rieng,
                "the_rieng_loi": luat.loi_the_gan(goc, rieng) if dung else ""}

    def nhan_cua_bo(self):
        return luat.nhan_dieu(luat.goc_luat(self.thu_muc))[0]

    def the_cua_noi(self, goc, dung, th, o, info):
        """Cho màn Nhóm: thẻ đã gắn, thẻ đang dùng, tóm tắt (vai · năng lực · kỹ năng), cảnh báo xung đột, lỗi thẻ mất."""
        if not dung:
            return {"thu_muc": self.may.duong_nhom(th).name, "the": o["the"], "the_dung": "", "the_tom": "", "the_loi": "", "canh_bao": []}
        the = luat.tim_the(goc, th, o["loai"], o["the"])
        i = info.get(the) or {}
        gio = self.gio_hen(th)
        return {"thu_muc": self.may.duong_nhom(th).name, "the": o["the"], "the_dung": the or "", "the_loi": luat.loi_the_gan(goc, o["the"]),
                "the_tom": luat.tom_tat_the(i) if the else "",
                "canh_bao": [x for x in i.get("canh_bao", []) if x["ma"] != "X6"] + ([x for x in luat.canh_bao_the(luat.doc_tep(goc, the) or "", None, gio)
                                                                                   if x["ma"] == "X6"] if the else [])}

    def la_rieng_admin(self, thread):
        a = self.admin.admin
        return bool(a) and self.cau_hinh_nhom(thread)["loai"] == "rieng" and self.chat_rieng(a) == thread

    def ds_hen(self):
        return {"hen": [{**h, "ten_nhom": nhom.lay(self.db, h["thread"])["ten"] or self.ten_tu_tin(h["thread"]) or h["thread"]}
                        for h in self.hen.xem()]}

    def xoa_hen(self, ma):
        ok = self.hen.xoa_web(ma)
        ok and self.db.ghi_su_kien(self.dong_ho(), "hen_xoa_web", hen=str(ma)[:12])
        return (200, {"ok": True}) if ok else (404, {"loi": "không có hẹn này"})

    def chua_xu_ly(self, thread):
        """Số tin của thread chưa nằm trong lô nào (hiện khi phiên tắt)."""
        da = set()
        for (m,) in self.db.cac_hang("SELECT msg_ids FROM lo WHERE thread=?", (thread,)):
            da |= set(json.loads(m or "[]"))
        return sum(1 for (m,) in self.db.cac_hang("SELECT msg_id FROM tin WHERE thread=?", (thread,)) if m not in da)

    def ten_tu_tin(self, thread):
        r = self.db.hang("SELECT ten FROM tin WHERE thread=? AND ten<>'' ORDER BY gio DESC LIMIT 1", (thread,))
        return r[0] if r else ""

    def cau_hinh_nhom(self, thread):
        """Cấu hình nhóm; chưa từng đặt thì loại lấy từ nơi tin đầu tiên được thấy."""
        o = nhom.lay(self.db, thread)
        if not self.db.kv_lay("nhom_" + str(thread)):
            o["loai"] = self.db.kv_lay("loai_" + str(thread)) or o["loai"]
            o["loai"] == "rieng" and o.update(the=self.db.kv_lay("the_rieng", ""))
        return o

    def gio_hen(self, thread):
        """Các giờ "HH:MM" của hẹn đang chờ ở một nơi (để báo X6 khi thẻ ghi giờ mà nơi đó không có hẹn)."""
        return {f"{int(m[0]):02d}:{m[1]}" for h in self.hen.xem(thread) for m in re.findall(r"(\d{1,2}):(\d{2})$", str(h["gio"]))}

    def the_hop_le(self, t):
        """Giá trị trường `the`: "" (tự theo tên tệp), "-" (không thẻ) hoặc đường một thẻ có thật trong danh mục Phân vai."""
        return isinstance(t, str) and (t in ("", "-") or (t.startswith(luat.DAU_THE) and t in luat.cac_tep(luat.goc_luat(self.thu_muc))))

    def thu_muc_nhom_luc_khoi_dong(self):
        """15-B: dời thư mục cũ nhom/<thread> sang tên mới (mỗi nơi một lần, lỗi thì giữ tên cũ), rồi tạo sẵn tai-lieu/ cho nơi đang Nghe. Không chặn bot."""
        try:
            self.may.doi_thu_muc_cu()
            for th in self.thread_biet():
                if self.cau_hinh_nhom(th)["nghe"]:
                    self.may.chuan_bi_thu_muc(th)
        except Exception:  # noqa: BLE001 - việc dọn thư mục không được làm bot không lên
            logging.getLogger(__name__).exception("thư mục nhóm")

    def nhom_mo_thu_muc(self, thread):
        """POST /api/nhom/<thread>/mo-thu-muc: tạo sẵn tai-lieu/ rồi mở thư mục nhóm bằng trình quản lý tệp."""
        if thread not in self.thread_biet():
            return 404, {"loi": "thread lạ"}
        d = self.may.chuan_bi_thu_muc(thread)
        try:
            chung.mo_thu_muc(d)
        except OSError as e:
            return 500, {"loi": "không mở được thư mục: " + type(e).__name__}
        return 200, {"ok": True, "ten": d.name}

    def nang_cap_the(self):
        """Một lần khi lên bản có luật: nơi đang Nghe mà có ô vai thì ô vai thành thẻ. Không tắt Nghe nơi nào."""
        if self.db.kv_lay("luat_nang_cap"):
            return
        for (khoa,) in self.db.cac_hang("SELECT khoa FROM kv WHERE khoa LIKE 'nhom\\_%' ESCAPE '\\'"):
            th = khoa[5:]
            o = nhom.lay(self.db, th)
            if o["nghe"] and (o["vai"] or "").strip():
                luat.tao_the_tu_vai(self.thu_muc, th, o["loai"], o["ten"], o["vai"]) and self.db.ghi_su_kien(self.dong_ho(), "luat_tao_the", thread=che(th))
        self.db.kv_dat("luat_nang_cap", "1")

    # ---- luật
    def luat_xem(self):
        goc = luat.goc_luat(self.thu_muc)
        tep, tran, dung = luat.cac_tep(goc), luat.cau_hinh(self.thu_muc), luat.dang_dung(goc)
        loi = luat.chu_loi(luat.soat(goc, tran)) if dung else []
        ds, noi, gio_hen = [], {}, {}
        for th in self.thread_biet():
            o = self.cau_hinh_nhom(th)
            the = luat.tim_the(goc, th, o["loai"], o["the"])
            the and noi.setdefault(the, []).append(o["ten"] or self.ten_tu_tin(th) or th)
            the and gio_hen.setdefault(the, set()).update(self.gio_hen(th))
            if not (o["nghe"] or the):
                continue
            chu = luat.doc_tep(goc, the) if the else ""
            cu = self.thu_muc / "luat-ban-doc" / (th + ".md")
            ds.append({"thread": th, "ten": o["ten"] or self.ten_tu_tin(th), "nghe": bool(o["nghe"]), "the": the or "",
                       "vai": "\n".join(d for _, d in luat.muc_the(chu or "", "Vai")[1]).strip(),
                       "ma": luat.ghep(goc, the, "" if the else o["vai"])[1] if dung else "", "co_ban_doc": cu.is_file()})
        return {"dang_dung": dung, "tep": tep, "loi": loi[:100], "ghep_luc": int(self.db.kv_lay("luat_ghep_luc", "0") or 0),
                "nhom": ds, "co_hoan_tac": luat.co_hoan_tac(self.thu_muc), "danh_muc": luat.danh_muc(goc, tran, noi, gio_hen),
                "may_chan": {m: {"mo_ta": a, "cho": b} for m, (a, b) in luat.MAY_CHAN.items()}}

    def luat_tep(self, duong):
        chu = luat.doc_tep(luat.goc_luat(self.thu_muc), duong)
        return (404, {"loi": "không có tệp"}) if chu is None else (200, {"chu": chu, "ma": hashlib.sha256(chu.encode("utf-8")).hexdigest()})

    def luat_ghi(self, b):
        """POST /api/luat/ghi {duong, noi_dung, ma_cu}: sửa tay một tệp luật, đúng đường luat_ghi của agent (soát, giữ bản cũ khi lỗi mới, Lịch sử nguồn tay, Hoàn tác).
        ma_cu = sha256 chữ lúc mở ("" = tệp mới); tệp đã đổi từ lúc mở thì 409, không ghi."""
        duong, chu, ma_cu = b.get("duong"), b.get("noi_dung"), b.get("ma_cu")
        if not isinstance(duong, str) or not isinstance(chu, str) or not isinstance(ma_cu, str):
            return 400, {"loi": "thiếu đường, nội dung hoặc mã lúc mở"}
        if not luat._duong_ghi_duoc(duong):
            return 400, {"loi": "đường không hợp lệ"}
        with self.agent.khoa:
            cu = luat.doc_tep(luat.goc_luat(self.thu_muc), duong)
            ma_nay = "" if cu is None else hashlib.sha256(cu.encode("utf-8")).hexdigest()
            if ma_nay != ma_cu:
                return 409, {"loi": "tệp đã đổi từ lúc mở, tải lại rồi sửa tiếp", "ma": ma_nay}
            loi, kq = self.agent._cc_luat_ghi({"duong": duong, "noi_dung": chu}, "tay", "")
        if loi:
            return 400, {"loi": loi}
        return 200, {"ok": True, "doi": kq != "nội dung không đổi", "ma": hashlib.sha256(chu.encode("utf-8")).hexdigest()}

    def luat_ban_doc(self, thread):
        """Bản đọc bot nhận ở lô kế tiếp của nơi này (bộ có lỗi thì là bản tốt gần nhất)."""
        if thread not in self.thread_biet():
            return 404, {"loi": "thread lạ"}
        o = self.cau_hinh_nhom(thread)
        chu, ma, loi = luat.ban_doc_cho(self.thu_muc, thread, o["loai"], o["the"], o["vai"], self.may.duong_nhom(thread))
        goc = luat.goc_luat(self.thu_muc)
        mat = luat.loi_the_gan(goc, o["the"]) if chu else ""
        the = luat.tim_the(goc, thread, o["loai"], o["the"]) if chu else None
        f = Path(self.thu_muc) / "luat-ban-doc" / f"{thread}.md"
        gio = self.gio_hen(thread)
        nhan = self.nhan_cua_bo()
        cb = [x for x in luat.canh_bao_the(luat.doc_tep(goc, the) or "", nhan, gio)] if the else []
        return 200, {"chu": chu, "ma": ma, "loi": loi + ([mat] if mat else []), "the_dung": the or "", "ten_the": luat._tieu_de(goc, the) if the else "",
                     "muc_the": luat.chia_the(goc, the) if the else None, "ghep_luc": int(f.stat().st_mtime) if chu and f.is_file() else 0, "canh_bao": cb}

    def luat_nhap(self, du_lieu):
        bo_qua = []
        loi = luat.nhap(self.thu_muc, du_lieu, bo_qua)
        self.db.ghi_su_kien(self.dong_ho(), "luat_nhap", ket_qua="loi" if loi else "ok", loi=loi[:5])
        return (400, {"loi": "chưa áp dụng", "chi_tiet": loi[:100]}) if loi else (
            200, {"ok": True, "so_bo_qua": len(bo_qua), "bo_qua": sorted(set(bo_qua))[:10]})

    def luat_tao_the(self, b):
        """POST /api/luat/the: thẻ mới từ khuôn trống 4 mục, qua đúng đường ghi của công cụ luat_ghi (soát, Lịch sử, Hoàn tác); gan = nơi gắn luôn."""
        ten, con, gan = b.get("ten"), b.get("thu_muc_con", ""), b.get("gan") or ""
        if not isinstance(ten, str) or not ten.strip() or len(ten) > 80 or not isinstance(con, str) or len(con) > 80 or not isinstance(gan, str):
            return 400, {"loi": "tên thẻ hoặc thư mục con không hợp lệ"}
        goc = luat.goc_luat(self.thu_muc)
        duong = luat.duong_the_moi(ten, con)
        if not duong or not luat._duong_ghi_duoc(duong):
            return 400, {"loi": "tên thẻ hoặc thư mục con không dùng được"}
        if not luat.dang_dung(goc):
            return 409, {"loi": "chưa có bộ luật"}
        if duong in luat.cac_tep(goc):
            return 409, {"loi": "thẻ này đã có"}
        if gan and gan != nhom.RIENG and gan not in self.thread_biet():
            return 400, {"loi": "nơi gắn lạ"}
        with self.agent.khoa:
            loi, _ = self.agent._cc_luat_ghi({"duong": duong, "noi_dung": luat.chu_the(ten.strip(), "")}, "tay", "")
        if loi:
            return 400, {"loi": loi}
        if gan:
            ma, kq = self.dat_nhom(gan, {"the": duong})
            if ma != 200:
                return 200, {"ok": True, "duong": duong, "gan_loi": kq.get("loi", "")}
        return 200, {"ok": True, "duong": duong}

    def luat_hoan_tac(self):
        if not luat.hoan_tac(self.thu_muc):
            # 409: hết bản lưu, hoặc bộ đã sửa từng tệp sau lần Nhập (lùi là xoá mất các sửa ấy)
            return 409, {"loi": luat._duoc_hoan_tac(luat.goc_luat(self.thu_muc))[1] or "không có bản để hoàn tác"}
        self.db.ghi_su_kien(self.dong_ho(), "luat_hoan_tac")
        return 200, {"ok": True}

    def luat_xuat_tep(self):
        """Lưu bộ luật thành .zip trong thư mục Downloads của người dùng rồi mở thư mục (trang chạy trong Chrome của bot, nơi không tải xuống được)."""
        thu = Path.home() / "Downloads"
        thu.mkdir(parents=True, exist_ok=True)  # KHÔNG dùng tao_thu_muc: nó chmod 0700 / icacls thư mục của người dùng
        goc_ten, f, n = time.strftime("luat-%Y%m%d-%H%M%S"), None, 1
        while f is None or f.exists():  # trùng tên (hai lần xuất cùng giây) thì thêm -2, -3..., không ghi đè
            f = thu / (goc_ten + ("" if n == 1 else f"-{n}") + ".zip")
            n += 1
        chung.ghi_bi_mat(f, luat.xuat(self.thu_muc))  # một lần, nguyên tử, quyền 600 cho tệp
        chung.mo_thu_muc(f.parent)
        return 200, {"ok": True, "tep": str(f)}

    def luat_mo_thu_muc(self):
        chung.mo_thu_muc(chung.tao_thu_muc(luat.goc_luat(self.thu_muc)))
        return 200, {"ok": True}

    def dat_nhom(self, thread, b, nguon="tay", lo=""):
        """Trả (mã HTTP, kết quả). Kiểm hết rồi mới lưu: lỗi thì không lưu gì. Có đổi thì ghi vào Lịch sử (nguon: tay | chat | zalo)."""
        if thread == nhom.RIENG:  # thẻ chung của mọi chat riêng: chỉ có trường "the"
            if set(b) != {"the"} or not self.the_hop_le(b["the"]):
                return 400, {"loi": "the"}
            with self.agent.khoa:
                truoc = self.agent.gia_tri_nhom(thread)
                self.db.kv_dat("the_rieng", b["the"])
                self.agent.ghi_nhom(thread, truoc, nguon, lo)
            return 200, {"ok": True}
        if thread not in self.thread_biet():
            return 404, {"loi": "thread lạ"}
        cu, kw = self.cau_hinh_nhom(thread), {}
        if "nghe" in b:
            if not isinstance(b["nghe"], bool):
                return 400, {"loi": "nghe"}
            kw["nghe"] = b["nghe"]
        if "the" in b:  # 14-B: gắn thẻ bất kỳ; thẻ không bắt buộc (không thẻ vẫn nghe, nhận bản đọc chung)
            if not self.the_hop_le(b["the"]):
                return 400, {"loi": "the"}
            kw["the"] = b["the"]
        if "phien" in b:
            if b["phien"] not in ("bat", "tat"):
                return 400, {"loi": "phien"}
            kw["phien"] = b["phien"]
        if "quyen" in b:
            qs = b["quyen"]
            if not isinstance(qs, list) or any(q not in QUYEN_DOT2 for q in qs):
                return 400, {"loi": "quyen"}
            kw["tick"] = [q for q in QUYEN_DOT2 if q in qs]
            if "fm" in kw["tick"] and "fm" not in cu["tick"]:  # tầng API của khoá fm: chỉ chat riêng admin hiện tại, phải có xác nhận
                if not self.la_rieng_admin(thread):
                    return 400, {"loi": "fm chỉ bật ở chat riêng của admin"}
                if b.get("xac_nhan_fm") is not True:
                    return 400, {"loi": "fm cần xác nhận"}
        if "model" in b:
            if not isinstance(b["model"], str) or (b["model"] and not TIM_MODEL.fullmatch(b["model"])):
                return 400, {"loi": "model"}
            kw["model"] = b["model"]
        if "vai" in b:
            if not isinstance(b["vai"], str) or len(b["vai"]) > 2000:
                return 400, {"loi": "vai"}
            kw["vai"] = b["vai"]
        if "cach_noi" in b:
            if b["cach_noi"] not in ("moi_tin", "goi_ten"):
                return 400, {"loi": "cach_noi"}
            kw["cach_noi"] = b["cach_noi"]
        with self.agent.khoa:
            truoc = self.agent.gia_tri_nhom(thread)
            nhom.dat(self.db, thread, loai=cu["loai"], ten=cu["ten"] or self.ten_tu_tin(thread), **kw)
            self.agent.ghi_nhom(thread, truoc, nguon, lo)
        if "nghe" in kw:
            self.db.bat_chat(thread, kw["nghe"], cu["loai"], cu["ten"])
        if kw.get("phien") == "tat" and cu["phien"] != "tat":
            self.db.kv_dat("tat_luc_" + thread, int(self.dong_ho()))
            self.may.cl.gom.tat_phien(thread)
            self.may.tram.dung_thread(thread)  # thẻ chết TRƯỚC (hợp đồng 2.7), rồi dừng cả cây claude của nhóm này
            self.may.nao.dung(self.may.cwd(thread))
        if kw.get("phien") == "bat" and cu["phien"] != "bat":
            self.may.cl.gom.bat_phien(thread)
        self.may.cl.gom.thread.update(nhom.bang_gom(self.db))
        if b.get("lam_moi") is True:
            self.lam_moi(thread)
        return 200, {"ok": True}

    def lam_moi(self, thread, cho=300):
        """Chờ lô đang chạy của thread xong (tối đa cho giây), rồi cất session cũ vào luu-tru/<thread>/ và bắt đầu session mới."""
        han = self.dong_ho() + cho
        while thread in self.may.cl.gom.dang_chay and self.dong_ho() < han:
            time.sleep(0.5)
        self.db.ghi_su_kien(self.dong_ho(), "lam_moi", thread=bam_che(thread))
        self.may.cat_session(thread)

    def dung(self, bat):
        if not isinstance(bat, bool):
            return 400, {"loi": "dung"}
        self.db.kv_dat("dung", "1" if bat else "0")
        if bat:
            self.may.cl.gom.dung()
            self.may.tram.dung_khan()
            self.may.nao.dung()
            self.may.phien and self.db.ghi_su_kien(self.dong_ho(), "dong_phien_do_dung")
            self.may.dong_het_phien()  # Dừng là im hoàn toàn: phiên tương tác đang mở cũng tắt
        else:
            self.may.cl.gom.chay_lai()
        return 200, {"ok": True}

    def phien(self, thread, lam, b):
        """Phiên tương tác của nhóm trên web: mo, dong, vao (phím gõ, chuỗi), co (cỡ khung). Trả (mã HTTP, kết quả)."""
        if thread not in self.thread_biet():
            return 404, {"loi": "thread lạ"}
        p = self.may.phien.get(thread)
        cot, hang = b.get("cot"), b.get("hang")
        ok = isinstance(cot, int) and isinstance(hang, int) and 10 <= cot <= 500 and 3 <= hang <= 200
        if lam == "mo":
            ma, kq = self.may.mo_phien(thread, cot if ok else 120, hang if ok else 32)
            ma == 200 and self.db.ghi_su_kien(self.dong_ho(), "mo_phien", thread=che(thread))
            return ma, kq
        if not p or not p.song():
            return 409, {"loi": "phiên chưa mở"}
        if lam == "dong":
            return 200, {"ok": self.may.dong_phien(thread)}
        if lam == "vao" and isinstance(b.get("d"), str):
            return 200, {"ok": p.ghi(b["d"].encode("utf-8"))}
        if lam == "co" and ok:
            p.co(cot, hang)
            return 200, {"ok": True}
        return 400, {"loi": "tham số"}

    def phien_doc(self, thread, tu):
        """Cho luồng SSE: (byte từ vị trí tu, vị trí cuối, đã đóng); None nếu nhóm chưa từng mở phiên."""
        p = self.may.phien.get(thread)
        return p.doc(tu) if p else None

    def dat_model(self, m, nguon="tay", lo=""):
        if not isinstance(m, str) or not TIM_MODEL.fullmatch(m):
            return 400, {"loi": "model"}
        with self.agent.khoa:
            truoc = self.model_mac_dinh()
            self.db.kv_dat("model_mac_dinh", m)
            self.agent.ghi_model(truoc, nguon, lo)
        return 200, {"ok": True}

    # ---- admin
    def sinh_ma(self):
        t, ma = self.dong_ho(), ad.sinh_ma()
        self.admin.sinh(t, ma)
        return {"ma": ma, "het_han": int(t + ad.HAN_MA)}

    def xem_admin(self):
        self.admin._het_han_uv(self.dong_ho())
        a, uv = self.admin.admin, self.admin.ung_vien
        return {"admin": {"ten": self.db.kv_lay("admin_ten"), "uid_che": che(a)} if a else None,
                "ung_vien": {"id": self.uv["id"], "ten": self.uv["ten"], "uid_che": che(uv)} if uv else None,
                "co_ma": self.admin.ma is not None and self.dong_ho() - self.admin.luc_sinh <= ad.HAN_MA}

    def xac_nhan(self, b):
        uv = self.admin.ung_vien
        ten = b.get("ten_admin")
        ok = bool(uv) and b.get("id_ung_vien") == self.uv["id"] and self.admin.xac_nhan(self.dong_ho(), True, ten, True)
        if not ok:
            return 409, {"loi": "ứng viên không khớp"}
        cu = self.db.kv_lay("admin_uid")
        self.db.kv_dat("admin_uid", uv)
        self.db.kv_dat("admin_ten", ten.strip())  # tên do người cài nhập, không lấy tên hiển thị Zalo
        if cu and cu != uv:
            self.doi_admin(cu, uv, ten.strip())
        self.may.cl.gom.dat_admin(uv)
        return 200, {"ok": True}

    def doi_admin(self, cu, moi, ten_moi=""):
        """Đổi admin (AD4a): dừng cây lô đang chạy, huỷ session chat riêng admin cũ, báo cả hai (gửi ở nhịp kế), ghi Nhật ký (uid che)."""
        self.db.kv_dat("session_" + cu, "")
        self.db.kv_dat("session_fm_" + cu, "")
        self.may.tram.dung_khan()  # thẻ chết trước, rồi mới dừng cả cây
        self.may.nao.dung()
        self.bao_doi.append((cu, moi))
        self.db.ghi_su_kien(self.dong_ho(), "doi_admin", cu=che(cu), moi=che(moi), ten_moi=ten_moi)

    def bao_doi_admin(self):
        """Gửi tin báo đổi admin vào chat riêng của admin cũ và admin mới (chat riêng chưa biết thì ghi Nhật ký là chưa báo được)."""
        ds, self.bao_doi = self.bao_doi, []
        if self.may.cl.gom.dung_khan:  # đang Dừng: IM HOÀN TOÀN, không gửi bù khi bỏ Dừng (Nhật ký, web vẫn có sự kiện)
            return
        for cu, moi in ds:
            for uid, chu in ((cu, "Admin của bot đã đổi sang người khác. Bạn không còn là admin."),
                             (moi, "Bạn đã trở thành admin của bot.")):
                r = self.chat_rieng(uid)
                try:
                    if not r:
                        raise cau.SendUnconfirmed("chua co chat rieng")
                    self.gui(r, chu, nhan="bao_admin")
                except (cau.SendUnconfirmed, cau.UnsafeSendError):
                    self.db.ghi_su_kien(self.dong_ho(), "bao_doi_admin_that_bai", uid=che(uid))

    def tu_choi(self, b):
        if self.admin.ung_vien and b.get("id_ung_vien") == self.uv["id"]:
            self.admin.tu_choi()
        return 200, {"ok": True}

    # ---- nhật ký (không có nội dung tin)
    def nhat_ky(self, loc="can_xem", ngay=14, thread=""):
        tu = self.dong_ho() - 86400 * ngay
        ds = self.db.cac_hang("SELECT * FROM lo WHERE COALESCE(chay, tao)>=? ORDER BY id DESC LIMIT 500", (tu,))
        ra, hn = [], {"da_xu_ly": 0, "tra_loi": 0, "im": 0, "can_xem": 0}
        dau = time.mktime(time.strptime(time.strftime("%Y-%m-%d", time.localtime(self.dong_ho())), "%Y-%m-%d"))
        for r in ds:
            tc = json.loads(r["tu_choi"] or "[]")
            can = r["ket_qua"] in ("timeout", "loi", "bo", "chan", "loc") or bool(tc)
            if (r["chay"] or r["tao"]) >= dau:
                hn["da_xu_ly"] += 1
                hn["tra_loi"] += r["ket_qua"] == "tra_loi"
                hn["im"] += r["ket_qua"] == "im"
                hn["can_xem"] += can and not r["da_xem"]
            if thread and r["thread"] != thread or loc == "can_xem" and (not can or r["da_xem"]):
                continue
            ra.append({"id": r["id"], "thread": r["thread"], "ten_nhom": "Trợ lý cấu hình (web)" if r["thread"] == mcp.AGENT_WEB else nhom.lay(self.db, r["thread"])["ten"],
                       "trang_thai": r["trang_thai"], "ket_qua": r["ket_qua"], "quyen": json.loads(r["quyen"] or "[]"),
                       "bo_quyen": json.loads(r["bo_quyen"] or "{}"), "tu_choi": tc, "bat_dau": r["chay"], "giay": r["giay"],
                       "model": r["model"], "can_xem": can, "da_xem": bool(r["da_xem"]), "luat": r["luat"] or ""})
        sk = [{"luc": int(r["luc"]), "loai": r["loai"], **json.loads(r["chi_tiet"] or "{}")} for r in
              self.db.cac_hang("SELECT * FROM su_kien WHERE luc>=? ORDER BY id DESC LIMIT 100", (tu,))]
        return {"lo": ra, "hom_nay": hn, "su_kien": sk, "su_kien_luat": self._su_kien_luat(tu, thread)}

    def _su_kien_luat(self, tu, thread=""):
        """Hai sự kiện màn Nhật ký vẽ xen với lô: làm mới do luật đổi, lỗi bộ luật. Hỏi riêng để sự kiện khác không đẩy mất."""
        ten = {bam_che(th): self.cau_hinh_nhom(th)["ten"] or self.ten_tu_tin(th) for th in self.thread_biet()}
        ra = []
        for r in self.db.cac_hang("SELECT * FROM su_kien WHERE luc>=? AND loai IN ('lam_moi','luat_loi','luat_doi','the_chat') ORDER BY id DESC LIMIT 500", (tu,)):
            ct = json.loads(r["chi_tiet"] or "{}")
            if r["loai"] == "lam_moi" and ct.get("ly_do") not in ("luật đổi", "đổi thư mục") or thread and ct.get("thread") != bam_che(thread):
                continue
            ra.append({"luc": int(r["luc"]), "loai": r["loai"], "ten_nhom": ten.get(ct.get("thread"), ""),
                       "ly_do": ct.get("ly_do", ""), "tep": ct.get("tep", ""), "viec": ct.get("viec", ""), "loi": [str(x)[:160] for x in ct.get("loi", [])[:3]], "dung_ban_cu": bool(ct.get("dung_ban_cu"))})
        return ra[:100]

    def da_xem(self, id_):
        self.db.chay("UPDATE lo SET da_xem=1 WHERE id=?", (int(id_),))
        return 200, {"ok": True}

    # ---- 17-0: tin thử máy
    def _dang_chan(self, thread):
        """Lô ĐANG CHẠY của nơi này có tin thử không --gui không? Chỉ chặn đúng lô đó, lô tin thật cùng nơi vẫn gửi."""
        ids = self.chan_thu.get(str(thread))
        if not ids:
            return False
        r = self.db.hang("SELECT msg_ids FROM lo WHERE thread=? AND trang_thai<>'done' ORDER BY id DESC LIMIT 1", (str(thread),))
        if not r or not r[0]:
            return False
        try:
            trong_lo = set(json.loads(r[0]))
        except (TypeError, ValueError):
            return False
        dung = ids & trong_lo
        if not dung:  # lô thử đã chạy xong: dọn để không phình theo số lần gọi --tin-thu
            self.chan_thu.pop(str(thread), None)
            return False
        return True

    def _ghi_chan(self, thread, chu_chuan, quote_msg_id, nhan):
        """Một dòng sổ gửi trạng thái chan_thu: lệnh gửi đã bị chặn, KHÔNG tới kênh. Đủ để ca chấm/web thấy."""
        self.db.chay("INSERT INTO so_gui(thread, cli, chu_chuan, gio, trang_thai, nhan, quote_msg_id) VALUES(?, '', ?, ?, ?, ?, ?)",
                     (str(thread), str(chu_chuan), int(self.dong_ho() * 1000), tin_thu.CHAN, str(nhan), str(quote_msg_id)))

    def chan_thu_rows(self):
        """Các dòng bảng gui trạng thái chan_thu (để ca chấm và web thấy lệnh gửi đã bị chặn, không tới kênh)."""
        return [{"thread": r["thread"], "chu": r["chu_chuan"], "quote_msg_id": r["quote_msg_id"] or "", "nhan": r["nhan"],
                 "gio": r["gio"]} for r in self.db.cac_hang("SELECT thread, chu_chuan, quote_msg_id, nhan, gio FROM so_gui "
                                                             "WHERE trang_thai=? ORDER BY id", (tin_thu.CHAN,))]


    def nhan_tin_thu(self, thread, chu, gui_that=False, so=None):
        """Bơm MỘT tin thử vào đúng đường tin thật: lưu bảng tin -> trước_lưu/sau_lưu -> gom -> lô.
        uid thu-may không bao giờ khớp admin nên không cau_hinh/fm/đổi admin. Không --gui thì chặn mọi lệnh gửi
        của nơi đó (ghi chan_thu). Trả {"ok", "thread", "msg_id", "so"}."""
        thread, loai = self.may.thread_theo_ten(thread)
        if not thread:
            return {"ok": False, "loi": "không tìm thấy nơi có tên đó"}
        so = int(so or tin_thu.so_tiep(self.db))
        while self.db.hang("SELECT 1 FROM tin WHERE msg_id=?", (tin_thu.msg_id(so),)):
            so += 1
        t = tin_thu.mk_tin(thread, chu, loai=loai or "nhom", so=so, gio=self.dong_ho() * 1000)
        if not gui_that:  # chặn đúng LÔ chứa tin này; lô tin thật của cùng nơi vẫn gửi ra kênh
            self.chan_thu.setdefault(str(thread), set()).add(t["msg_id"])
        vg = vong.Vong(self.db, self.cau, self.tt, sau_luu=self.sau_luu, truoc_luu=self.truoc_luu)
        kq = vg.luu(t)
        self.db.ghi_su_kien(self.dong_ho(), "tin_thu", thread=che(thread), msg_id=t["msg_id"], gui=bool(gui_that), ket_qua=kq)
        return {"ok": kq == "luu", "thread": thread, "msg_id": t["msg_id"], "so": so,
                "loi": "" if kq == "luu" else "tin đã có trong bảng tin"}
