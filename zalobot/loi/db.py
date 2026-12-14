"""SQLite của bot: tin, sổ tin bot gửi, nhóm/chat đã bật, kv. Mọi câu lệnh là chuỗi hằng, dữ liệu truyền qua tham số ?."""

import os
import sqlite3
import threading

LUOC_DO = """
CREATE TABLE IF NOT EXISTS kv(khoa TEXT PRIMARY KEY, gia_tri TEXT);
CREATE TABLE IF NOT EXISTS chats(thread TEXT PRIMARY KEY, loai TEXT, ten TEXT, da_bat INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tin(msg_id TEXT PRIMARY KEY, thread TEXT, uid TEXT, ten TEXT, chu TEXT, gio INTEGER, loai TEXT,
  tay INTEGER NOT NULL DEFAULT 0, cli TEXT NOT NULL DEFAULT '', lay_lai INTEGER NOT NULL DEFAULT 0, nhan_dien TEXT NOT NULL DEFAULT '',
  lien_ket TEXT NOT NULL DEFAULT '', media_path TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS ho_so(uid TEXT PRIMARY KEY, ten_hien_thi TEXT NOT NULL DEFAULT '', ten_zalo TEXT NOT NULL DEFAULT '',
  avatar TEXT NOT NULL DEFAULT '', cap_nhat INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tin_tho(msg_id TEXT PRIMARY KEY, thread TEXT, khung TEXT, luc INTEGER);
CREATE TABLE IF NOT EXISTS hen(id INTEGER PRIMARY KEY AUTOINCREMENT, thread TEXT, gio TEXT, lap TEXT, noi_dung TEXT, uid TEXT,
  ke REAL, truoc REAL, trang_thai TEXT NOT NULL DEFAULT 'cho', tao REAL);
CREATE TABLE IF NOT EXISTS hen_chay(hen_id INTEGER, gio_hen REAL, PRIMARY KEY(hen_id, gio_hen));
CREATE TABLE IF NOT EXISTS lenh_ngoai(id INTEGER PRIMARY KEY AUTOINCREMENT, luc REAL, loai TEXT, cong_cu TEXT, thread TEXT);
CREATE TABLE IF NOT EXISTS dem_bo(thread TEXT PRIMARY KEY, so INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS so_gui(id INTEGER PRIMARY KEY AUTOINCREMENT, thread TEXT, cli TEXT, chu_chuan TEXT, gio INTEGER,
  trang_thai TEXT, msg_id TEXT, lo TEXT NOT NULL DEFAULT '', nhan TEXT NOT NULL DEFAULT 'bot', chu_sha TEXT,
  quote_msg_id TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS su_kien(id INTEGER PRIMARY KEY AUTOINCREMENT, luc REAL, loai TEXT, chi_tiet TEXT);
CREATE TABLE IF NOT EXISTS lo(id INTEGER PRIMARY KEY AUTOINCREMENT, thread TEXT, trang_thai TEXT, ket_qua TEXT, msg_ids TEXT, tao REAL,
  chay REAL, xong REAL, quyen TEXT, bo_quyen TEXT, tu_choi TEXT, model TEXT, giay REAL, so_gui INTEGER NOT NULL DEFAULT 0,
  duration_ms INTEGER, duration_api_ms INTEGER, model_dung TEXT, da_xem INTEGER NOT NULL DEFAULT 0,
  goi_luc REAL, mcp_dau REAL, tin_cuoi_gio INTEGER, model_usage TEXT, luat TEXT);
CREATE TABLE IF NOT EXISTS thay_doi(id INTEGER PRIMARY KEY AUTOINCREMENT, gio REAL, nguon TEXT, noi TEXT, ten_noi TEXT, loai TEXT, mo_ta TEXT,
  truoc TEXT, sau TEXT, da_hoan_tac INTEGER NOT NULL DEFAULT 0, lo TEXT NOT NULL DEFAULT '', bao INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS tin_agent(id INTEGER PRIMARY KEY AUTOINCREMENT, ai TEXT, chu TEXT, gio REAL, loi INTEGER NOT NULL DEFAULT 0,
  lo TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_tin_thread ON tin(thread);
CREATE INDEX IF NOT EXISTS ix_so_gui_cli ON so_gui(cli);
CREATE INDEX IF NOT EXISTS ix_lo_trang_thai ON lo(trang_thai);
"""

