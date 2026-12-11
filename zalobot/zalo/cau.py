"""Cầu Zalo chung (Bridge) + FakeBridge cho test và ca chạy giả. Cầu thật (Chrome) ở trinh_duyet.py."""

import base64
import binascii
import os
import re
import time

from zalobot.zalo.luong import BoDoc


class UnsafeSendError(Exception):
    """Không xác minh được đích hoặc Zalo từ chối: tin CHƯA đi."""


class SendUnconfirmed(Exception):
    """Không biết tin đã đi chưa: KHÔNG gửi lại."""


def tim_msg_id(x, sau=4):
    """msgId Zalo trả về cho lệnh gửi (số hoặc chuỗi số), tìm trong phản hồi giải mã; không có thì None."""
    if isinstance(x, dict) and sau:
        v = x.get("msgId")
        if isinstance(v, (int, str)) and not isinstance(v, bool) and str(v).isdigit():
            return str(v)
        return next((m for m in (tim_msg_id(y, sau - 1) for y in x.values()) if m), None)
    return None


def plain(chu):
    """Zalo hiện nguyên ký tự markdown: bỏ * ** __ ` và dấu # đầu dòng."""
    t = re.sub(r"\*+|__|`|(?<!\w)_|_(?!\w)", "", str(chu or ""))
    return re.sub(r"(?m)^#{1,6}[ \t]*", "", t)


def chia_tin(chu, gioi_han):
    """Chia theo dòng rồi theo khoảng trắng; mỗi phần dài 1..gioi_han ký tự, không phần nào toàn khoảng trắng.
    gioi_han < 1: ném ValueError (mã cũ lặp vô hạn ở giới hạn 0)."""
    if not isinstance(gioi_han, int) or isinstance(gioi_han, bool) or gioi_han < 1:
        raise ValueError("gioi_han")
    chu = str(chu).strip()
    if len(chu) <= gioi_han:
        return [chu] if chu else []
    phan, cur = [], ""

    def day():
        nonlocal cur
        if cur.strip():
            phan.append(cur)
        cur = ""

    for dong in chu.split("\n"):
        while len(dong) > gioi_han:
            cat = dong.rfind(" ", 0, gioi_han + 1)
            cat = cat if cat > gioi_han // 2 else gioi_han
            day()
            cur, dong = dong[:cat].rstrip(), dong[cat:].lstrip()
            day()
        if len(cur) + len(dong) + (1 if cur else 0) > gioi_han:
            day()
        cur = f"{cur}\n{dong}" if cur else dong
    day()
    return phan


class Bridge:
    """Giao diện cầu. fetch_new trả danh sách dict tin (khoá như luong.Tin.dict)."""

    def start(self): ...
    def stop(self): ...
    def fetch_new(self):
        raise NotImplementedError

    def send(self, thread, chu, la_nhom, cli_msg_id, quote=None):
        """quote: {uid, msg_id, cli, gio, chu} của tin được trích (tuỳ chọn)."""
        raise NotImplementedError

    def send_tep(self, thread, duong, la_nhom, cli_msg_id):
        raise NotImplementedError

    # ---- đợt 4: cảm xúc, thu hồi, bình chọn (chỉ nhóm), hồ sơ thành viên. Thêm lỗi thì ném UnsafeSendError/SendUnconfirmed.
    def react(self, thread, msg_id, cli, la_nhom, icon):
        raise NotImplementedError

    def undo(self, thread, msg_id, cli, la_nhom):
        raise NotImplementedError

    def poll_create(self, thread, cau_hoi, lua_chon):
        """Trả poll_id (chuỗi)."""
        raise NotImplementedError

    def poll_get(self, poll_id):
        """Trả dict {question, closed, options: [{content, votes}]}."""
        raise NotImplementedError

    def poll_lock(self, poll_id):
        raise NotImplementedError

    def members(self, uids):
        """Trả [{id, displayName, zaloName, avatar}] của các uid (chỉ đọc)."""
        raise NotImplementedError

    # ---- đợt 6b: quản trị nhóm (qt), tìm số (ts), kết bạn (kb). Chỉ DieuHanh gọi, sau khi Tram đã kiểm quyền, admin, trần
    def group_add(self, thread, uids):
        raise NotImplementedError

    def group_remove(self, thread, uids):
        raise NotImplementedError

    def group_rename(self, thread, ten):
        raise NotImplementedError

    def note_create(self, thread, chu, ghim):
        """Trả topic_id (chuỗi) của ghi chú, hoặc None nếu Zalo không trả."""
        raise NotImplementedError

    def note_edit(self, thread, topic_id, chu, ghim):
        raise NotImplementedError

    def note_list(self, thread):
        """Trả [{topic_id, title, da_ghim}] (da_ghim: True/False/None nếu Zalo không báo)."""
        raise NotImplementedError

    def pin_conversation(self, thread, la_nhom, ghim):
        raise NotImplementedError

    def find_user(self, phone):
        """Trả {id, displayName, avatar} hoặc None nếu không có người dùng số này."""
        raise NotImplementedError

    def friend_request(self, uid, msg):
        raise NotImplementedError

    def health(self):
        return {"ket_noi": "song", "phien": "dang_nhap"}

    def get_bot_profile(self):
        return "", ""

    def list_groups(self):
        return []

    def wait(self, ms):
        time.sleep(ms / 1000.0)

    # ---- tình trạng (cầu thật ghi đè): ket_noi song|mat, phien dang_nhap|dang_xuat|doi_nick
    def ket_noi(self):
        return "song"

    def phien(self, uid_da_biet=""):
        return "dang_nhap"

    def alive(self):
        return True

    def reopen(self):
        return True

    def dua_len_truoc(self): ...

    def mo_quan_ly(self, cong, kho, nen=False, cu=""): ...

    def url_quan_ly(self):
        return ""


