"""Sổ tin bot gửi: phân biệt tin của nick bot do bot gửi ("bot") với tin người gõ tay hoặc gửi từ điện thoại ("tay").
Khớp theo cli_msg_id, rồi msg_id, rồi (thread, chữ chuẩn hoá, trong 60 giây). Sổ nằm trong DB nên sống qua khởi động lại."""

import hashlib
import re
import threading
import time
import unicodedata

CUA_SO_MS = 60000
CAN_NHIEU = (1 << 53) - 1


def chuan_hoa(chu):
    """NFC, gộp mọi khoảng trắng thành một dấu cách, bỏ hai đầu, chữ thường."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(chu))).strip().lower()


class CapId:
    """Cấp cli_msg_id: số nguyên tăng ngặt, >= mili giây * 1000, không vượt 2^53 - 1. Ghi nhớ số lớn nhất để qua khởi động lại."""

    def __init__(self, lon_nhat_truoc=0, dong_ho=time.time):
        self.cuoi, self.dong_ho, self.khoa = int(lon_nhat_truoc), dong_ho, threading.Lock()

    def cap(self, ms=None):
        with self.khoa:
            ms = int(self.dong_ho() * 1000) if ms is None else int(ms)
            v = max(ms * 1000, self.cuoi + 1)
            if v > CAN_NHIEU:
                raise OverflowError("cli_msg_id")
            self.cuoi = v
            return v


def bam(chu):
    return hashlib.sha256(unicodedata.normalize("NFC", str(chu)).encode()).hexdigest()


class SoTin:
    def __init__(self, db):
        self.db = db

    def ghi_so(self, thread, cli, chu, gio, hien=None):
        """Ghi một dòng trạng thái 'cho' TRƯỚC khi gửi. hien: chữ Zalo sẽ hiện (bản băm giữ nguyên chữ hoa, khớp bảng tin)."""
        self.db.chay("INSERT INTO so_gui(thread, cli, chu_chuan, gio, trang_thai, chu_sha) VALUES(?, ?, ?, ?, 'cho', ?)",
                     (str(thread), str(cli), chuan_hoa(chu), int(gio), bam(chu if hien is None else hien)))

    def gui_xong(self, cli, trang_thai, msg_id=None):
        if trang_thai not in ("da_gui", "hong", "chua_ro"):
            raise ValueError("trang_thai")
        self.db.chay("UPDATE so_gui SET trang_thai=?, msg_id=COALESCE(?, msg_id) WHERE cli=?",
                     (trang_thai, None if msg_id is None else str(msg_id), str(cli)))

    def _dung_duoc(self, gio_tin):
        return [r for r in self.db.cac_hang("SELECT * FROM so_gui")
                if r["trang_thai"] in ("cho", "da_gui") or (r["trang_thai"] == "chua_ro" and 0 <= gio_tin - r["gio"] <= CUA_SO_MS)]

    def khop(self, thread, chu, cli, msg_id, gio):
        """-> 'bot' | 'tay'. Dòng không bị tiêu sau khi khớp."""
        dung = self._dung_duoc(gio)
        cli_s = None if cli is None else str(cli)
        if cli_s is not None and any(r["cli"] == cli_s for r in dung):
            return "bot"
        if msg_id is not None and any(r["msg_id"] is not None and r["msg_id"] == str(msg_id) for r in dung):
            return "bot"
        moi_cli = {r["cli"] for r in self.db.cac_hang("SELECT cli FROM so_gui")}
        if cli_s is None or cli_s not in moi_cli:
            cn = chuan_hoa(chu)
            if any(r["thread"] == str(thread) and r["chu_chuan"] == cn and 0 <= gio - r["gio"] <= CUA_SO_MS for r in dung):
                return "bot"
        return "tay"
