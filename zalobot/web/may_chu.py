"""Máy phục vụ web quản lý: chỉ 127.0.0.1, token một lần đổi lấy cookie zb không hết hạn theo giờ (chỉ lưu BẢN BĂM), POST cần Origin.
API không trả nội dung tin."""

import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from zalobot import __version__
from zalobot.loi import cap_nhat, doi_ban, luat, the_vai, tuy_bien
from zalobot.nen import chung

THU_MUC_TINH = Path(__file__).resolve().parent
TINH = {"/": ("index.html", "text/html; charset=utf-8"), "/style.css": ("style.css", "text/css; charset=utf-8"),
        "/app.js": ("app.js", "application/javascript; charset=utf-8"),
        "/vendor/xterm.js": ("vendor/xterm.js", "application/javascript; charset=utf-8"),
        "/vendor/addon-fit.js": ("vendor/addon-fit.js", "application/javascript; charset=utf-8"),
        "/vendor/xterm.css": ("vendor/xterm.css", "text/css; charset=utf-8")}
MAX_AGE = 315360000  # 10 năm: đăng nhập chỉ mất khi bấm Thoát
TOI_DA_THAN = 65536
SO_CHU = re.compile(r"[0-9]{1,12}")
TOKEN_HOP_LE = re.compile(r"[A-Za-z0-9_-]{20,64}")


def ban_tinh(thu_muc=None):
    """Dấu bản của trang (băm index.html + app.js + style.css đang được phục vụ: tệp tuỳ biến nếu có, không thì bản gốc)."""
    return hashlib.sha256(b"".join(tuy_bien.doc_tinh(thu_muc, THU_MUC_TINH, f) for f in ("index.html", "app.js", "style.css"))).hexdigest()[:12]


def bam(chu):
    return hashlib.sha256(chu.encode("utf-8")).hexdigest()


class KhoDangNhap:
    """Hai tệp trong thư mục dữ liệu: token chưa dùng và cookie còn hiệu lực, đều là danh sách BẢN BĂM."""

    def __init__(self, thu_muc):
        self.token, self.cookie = Path(thu_muc) / "web-token", Path(thu_muc) / "web-cookie"
        self.khoa, self.sse = threading.Lock(), {}

    def _doc(self, p):
        v = chung.doc_json(p, [])
        return v if isinstance(v, list) else []

    def them_token(self):
        t = secrets.token_urlsafe(24)
        with self.khoa:
            chung.ghi_json(self.token, (self._doc(self.token) + [bam(t)])[-20:])
        return t

    def doi_token(self, t):
        """Token đúng và còn -> tiêu nó, cấp cookie mới (trả cookie thô để gửi một lần). Sai -> None."""
        if not TOKEN_HOP_LE.fullmatch(t or ""):
            return None
        with self.khoa:
            ds = self._doc(self.token)
            h = bam(t)
            con = [x for x in ds if not hmac.compare_digest(x, h)]
            if len(con) == len(ds):
                return None
            chung.ghi_json(self.token, con)
            ck = secrets.token_urlsafe(24)
            chung.ghi_json(self.cookie, self._doc(self.cookie) + [bam(ck)])
            return ck

    def cookie_dung(self, ck):
        if not ck or not TOKEN_HOP_LE.fullmatch(ck):
            return False
        h = bam(ck)
        return any(hmac.compare_digest(x, h) for x in self._doc(self.cookie))

    def mo_sse(self, ck):
        with self.khoa:
            n = self.sse.get(ck, 0)
            if n >= 4:
                return False
            self.sse[ck] = n + 1
            return True

    def dong_sse(self, ck):
        with self.khoa:
            self.sse[ck] = max(0, self.sse.get(ck, 1) - 1)

    def bo_cookie(self, ck):
        with self.khoa:
            h = bam(ck)
            chung.ghi_json(self.cookie, [x for x in self._doc(self.cookie) if x != h])


def lay_cookie(header):
    for p in (header or "").split(";"):
        k, _, v = p.strip().partition("=")
        if k == "zb":
            return v
    return ""