COT_MOI = [("tin", "lien_ket TEXT NOT NULL DEFAULT ''"), ("tin", "media_path TEXT NOT NULL DEFAULT ''"),
           ("tin", "lay_lai INTEGER NOT NULL DEFAULT 0"), ("tin", "nhan_dien TEXT NOT NULL DEFAULT ''"),
           ("so_gui", "lo TEXT NOT NULL DEFAULT ''"), ("so_gui", "nhan TEXT NOT NULL DEFAULT 'bot'"), ("so_gui", "chu_sha TEXT"),
           ("so_gui", "quote_msg_id TEXT NOT NULL DEFAULT ''"),
           ("lo", "goi_luc REAL"), ("lo", "mcp_dau REAL"), ("lo", "tin_cuoi_gio INTEGER"), ("lo", "model_usage TEXT"), ("lo", "luat TEXT"),
           ("thay_doi", "xem_bao INTEGER NOT NULL DEFAULT 0")]


class DB:
    def __init__(self, duong):
        self.duong = str(duong)
        self.khoa = threading.RLock()
        moi = not os.path.exists(self.duong)
        self.c = sqlite3.connect(self.duong, check_same_thread=False)
        self.c.row_factory = sqlite3.Row
        if moi:
            os.chmod(self.duong, 0o600)
        with self.khoa:
            self.c.executescript(LUOC_DO)
            for bang, cot in COT_MOI:  # DB cũ (đợt 1) thiếu cột mới
                try:
                    self.c.execute(f"ALTER TABLE {bang} ADD COLUMN {cot}")
                except sqlite3.OperationalError:
                    pass
            self.c.commit()

    def dong(self):
        with self.khoa:
            self.c.close()

    def chay(self, sql, tham_so=()):
        with self.khoa:
            cur = self.c.execute(sql, tham_so)
            self.c.commit()
            return cur

    def hang(self, sql, tham_so=()):
        with self.khoa:
            return self.c.execute(sql, tham_so).fetchone()

    def cac_hang(self, sql, tham_so=()):
        with self.khoa:
            return self.c.execute(sql, tham_so).fetchall()

    # ---- kv
    def kv_lay(self, khoa, mac_dinh=""):
        r = self.hang("SELECT gia_tri FROM kv WHERE khoa=?", (khoa,))
        return r[0] if r else mac_dinh

    def kv_dat(self, khoa, gia_tri):
        self.chay("INSERT INTO kv(khoa, gia_tri) VALUES(?, ?) "
                  "ON CONFLICT(khoa) DO UPDATE SET gia_tri=excluded.gia_tri", (khoa, str(gia_tri)))

    # ---- phạm vi lưu và chat đã bật
    def pham_vi(self):
        v = self.kv_lay("pham_vi_luu", "da_bat")
        return v if v in ("da_bat", "moi_tin") else "da_bat"

    def dat_pham_vi(self, v):
        if v not in ("da_bat", "moi_tin"):
            raise ValueError("pham_vi")
        self.kv_dat("pham_vi_luu", v)

    def bat_chat(self, thread, bat=True, loai="", ten=""):
        self.chay(
            "INSERT INTO chats(thread, loai, ten, da_bat) VALUES(?, ?, ?, ?) "
            "ON CONFLICT(thread) DO UPDATE SET da_bat=excluded.da_bat", (str(thread), loai, ten, 1 if bat else 0))

    def da_bat(self):
        return {r[0] for r in self.cac_hang("SELECT thread FROM chats WHERE da_bat=1")}

    # ---- tin
    def luu_tin(self, t, tay=0):
        """True nếu là tin mới (msg_id chưa có). Tin trùng msg_id chỉ lưu một lần."""
        cur = self.chay(
            "INSERT OR IGNORE INTO tin(msg_id, thread, uid, ten, chu, gio, loai, tay, cli, lay_lai, nhan_dien, lien_ket) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (t["msg_id"], t["thread"], t["uid"], t.get("ten", ""), t["chu"], int(t["gio"]), t["loai"], int(tay),
             str(t.get("cli_msg_id") or ""), int(bool(t.get("lay_lai"))), str(t.get("nhan_dien") or ""), str(t.get("lien_ket") or "")))
        if cur.rowcount > 0 and t.get("khung"):  # bản gốc của tin (khung Zalo đã giải mã), giữ 30 ngày
            self.chay("INSERT OR IGNORE INTO tin_tho(msg_id, thread, khung, luc) VALUES(?, ?, ?, ?)",
                      (t["msg_id"], t["thread"], str(t["khung"]), int(t["gio"])))
        return cur.rowcount > 0

    def don_tin_tho(self, gio_ms, ngay=30):
        """Xoá bản gốc cũ hơn `ngay` ngày (theo giờ của tin)."""
        self.chay("DELETE FROM tin_tho WHERE luc < ?", (int(gio_ms) - ngay * 86400 * 1000,))

    def dat_ho_so(self, uid, luc, ten_hien_thi="", ten_zalo="", avatar=""):
        """Hồ sơ theo uid: chỉ ghi đè trường có giá trị (tin mới chỉ biết tên hiển thị)."""
        self.chay("INSERT INTO ho_so(uid, ten_hien_thi, ten_zalo, avatar, cap_nhat) VALUES(?, ?, ?, ?, ?) ON CONFLICT(uid) DO UPDATE SET "
                  "ten_hien_thi=COALESCE(NULLIF(excluded.ten_hien_thi, ''), ten_hien_thi), ten_zalo=COALESCE(NULLIF(excluded.ten_zalo, ''), ten_zalo), "
                  "avatar=COALESCE(NULLIF(excluded.avatar, ''), avatar), cap_nhat=excluded.cap_nhat",
                  (str(uid), str(ten_hien_thi or ""), str(ten_zalo or ""), str(avatar or ""), int(luc)))

    def dat_media(self, msg_id, duong):
        """Tệp nhận đã tải về: ghi media_path (đường tuyệt đối) vào tin."""
        self.chay("UPDATE tin SET media_path=? WHERE msg_id=?", (str(duong), str(msg_id)))

    def tang_dem(self, thread):
        self.chay("INSERT INTO dem_bo(thread, so) VALUES(?, 1) ON CONFLICT(thread) DO UPDATE SET so=so+1", (str(thread),))

    def msg_id_co_chu(self):
        return sorted(r[0] for r in self.cac_hang("SELECT msg_id FROM tin"))

    def dem_khong_luu(self):
        return {r[0]: r[1] for r in self.cac_hang("SELECT thread, so FROM dem_bo WHERE so>0 ORDER BY thread")}

    def tin_moi_nhat(self, thread):
        """Dòng tin mới nhất của thread (cho phép đo thăm dò; mã web không gọi hàm này)."""
        return self.hang("SELECT msg_id, cli, uid, gio, chu FROM tin WHERE thread=? ORDER BY gio DESC LIMIT 1", (str(thread),))

    def them_lo(self, thread, msg_ids, tao, chay, quyen, bo_quyen, model):
        """Ghi lô vừa chạy (injected); trả id lô. msg_ids, quyen, bo_quyen lưu dạng JSON."""
        import json

        return self.chay("INSERT INTO lo(thread, trang_thai, msg_ids, tao, chay, quyen, bo_quyen, model) "
                         "VALUES(?, 'injected', ?, ?, ?, ?, ?, ?)",
                         (str(thread), json.dumps(msg_ids), tao, chay, json.dumps(quyen), json.dumps(bo_quyen), model)).lastrowid

    def them_lo_huy(self, thread, msg_ids, tao, luc, ket_qua):
        """Lô pending bị huỷ trước khi chạy (tin tay, tắt phiên, Dừng, chờ quá 600 giây): ghi để Nhật ký thấy."""
        import json

        return self.chay("INSERT INTO lo(thread, trang_thai, ket_qua, msg_ids, tao, xong, quyen, bo_quyen, tu_choi) "
                         "VALUES(?, 'done', ?, ?, ?, ?, '[]', '{}', '[]')", (str(thread), ket_qua, json.dumps(msg_ids), tao, luc)).lastrowid

    def xong_lo(self, id_, ket_qua, xong, giay, tu_choi, so_gui=0, duration_ms=0, duration_api_ms=0, model_dung=None,
                goi_luc=None, mcp_dau=None, tin_cuoi_gio=None, model_usage=None):
        import json

        self.chay("UPDATE lo SET trang_thai='done', ket_qua=?, xong=?, giay=?, tu_choi=?, so_gui=?, duration_ms=?, "
                  "duration_api_ms=?, model_dung=?, goi_luc=?, mcp_dau=?, tin_cuoi_gio=?, model_usage=? WHERE id=?",
                  (ket_qua, xong, giay, json.dumps(tu_choi), so_gui, duration_ms, duration_api_ms, model_dung, goi_luc, mcp_dau,
                   tin_cuoi_gio, json.dumps(model_usage) if model_usage else None, id_))

    def ghi_su_kien(self, luc, loai, **chi_tiet):
        """Việc hệ thống cho Nhật ký (đổi admin, làm mới phiên...): thời điểm + loại + chi tiết đã che, KHÔNG có nội dung tin."""
        import json

        self.chay("INSERT INTO su_kien(luc, loai, chi_tiet) VALUES(?, ?, ?)", (luc, loai, json.dumps(chi_tiet, ensure_ascii=False)))

    def so_tin(self):
        return self.hang("SELECT COUNT(DISTINCT msg_id) FROM tin")[0]