class FakeBridge(Bridge):
    def __init__(self, bot_uid="1000", clock=time.time):
        self.bot_uid, self.clock = bot_uid, clock
        self.doc = BoDoc(bot_uid)
        self.da_gui, self.nho_phien = [], {}
        self.groups, self.poll, self.thread_poll = [], {}, {}
        self.kn, self.ph, self.hong, self.mo_lai = "song", "dang_nhap", False, 0
        self.dui_lai, self.them = True, []  # dui_lai: Zalo dội lại tin vừa gửi (khung của nick bot) với đúng cli_msg_id

    def nap_khung(self, khung):
        """khung: danh sách {"chu"} hoặc {"byte_b64"} như ca hộp đen."""
        for k in khung:
            if "byte_b64" in k:
                try:
                    self.doc.xu_ly(base64.b64decode(k["byte_b64"], validate=False))
                except (binascii.Error, ValueError):
                    pass
            else:
                self.doc.xu_ly(k.get("chu"))

    def dat_phien(self, **thong_tin):
        """Thông tin phiên trình duyệt giả (cookie, imei): chỉ RAM, như bản thật."""
        self.nho_phien = dict(thong_tin)

    def fetch_new(self):
        ra, self.them = [t.day_du() for t in self.doc.lay_tin()] + self.them, []
        return ra

    def send(self, thread, chu, la_nhom, cli_msg_id, quote=None):
        if self.hong:
            raise UnsafeSendError("fake: hỏng")
        self.da_gui.append((str(thread), chu, bool(la_nhom), cli_msg_id) + (({"quote": quote["msg_id"]},) if quote else ()))
        self.msg_id_cuoi = f"g{cli_msg_id}"  # msg_id giả cho sổ gửi (khớp khung dội)
        if self.dui_lai:
            self.them.append(dict(thread=str(thread), msg_id=f"g{cli_msg_id}", cli_msg_id=str(cli_msg_id), uid=self.bot_uid, ten="",
                                  la_nick_bot=True, chu=chu, gio=int(self.clock() * 1000), loai="nhom" if la_nhom else "rieng"))
        return str(cli_msg_id)

    def send_tep(self, thread, duong, la_nhom, cli_msg_id):
        if self.hong:
            raise UnsafeSendError("fake: hỏng")
        self.da_gui.append((str(thread), "", bool(la_nhom), cli_msg_id, os.path.basename(duong)))
        self.msg_id_cuoi = f"g{cli_msg_id}"
        return str(cli_msg_id)

    def _hd(self, thread, la_nhom, hd, muc):
        if self.hong:
            raise UnsafeSendError("fake: hỏng")
        self.da_gui.append((str(thread), "", bool(la_nhom), None, {"hd": hd, "muc": str(muc)}))

    def react(self, thread, msg_id, cli, la_nhom, icon):
        self._hd(thread, la_nhom, "react", msg_id)

    def undo(self, thread, msg_id, cli, la_nhom):
        self._hd(thread, la_nhom, "undo", msg_id)

    def poll_create(self, thread, cau_hoi, lua_chon):
        pid = "p%d" % (len(self.poll) + 1)
        self.poll[pid] = {"question": cau_hoi, "closed": False, "options": [{"content": x, "votes": 0} for x in lua_chon]}
        self.thread_poll[pid] = str(thread)
        self._hd(thread, True, "poll_create", pid)
        return pid

    def poll_get(self, poll_id):
        return dict(self.poll[poll_id])

    def poll_lock(self, poll_id):
        self.poll[poll_id]["closed"] = True
        self._hd(self.thread_poll.get(poll_id, ""), True, "poll_lock", poll_id)

    def group_add(self, thread, uids):
        self._hd(thread, True, "group_add", ",".join(uids))

    def group_remove(self, thread, uids):
        self._hd(thread, True, "group_remove", ",".join(uids))

    def group_rename(self, thread, ten):
        self._hd(thread, True, "group_rename", ten)

    def note_create(self, thread, chu, ghim):
        self.so_note = getattr(self, "so_note", 0) + 1
        self._hd(thread, True, "note_create", "ghim" if ghim else "khong_ghim")
        return "n%d" % self.so_note

    def note_edit(self, thread, topic_id, chu, ghim):
        self._hd(thread, True, "note_edit", ("ghim " if ghim else "bo_ghim ") + str(topic_id))

    def note_list(self, thread):
        self._hd(thread, True, "note_list", "")
        return list(getattr(self, "ghi_chu", ()))

    def pin_conversation(self, thread, la_nhom, ghim):
        self._hd(thread, la_nhom, "pin_conversation", "1" if ghim else "0")

    def find_user(self, phone):
        self._hd("", False, "find_user", phone)
        return {"id": "u" + "".join(c for c in phone if c.isdigit()), "displayName": "Nguoi " + phone, "avatar": ""}

    def friend_request(self, uid, msg):
        self._hd("", False, "friend_request", uid)

    def members(self, uids):
        return [{"id": u, "displayName": "Ten " + u, "zaloName": "Z " + u, "avatar": "https://av/" + u} for u in uids]

    def health(self):
        return {"ket_noi": self.kn, "phien": self.ph}

    def get_bot_profile(self):
        return self.bot_uid, "Bot"

    def ket_noi(self):
        return self.kn

    def phien(self, uid_da_biet=""):
        return self.ph

    def reopen(self):
        self.mo_lai += 1
        self.kn = "song"
        return True

    def list_groups(self):
        return list(self.groups)

    def wait(self, ms):
        pass