def api_get(app, duong, q):
    """API đợt 2 (GET, không tác dụng phụ). Trả (mã, đối tượng)."""
    one = lambda k, mac="": (q.get(k) or [mac])[0]  # noqa: E731
    if duong == "/api/nhom":
        return 200, app.ds_nhom(one("q"), one("loc", "tat_ca"))
    if duong == "/api/admin":
        return 200, app.xem_admin()
    if duong == "/api/hen":
        return 200, app.ds_hen()
    if duong == "/api/agent":
        return 200, app.agent.xem()
    if duong == "/api/agent/lich-su":
        return 200, {"thay_doi": app.agent.lich_su()}
    if duong == "/api/luat":
        return 200, app.luat_xem()
    if duong == "/api/luat/tep":
        return app.luat_tep(one("duong"))
    if duong == "/api/luat/ban-doc":
        return app.luat_ban_doc(one("thread"))
    if duong == "/api/the-vai":  # 17-2: dữ liệu form "Thẻ vai của bot"
        return the_vai.xem(app, one("thread"))
    if duong == "/api/cap-nhat":  # đợt 20 W1: tiến độ cập nhật cho trang
        return 200, doi_ban.cua_app(app).xem()
    if duong == "/api/ban-moi":
        kb = cap_nhat.kiem_ban_dung_chung()
        return 200, {"ban_hien": kb.ban_hien, **kb.kiem()}
    if duong == "/api/nhat-ky":
        return 200, the_vai.gan_nhan_thu(app.db, app.nhat_ky(one("loc", "can_xem"), int(one("ngay", "14")) if one("ngay", "14") in ("1", "7", "14") else 14,
                                                            one("thread")))  # 17-2 ý 14: nhãn "thử" cho lô tin thử máy
    return 404, {"loi": "không có"}


def api_post(app, duong, b):
    m = re.fullmatch(r"/api/phien/([^/]+)/(mo|dong|vao|co)", duong)
    if m:
        return app.phien(unquote(m.group(1)), m.group(2), b)
    m = re.fullmatch(r"/api/nhom/([^/]+)/mo-thu-muc", duong)
    if m:
        return app.nhom_mo_thu_muc(unquote(m.group(1)))
    if duong.startswith("/api/nhom/"):
        return app.dat_nhom(unquote(duong[len("/api/nhom/"):]), b)
    if duong == "/api/agent/gui":
        return app.agent.gui(b)
    m = re.fullmatch(r"/api/agent/da-xem-bao/(\d{1,9})", duong)
    if m:
        return app.agent.da_xem_bao(m.group(1))
    m = re.fullmatch(r"/api/agent/hoan-tac/(\d{1,9})", duong)
    if m:
        ma, loi = app.agent.hoan_tac(m.group(1))
        return ma, {"loi": loi} if loi else {"ok": True}
    if duong == "/api/dung":
        return app.dung(b.get("dung"))
    if duong == "/api/luat/ghi":
        return app.luat_ghi(b)
    if duong == "/api/the-vai":  # 17-2: Lưu thẻ vai (qua luat_ghi: soát, Lịch sử, Hoàn tác)
        return the_vai.ghi(app, b)
    if duong == "/api/luat/the":
        return app.luat_tao_the(b)
    if duong == "/api/luat/hoan-tac":
        return app.luat_hoan_tac()
    if duong == "/api/luat/xuat-tep":
        return app.luat_xuat_tep()
    if duong == "/api/luat/mo-thu-muc":
        return app.luat_mo_thu_muc()
    if duong == "/api/model":
        return app.dat_model(b.get("model"))
    if duong == "/api/cap-nhat":  # đợt 20 W1: tải, kiểm, đổi bản; chạy nền, bấm lần hai khi đang chạy thì 409
        return doi_ban.cua_app(app).cap_nhat()
    if duong == "/api/quay-ve":  # đợt 20 W3: chỉ lùi 1 bước; không có bản trước thì 409
        return doi_ban.cua_app(app).quay_ve()
    if duong == "/api/tat-bot":  # đợt 20 W4: nút Tắt bot; 200 trước, rồi tiến trình tách chạy run.py --tat
        return doi_ban.tat_bot_tu_web(app)
    if duong == "/api/tro-ly-toan-quyen":  # 19-0: công tắc ở Cài đặt (chỉ tay)
        return app.dat_tro_ly_toan_quyen(b.get("bat"))
    if duong == "/api/admin/ma":
        return 200, app.sinh_ma()
    if duong == "/api/admin/xac-nhan":
        return app.xac_nhan(b)
    if duong == "/api/admin/tu-choi":
        return app.tu_choi(b)
    m = re.fullmatch(r"/api/hen/(h?\d{1,9})/xoa", duong)
    if m:
        return app.xoa_hen(m.group(1))
    m = re.fullmatch(r"/api/nhat-ky/(\d+)/da-xem", duong)
    if m:
        return app.da_xem(m.group(1))
    return 404, {"loi": "không có"}


def tao_may_chu(cong, thu_muc, db, trang_thai, app=None):
    """trang_thai: đối tượng có .lay(khoa, mac_dinh). Trả (ThreadingHTTPServer, KhoDangNhap); cổng 0 = tự chọn."""
    kho = KhoDangNhap(thu_muc)

    class XuLy(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def tra(self, ma, than=b"", loai="text/plain; charset=utf-8", them=()):
            if isinstance(than, str):
                than = than.encode("utf-8")
            self.send_response(ma)
            self.send_header("Content-Type", loai)
            self.send_header("Content-Length", str(len(than)))
            self.send_header("Connection", "close")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in them:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(than)
            self.close_connection = True

        def host_dung(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_address[1]}"

        def da_dang_nhap(self):
            return kho.cookie_dung(lay_cookie(self.headers.get("Cookie")))

        def trang_thai(self):
            return {"pham_vi_luu": db.pham_vi(), "ket_noi": trang_thai.lay("ket_noi", "song"),
                    "phien": trang_thai.lay("phien", "dang_nhap"), "ten_nick": trang_thai.lay("ten_nick", ""),
                    "tung_dang_nhap": bool(db.kv_lay("bot_uid")), "phien_ro": trang_thai.lay("phien_ro", "1") == "1",
                    "yeu_cau_mo_cua_so": db.kv_lay("yeu_cau_mo_cua_so", "") != "",
                    "khoang_sot": trang_thai.lay("khoang_sot", ""), "mo_lai": trang_thai.lay("mo_lai", ""),
                    "lay_lai_so": int(db.kv_lay("lay_lai_so", "0") or 0), "ban": ban_tinh(thu_muc), "phien_ban": __version__}

        def su_kien(self):
            """SSE: tối đa 4 kết nối mỗi cookie (thứ 5 trả 429); đẩy trạng thái mỗi 2 giây; không bao giờ có mã admin hay chữ tin."""
            ck = lay_cookie(self.headers.get("Cookie"))
            if not kho.cookie_dung(ck):
                return self.tra(401, "Cần đăng nhập")
            if not kho.mo_sse(ck):
                return self.tra(429, "Quá nhiều kết nối")
            try:
                self.send_response(200)
                for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-store"), ("Connection", "close")):
                    self.send_header(k, v)
                self.end_headers()
                while True:
                    d = json.dumps({**self.trang_thai(), **app.state()}, ensure_ascii=False)
                    self.wfile.write(f"event: state\ndata: {d}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(2)
            except OSError:
                pass
            finally:
                kho.dong_sse(ck)
                self.close_connection = True

        def phien_ra(self, thread):
            """SSE chiều ra của phiên: gửi byte mới (base64) theo vị trí, nối lại bằng Last-Event-ID (hoặc ?tu=) thì phát lại bộ đệm."""
            ck = lay_cookie(self.headers.get("Cookie"))
            if not kho.mo_sse(ck):
                return self.tra(429, "Quá nhiều kết nối")
            try:
                tu = self.headers.get("Last-Event-ID") or parse_qs(urlsplit(self.path).query).get("tu", ["0"])[0]
                tu = int(tu) if SO_CHU.fullmatch(tu or "") else 0
                self.send_response(200)
                for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-store"), ("Connection", "close")):
                    self.send_header(k, v)
                self.end_headers()
                while True:
                    r = app.phien_doc(thread, tu)
                    if r is None:
                        break
                    d, tu, dong = r
                    if d:
                        self.wfile.write(f"id: {tu}\nevent: ra\ndata: {base64.b64encode(d).decode()}\n\n".encode())
                    elif not dong:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    if dong:
                        break
                self.wfile.write(b"event: dong\ndata: {}\n\n")
                self.wfile.flush()
            except OSError:
                pass
            finally:
                kho.dong_sse(ck)
                self.close_connection = True

        def do_GET(self):
            if not self.host_dung():
                return self.tra(403, "Sai địa chỉ")
            u = urlsplit(self.path)
            if u.path == "/api/state":
                if not self.da_dang_nhap():
                    return self.tra(401, "Cần đăng nhập")
                return self.tra(200, json.dumps({**self.trang_thai(), **(app.state() if app else {})}), "application/json")
            m = re.fullmatch(r"/api/phien/([^/]+)/ra", u.path)
            if app and m:
                return self.phien_ra(unquote(m.group(1))) if self.da_dang_nhap() else self.tra(401, "Cần đăng nhập")
            if app and u.path == "/api/su-kien":
                return self.su_kien()
            if app and u.path == "/api/luat/xuat":
                if not self.da_dang_nhap():
                    return self.tra(401, "Cần đăng nhập")
                return self.tra(200, luat.xuat(app.thu_muc), "application/zip", [("Content-Disposition", 'attachment; filename="luat.zip"')])
            if app and u.path.startswith("/api/"):
                if not self.da_dang_nhap():
                    return self.tra(401, "Cần đăng nhập")
                ma, kq = api_get(app, u.path, parse_qs(u.query))
                return self.tra(ma, json.dumps(kq, ensure_ascii=False), "application/json")
            if u.path not in TINH:
                return self.tra(404, "Không có")
            them = []
            if u.path == "/":
                t = parse_qs(u.query).get("t", [""])[0]
                ck = kho.doi_token(t) if t else None
                if ck:
                    them = [("Set-Cookie", f"zb={ck}; Path=/; HttpOnly; SameSite=Strict; Max-Age={MAX_AGE}")]
                elif not self.da_dang_nhap():
                    return self.tra(401, "Cần link đăng nhập mới: chạy run.py --web-link")
            ten, loai = TINH[u.path]
            than = tuy_bien.doc_tinh(thu_muc, THU_MUC_TINH, ten)  # 19-2: <dữ liệu>/tuy-bien/web/<tệp> trước bản gốc
            if u.path == "/app.js":  # trang cũ còn mở sau khi đổi bản: app.js biết bản của mình, so với /api/state rồi tự tải lại
                than = f'const BAN = "{ban_tinh(thu_muc)}";\n'.encode() + than
            return self.tra(200, than, loai, them)

        def do_POST(self):
            if not self.host_dung():
                return self.tra(403, "Sai địa chỉ")
            if not self.da_dang_nhap():
                return self.tra(401, "Cần đăng nhập")
            if self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_address[1]}":
                return self.tra(403, "Sai nguồn")
            n = self.headers.get("Content-Length")
            if n is None or not SO_CHU.fullmatch(n):
                return self.tra(400, "Content-Length sai")
            if app and urlsplit(self.path).path == "/api/luat/nhap":  # thân là tệp .zip thô, không phải JSON
                if int(n) > luat.TOI_DA_TONG:
                    return self.tra(413, "Quá lớn")
                ma, kq = app.luat_nhap(self.rfile.read(int(n)))
                return self.tra(ma, json.dumps(kq, ensure_ascii=False), "application/json")
            if int(n) > TOI_DA_THAN:
                return self.tra(413, "Quá lớn")
            try:
                than = json.loads(self.rfile.read(int(n)) or b"{}")
            except ValueError:
                return self.tra(400, "JSON sai")
            if not isinstance(than, dict):
                return self.tra(400, "JSON sai")
            duong = urlsplit(self.path).path
            if duong == "/api/pham-vi-luu":
                try:
                    db.dat_pham_vi(than.get("pham_vi_luu"))
                except ValueError:
                    return self.tra(400, "pham_vi_luu sai")
            elif duong == "/api/mo-cua-so":
                db.kv_dat("yeu_cau_mo_cua_so", int(time.time()))
            elif duong == "/api/thoat":
                kho.bo_cookie(lay_cookie(self.headers.get("Cookie")))
            elif app and duong.startswith("/api/"):
                ma, kq = api_post(app, duong, than)
                return self.tra(ma, json.dumps(kq, ensure_ascii=False), "application/json")
            else:
                return self.tra(404, "Không có")
            return self.tra(200, "{}", "application/json")

    may = ThreadingHTTPServer(("127.0.0.1", cong), XuLy)
    may.daemon_threads = True
    return may, kho
