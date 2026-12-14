"""Đợt 20 (W1–W3): cập nhật ZaloBot từ GitHub Release. Phần chạy máy: tải, đối sha, giải zip, venv, pip, kiem-cai (W1); đổi bản và tự
khởi động lại (W2); quay về bản trước (W3). Các hàm thuần (đọc Release, sha, giải zip an toàn) nằm ở cap_nhat.py và được GỌI, không viết lại.

Bố cục: mỗi bản một thư mục cạnh nhau trong `cha`; `cha/zalobot-ban.json` ghi {hien_tai, truoc, lan_cuoi}. Không đụng thư mục dữ liệu."""

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from zalobot.loi import cap_nhat
from zalobot.loi.cap_nhat import LoiCapNhat
from zalobot.nen import chung

TEN_TRANG_THAI = "zalobot-ban.json"
TEN_LOG = "zalobot-doi-ban.log"
TOI_DA_ZIP = 50 * 1024 * 1024
TOI_DA_SHA = 1024
TOI_DA_CHUYEN_HUONG = 5
GIAY_TAI = 30
GIAY_PIP = 600
GIAY_KIEM_CAI = 600
GIAY_CHO_BO_CU = 60
GIAY_BAT_BAN_MOI = 180
GH_TAI = "ZALOBOT_GH_TAI"  # bộ kiểm: thay https://github.com/ khi TẢI (việc soát url_hop_le vẫn làm trên URL gốc)
KHUC = 1 << 16


def cha_cai():
    """Thư mục cha của thư mục cài đang chạy (cha của thư mục chứa run.py)."""
    return Path(__file__).resolve().parents[2].parent


def thu_muc_cai():
    return Path(__file__).resolve().parents[2]


def py_cua(thu_muc):
    """python trong .venv của một thư mục cài."""
    return Path(thu_muc) / ".venv" / ("Scripts/python.exe" if chung.may() == "windows" else "bin/python")


def _gio():
    return time.strftime("%Y-%m-%d %H:%M:%S")


# ---------- trạng thái ----------

def doc_trang_thai(cha):
    d = chung.doc_json(Path(cha) / TEN_TRANG_THAI, {}) or {}
    return {"hien_tai": d.get("hien_tai"), "truoc": d.get("truoc"), "lan_cuoi": d.get("lan_cuoi")}


def ghi_trang_thai(cha, d):
    """ghi_json (ghi tạm rồi replace). Thư mục cha không ghi được thì LoiCapNhat, không đổi bản."""
    try:
        if not Path(cha).is_dir():  # ghi_json tự tạo thư mục thiếu: ở đây thư mục cha phải có sẵn
            raise FileNotFoundError(str(cha))
        chung.ghi_json(Path(cha) / TEN_TRANG_THAI, {"hien_tai": d.get("hien_tai"), "truoc": d.get("truoc"), "lan_cuoi": d.get("lan_cuoi")})
    except OSError as e:
        raise LoiCapNhat("thư mục cha của bản cài không ghi được: %s, cài lại ở thư mục ghi được" % type(e).__name__) from None


def _ghi_lan_cuoi(cha, ban, ket_qua, loi=""):
    """Ghi lan_cuoi, giữ hien_tai/truoc. Lỗi ghi thì thôi (không che lỗi gốc)."""
    try:
        d = doc_trang_thai(cha)
        d["lan_cuoi"] = {"ban": ban, "ket_qua": ket_qua, "loi": loi, "gio": _gio()}
        ghi_trang_thai(cha, d)
    except LoiCapNhat:
        pass


def ghi_log(cha, chu):
    try:
        with open(Path(cha) / TEN_LOG, "a", encoding="utf-8") as f:
            f.write("%s [%d] %s\n" % (_gio(), os.getpid(), chu))
    except OSError:
        pass


# ---------- tải ----------

class _KhongChuyenHuong(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # tự xử lý chuyển hướng để soát host từng lần
        return None


def _mo_mac_dinh(req, timeout=GIAY_TAI):
    return urllib.request.build_opener(_KhongChuyenHuong).open(req, timeout=timeout)


def _doi_dich(url):
    """ZALOBOT_GH_TAI (bộ kiểm): https://github.com/... -> <giá trị>/...; host tải khác của GitHub -> <giá trị>/@<host>/..."""
    goc = os.environ.get(GH_TAI)
    if not goc:
        return url
    goc = goc.rstrip("/") + "/"
    if url.startswith("https://github.com/"):
        return goc + url[len("https://github.com/"):]
    u = urllib.parse.urlsplit(url)
    return goc + "@" + (u.hostname or "") + u.path + ("?" + u.query if u.query else "")


def tai(url, dich, toi_da, mo=None):
    """Tải https tới tệp `dich`. Chỉ https; chuyển hướng tự xử lý tối đa 5 lần, mỗi lần soát host_tai_hop_le; đếm byte, vượt `toi_da` thì dừng
    và xoá tệp dở; timeout 30 giây. Trả số byte."""
    mo = mo or _mo_mac_dinh
    dich = Path(dich)
    hien = url
    for _ in range(TOI_DA_CHUYEN_HUONG + 1):
        if not cap_nhat.host_tai_hop_le(hien):
            raise LoiCapNhat("địa chỉ tải không hợp lệ (chỉ https tới GitHub)")
        req = urllib.request.Request(_doi_dich(hien), headers={"User-Agent": "ZaloBot-capnhat"})
        try:
            r = mo(req, timeout=GIAY_TAI)
        except urllib.error.HTTPError as e:
            r = e
            if e.code not in (301, 302, 303, 307, 308):
                raise LoiCapNhat("tải lỗi HTTP %s" % e.code) from None
        except (OSError, ValueError) as e:
            raise LoiCapNhat("không tải được: %s" % type(e).__name__) from None
        ma = getattr(r, "status", None) or getattr(r, "code", None) or 200
        if ma in (301, 302, 303, 307, 308):
            dau = r.headers.get("Location")
            getattr(r, "close", lambda: None)()
            if not dau:
                raise LoiCapNhat("chuyển hướng thiếu địa chỉ")
            hien = urllib.parse.urljoin(hien, dau)
            continue
        if ma != 200:
            raise LoiCapNhat("tải lỗi HTTP %s" % ma)
        try:
            dai = int(r.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            dai = 0
        if dai > toi_da:
            r.close()
            raise LoiCapNhat("tệp tải quá lớn")
        n = 0
        try:
            with open(dich, "wb") as f:
                while True:
                    k = r.read(KHUC)
                    if not k:
                        break
                    n += len(k)
                    if n > toi_da:
                        raise LoiCapNhat("tệp tải quá lớn")
                    f.write(k)
        except LoiCapNhat:
            dich.unlink(missing_ok=True)
            raise
        except OSError as e:
            dich.unlink(missing_ok=True)
            raise LoiCapNhat("không tải được: %s" % type(e).__name__) from None
        finally:
            r.close()
        return n
    raise LoiCapNhat("chuyển hướng quá %d lần" % TOI_DA_CHUYEN_HUONG)


def lay_release(mo=None):
    """GET releases/latest (chỉ đọc, không token) -> kết quả doc_release, hoặc ném LoiCapNhat."""
    from zalobot import __version__

    mo = mo or urllib.request.urlopen
    url = cap_nhat._api_goc() + "/repos/" + cap_nhat.REPO + "/releases/latest"
    req = urllib.request.Request(url, headers={"User-Agent": "ZaloBot/" + __version__, "Accept": "application/vnd.github+json"})
    try:
        with mo(req, timeout=10) as r:
            than = r.read(cap_nhat.TOI_DA_JSON + 1)
        if len(than) > cap_nhat.TOI_DA_JSON:
            raise ValueError("qua lon")
        ra = cap_nhat.doc_release(json.loads(than.decode("utf-8")))
    except (OSError, ValueError) as e:
        raise LoiCapNhat("không đọc được Release: %s" % type(e).__name__) from None
    if ra is None:
        raise LoiCapNhat("Release không đúng dạng")
    return ra


# ---------- W1: chuẩn bị bản mới ----------

def _lenh(chay, argv, timeout, cwd=None):
    """Chạy một lệnh con, trả (mã, chữ cuối). Hết giờ/không chạy được là mã -1."""
    try:
        r = chay(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd, env=chung.env_utf8())
    except subprocess.TimeoutExpired:
        return -1, "quá thời gian"
    except OSError as e:
        return -1, type(e).__name__
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def _don_hong(cha, moi):
    """Dời thư mục mới thành ZaloBot-<ban>-hong-<giờ>, chỉ giữ cái mới nhất."""
    if moi.exists():
        dich = moi.with_name(moi.name + "-hong-" + time.strftime("%Y%m%d-%H%M%S"))
        try:
            os.replace(moi, dich)
        except OSError:
            shutil.rmtree(moi, ignore_errors=True)
            dich = None
        for x in Path(cha).glob("ZaloBot-*-hong-*"):
            if x != dich and x.is_dir():
                shutil.rmtree(x, ignore_errors=True)


def _doi_cho_co_thu_lai(nguon, dich, so_lan=4, cho=time.sleep):
    """Dời thư mục, thử lại vài lần (Windows: tiến trình vừa thoát còn giữ tay nắm trong chốc lát). Hết lần thì LoiCapNhat, không đổi gì."""
    for i in range(so_lan):
        try:
            os.replace(nguon, dich)
            return
        except OSError as e:
            if i == so_lan - 1:
                raise LoiCapNhat("không dời được thư mục %s (đang bị chương trình khác giữ): %s" % (Path(nguon).name, type(e).__name__)) from None
            cho(1.0)


def chuan_bi(thong_tin, cha, python_goc, chay=subprocess.run, bao=lambda buoc: None, mo=None):
    """thong_tin: kết quả cap_nhat.doc_release. Trả đường thư mục bản mới (đã giải, có .venv, kiem-cai PASS). Trượt: xoá tệp tải, dời thư
    mục mới thành -hong, ghi lan_cuoi trượt, ném LoiCapNhat. KHÔNG đổi gì ở bản đang chạy."""
    cha = Path(cha)
    ban = (thong_tin or {}).get("ban")
    moi = cha / ("ZaloBot-" + str(ban))
    tam = None
    cu_dang_giu = None
    tao_moi = False  # chỉ dời thư mục `moi` thành -hong khi CHÍNH lần này đã tạo nó (không bao giờ đụng bản trước đang giữ để quay về)
    try:
        if not ban or not thong_tin.get("zip") or not thong_tin.get("sha"):
            raise LoiCapNhat("Release thiếu tệp zip hoặc tệp sha256 hợp lệ")
        try:
            tam = cha / (".zalobot-tai-" + secrets.token_hex(4))
            tam.mkdir()
        except OSError as e:
            tam = None
            raise LoiCapNhat("thư mục cha của bản cài không ghi được: %s, cài lại ở thư mục ghi được" % type(e).__name__) from None
        d = doc_trang_thai(cha)
        if moi.exists():
            if d.get("truoc") == moi.name and (moi / "run.py").exists():  # bản đã từng cài, nay là "bản trước": làm lại từ đầu, giữ chỗ cũ tới khi xong
                aside = cha / (".zalobot-cu-" + secrets.token_hex(4))
                _doi_cho_co_thu_lai(moi, aside)  # không dời được thì LoiCapNhat và bản trước còn nguyên
                cu_dang_giu = aside
            else:
                raise LoiCapNhat("thư mục %s đã có, xoá hoặc dời đi rồi thử lại" % moi.name)
        ten_zip = thong_tin["ten_zip"]
        bao("tải sha256")
        f_sha = tam / (ten_zip + ".sha256")
        tai(thong_tin["sha"], f_sha, TOI_DA_SHA, mo)
        bao("tải zip")
        f_zip = tam / ten_zip
        tai(thong_tin["zip"], f_zip, TOI_DA_ZIP, mo)
        bao("đối sha256")
        mong = cap_nhat.doc_sha(f_sha.read_bytes(), ten_zip)
        cap_nhat.doi_sha(f_zip, mong)
        bao("giải zip")
        tao_moi = True
        cap_nhat.giai_zip_an_toan(f_zip, moi, ban)
        bao("tạo môi trường python")
        ma, ra = _lenh(chay, [str(python_goc), "-m", "venv", str(moi / ".venv")], GIAY_PIP)
        if ma != 0:
            raise LoiCapNhat("tạo venv trượt: " + ra[-200:])
        bao("cài thư viện")
        py = py_cua(moi)
        ma, ra = _lenh(chay, [str(py), "-m", "pip", "install", "-r", "requirements.lock"], GIAY_PIP, cwd=str(moi))
        if ma != 0:
            raise LoiCapNhat("pip không cài được: " + ra[-200:])
        bao("kiểm cài đặt")
        ma, ra = _lenh(chay, [str(py), str(moi / "run.py"), "--kiem-cai", "tat-ca"], GIAY_KIEM_CAI, cwd=str(moi))
        trot = [x for x in ra.splitlines() if x.startswith("TRUOT")]
        if ma != 0 or trot:
            raise LoiCapNhat("kiem-cai trượt: " + ("; ".join(trot) or "mã %s" % ma)[:200])
    except (LoiCapNhat, OSError) as e:
        loi = str(e) if isinstance(e, LoiCapNhat) else "lỗi hệ thống: " + type(e).__name__
        if tam is not None:
            shutil.rmtree(tam, ignore_errors=True)
        tao_moi and _don_hong(cha, moi)
        if cu_dang_giu is not None and not moi.exists():
            try:
                os.replace(cu_dang_giu, moi)  # trả bản trước về chỗ cũ
            except OSError:
                ghi_log(cha, "KHÔNG trả được bản trước về %s, nó nằm ở %s" % (moi.name, cu_dang_giu.name))
        _ghi_lan_cuoi(cha, ban, "truot", loi)
        raise LoiCapNhat(loi) from None
    shutil.rmtree(tam, ignore_errors=True)
    if cu_dang_giu is not None:
        shutil.rmtree(cu_dang_giu, ignore_errors=True)  # bản mới đã đạt kiem-cai: bản trước cùng số bản bị thay bằng bản mới
    return moi


# ---------- điều phối cho web ----------

class CapNhat:
    """Một việc cập nhật/quay về tại một thời điểm, chạy luồng nền. `chuyen(chieu, moi)` là bước W2/W3 (sinh tiến trình đổi bản, tắt bot)."""

    def __init__(self, cha=None, python_goc=None, chuyen=None, lay=None, chay=subprocess.run, mo=None):
        self.cha = Path(cha) if cha else None
        self.python_goc = python_goc
        self.chuyen = chuyen
        self.lay = lay or lay_release
        self.chay, self.mo = chay, mo
        self._khoa = threading.Lock()
        self.dang_chay, self.buoc, self.loi = False, "", ""
        self.luong = None

    def _cha(self):
        return self.cha or cha_cai()

    def xem(self):
        d = doc_trang_thai(self._cha())
        return {"dang_chay": self.dang_chay, "buoc": self.buoc, "loi": self.loi, "hien_tai": d["hien_tai"], "truoc": d["truoc"],
                "lan_cuoi": d["lan_cuoi"]}

    def _bat_dau(self, viec):
        with self._khoa:
            if self.dang_chay:
                return 409, {"loi": "đang có một việc cập nhật chạy"}
            self.dang_chay, self.buoc, self.loi = True, "bắt đầu", ""
        self.luong = threading.Thread(target=self._chay, args=(viec,), daemon=True)
        self.luong.start()
        return 200, {"ok": True}

    def _chay(self, viec):
        try:
            viec()
        except LoiCapNhat as e:
            self.loi = str(e)
        except Exception as e:  # noqa: BLE001 - luồng nền không được chết im
            self.loi = "lỗi không mong đợi: " + type(e).__name__
            ghi_log(self._cha(), "loi " + repr(e)[:300])
        finally:
            self.dang_chay = False

    def cap_nhat(self):
        """POST /api/cap-nhat: chuẩn bị bản mới rồi đổi bản."""
        return self._bat_dau(self._viec_cap_nhat)

    def _viec_cap_nhat(self):
        from zalobot import __version__

        cha = self._cha()
        self.buoc = "đọc Release"
        tt = self.lay()
        if not cap_nhat.moi_hon(tt["ban"], __version__):
            raise LoiCapNhat("đang là bản mới nhất (%s)" % __version__)
        moi = chuan_bi(tt, cha, self.python_goc or getattr(sys, "_base_executable", sys.executable), self.chay,
                       lambda b: setattr(self, "buoc", b), self.mo)
        self.buoc = "đổi bản và khởi động lại"
        (self.chuyen or _chua_co_chuyen)("len", moi, tt["ban"])

    def quay_ve(self):
        """POST /api/quay-ve (W3): `truoc` có và còn run.py thì đổi bản theo chiều ngược; không có thì 409."""
        cha = self._cha()
        t = doc_trang_thai(cha)["truoc"]
        d = _ban_hop_le(cha, t)
        if d is None:
            return 409, {"loi": "không có bản trước để quay về"}
        if "--doi-ban" not in (d / "run.py").read_text(encoding="utf-8", errors="replace"):
            return 409, {"loi": "bản trước chưa biết cách đổi bản, quay về bằng tay"}
        return self._bat_dau(lambda: self._viec_quay_ve(d))

    def _viec_quay_ve(self, d):
        self.buoc = "quay về bản trước"
        (self.chuyen or _chua_co_chuyen)("ve", d, doc_ban_cua(d))


def _chua_co_chuyen(chieu, moi, ban):
    raise LoiCapNhat("chưa hỗ trợ đổi bản")


def cua_app(app):
    """Một CapNhat cho mỗi app (bot), tạo khi cần. Web và test lấy qua đây."""
    if getattr(app, "_cap_nhat", None) is None:
        app._cap_nhat = CapNhat(chuyen=lambda chieu, moi, ban: chuyen_ban(app, chieu, moi, ban))
    return app._cap_nhat


# ---------- W2: đổi bản và tự khởi động lại ----------

MAU_VER = re.compile(r"__version__\s*=\s*[\x27\x22]([^\x27\x22]+)[\x27\x22]")


def doc_ban_cua(thu_muc):
    """__version__ của một thư mục cài (đọc chữ, không import). Không đọc được thì chuỗi rỗng."""
    try:
        m = MAU_VER.search((Path(thu_muc) / "zalobot" / "__init__.py").read_text(encoding="utf-8"))
    except OSError:
        return ""
    return m.group(1) if m else ""


def pid_song(pid):
    """Tiến trình `pid` còn chạy không. Windows: OpenProcess + WaitForSingleObject (không dùng thư viện ngoài)."""
    pid = int(pid)
    if pid <= 0:
        return False
    if chung.may() == "windows":
        import ctypes
        from ctypes import wintypes as w

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
        k.WaitForSingleObject.restype, k.WaitForSingleObject.argtypes = w.DWORD, [w.HANDLE, w.DWORD]
        k.CloseHandle.argtypes = [w.HANDLE]
        h = k.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not h:
            return ctypes.get_last_error() == 5  # từ chối quyền = còn sống; không có tiến trình = đã thoát
        try:
            return k.WaitForSingleObject(h, 0) == 258  # WAIT_TIMEOUT
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def sinh_tach(cha, argv, cwd, mo_ta):
    """Hàm sinh DÙNG CHUNG (đổi bản và tắt bot): tiến trình THOÁT Job KILL_ON_JOB_CLOSE của bot (R1), không cửa sổ, đầu ra vào nhật ký đổi bản.
    Trả Popen. Không sinh được thì LoiCapNhat và bot giữ nguyên (người gọi chưa tắt bot)."""
    try:
        fd = os.open(Path(cha) / TEN_LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    except OSError as e:
        raise LoiCapNhat("không ghi được nhật ký đổi bản: %s" % type(e).__name__) from None
    try:
        p = chung.phan_rieng().bat_tach(argv, str(cwd), chung.env_utf8(), fd)
    except OSError as e:
        raise LoiCapNhat("không tách được tiến trình khỏi bot (%s), bot giữ nguyên" % type(e).__name__) from None
    finally:
        os.close(fd)
    ghi_log(cha, "bot pid %d sinh tiến trình pid %d (%s)" % (os.getpid(), p.pid, mo_ta))
    return p


def sinh_doi_ban(cha, cu, moi, chieu):
    """Bot cũ sinh tiến trình đổi bản bằng python của thư mục `moi`."""
    argv = [str(py_cua(moi)), str(Path(moi) / "run.py"), "--doi-ban", str(os.getpid()), str(cu), str(moi), chieu]
    return sinh_tach(cha, argv, moi, "đổi bản %s -> %s, chiều %s" % (Path(cu).name, Path(moi).name, chieu))


def tat_bot_tu_web(app, sinh=None, cho=0.3):
    """W4: POST /api/tat-bot. Đang cập nhật/quay về thì 409. Ngược lại trả 200 TRƯỚC (hẹn giờ ngắn để phản hồi kịp ra), rồi sinh
    `python run.py --tat` TÁCH khỏi Job: đi đúng đường --tat (báo tự dọn, quá 7 giây cưỡng bức, dọn con sót). Không đặt cờ tắt từ luồng web."""
    if cua_app(app).dang_chay:
        return 409, {"loi": "đang cập nhật, chờ xong rồi tắt"}
    cha, cai = cha_cai(), thu_muc_cai()

    def lam():
        try:
            (sinh or sinh_tach)(cha, [str(py_cua(cai)), str(Path(cai) / "run.py"), "--tat"], cai, "tắt bot theo nút Tắt")
        except LoiCapNhat as e:
            ghi_log(cha, "nút Tắt: không sinh được --tat: %s" % e)

    t = threading.Timer(cho, lam)
    t.daemon = True
    t.start()
    return 200, {"ok": True}


def chuyen_ban(app, chieu, moi, ban, sinh=None):
    """Chạy trong bot cũ: sinh tiến trình đổi bản, rồi báo bot tự tắt như --tat. Sinh xong mà chết ngay thì giữ bot."""
    cha, cu = cha_cai(), thu_muc_cai()
    p = (sinh or sinh_doi_ban)(cha, cu, moi, chieu)
    time.sleep(1.5)  # chết ngay (python mới hỏng, thiếu run.py...) thì đừng tắt bot
    if p.poll() is not None:
        ghi_log(cha, "tiến trình đổi bản thoát ngay, mã %s: bot giữ nguyên" % p.poll())
        raise LoiCapNhat("tiến trình đổi bản thoát ngay (mã %s), bot giữ nguyên" % p.poll())
    dung = getattr(app, "dung_bot", None)
    if not dung:
        raise LoiCapNhat("bot chưa có đường tự tắt")
    dung()


def _ban_hop_le(cha, ten):
    """Tên thư mục bản (chỉ tên, không đường) nằm ngay trong cha, có run.py và zalobot/__init__.py."""
    if not ten or ten != Path(ten).name or ten in (".", ".."):
        return None
    d = Path(cha) / ten
    if d.is_dir() and (d / "run.py").is_file() and (d / "zalobot" / "__init__.py").is_file():
        return d
    return None


def xoa_ban_truoc_cu(cha, ten, giu):
    """Giữ 1 bản cũ: xoá bản `truoc` của lần trước, chỉ khi nằm trong cha, đủ run.py + zalobot/__init__.py, không thuộc `giu`. Lỗi chỉ ghi log."""
    d = _ban_hop_le(cha, ten)
    if d is None or ten in giu:
        return False
    try:
        shutil.rmtree(d)
    except OSError as e:
        ghi_log(cha, "không xoá được bản cũ %s: %s" % (ten, type(e).__name__))
        return False
    ghi_log(cha, "đã xoá bản cũ hơn %s" % ten)
    return True


def chay_doi_ban(pid_cu, cu, moi, chieu, chay=subprocess.run, cho=time.sleep, gio=time.time):
    """run.py --doi-ban <pid cũ> <thư mục cũ> <thư mục mới> <len|ve>. Trả 0 (đạt) hoặc 1 (trượt, đã bật lại bản cũ)."""
    cu, moi = Path(cu).resolve(), Path(moi).resolve()
    cha = cu.parent
    ban = doc_ban_cua(moi)
    log = lambda chu: ghi_log(cha, chu)  # noqa: E731
    log("bắt đầu đổi bản (%s): %s -> %s, chờ pid %s" % (chieu, cu.name, moi.name, pid_cu))
    if chieu not in ("len", "ve") or moi.parent != cha or not (moi / "run.py").is_file():
        log("tham số không hợp lệ")
        return 1
    du_lieu = chung.thu_muc_du_lieu()
    han = gio() + GIAY_CHO_BO_CU
    while pid_song(pid_cu) or chung.dang_chay(du_lieu):
        if gio() > han:
            log("bản cũ chưa tắt sau %d giây: không đổi gì" % GIAY_CHO_BO_CU)
            _ghi_lan_cuoi(cha, ban, "truot", "bản cũ chưa tắt sau %d giây" % GIAY_CHO_BO_CU)
            return 1
        cho(0.3)
    log("bản cũ đã tắt, khoá một-bản đã nhả; bật bản mới")
    ma, ra = _lenh(chay, [str(py_cua(moi)), str(moi / "run.py"), "--bat-nen"], GIAY_BAT_BAN_MOI, cwd=str(moi))
    song = ma == 0 and chung.dang_chay(du_lieu)
    if song:
        ml, rl = _lenh(chay, [str(py_cua(moi)), str(moi / "run.py"), "--tao-loi-tat"], 120, cwd=str(moi))
        log("--tao-loi-tat mã %s %s" % (ml, rl[-120:] if ml else ""))
        d = doc_trang_thai(cha)
        truoc_cu = d.get("truoc")
        try:
            ghi_trang_thai(cha, {"hien_tai": moi.name, "truoc": cu.name, "lan_cuoi": {"ban": ban, "ket_qua": "dat", "loi": "", "gio": _gio()}})
        except LoiCapNhat as e:
            log("không ghi được trạng thái: %s" % e)
        if chieu == "len":
            xoa_ban_truoc_cu(cha, truoc_cu, giu=(moi.name, cu.name))
        log("ĐẠT: bản mới %s chạy" % ban)
        return 0
    log("bản mới không bật được (mã %s): %s" % (ma, ra[-200:]))
    _lenh(chay, [str(py_cua(moi)), str(moi / "run.py"), "--tat"], 60, cwd=str(moi))  # bản mới bật dở thì dọn trước khi bật lại bản cũ
    mc, rc = _lenh(chay, [str(py_cua(cu)), str(cu / "run.py"), "--bat-nen"], GIAY_BAT_BAN_MOI, cwd=str(cu))
    log("bật lại bản cũ %s: mã %s" % (cu.name, mc))
    _ghi_lan_cuoi(cha, ban, "truot", "bản mới không bật được" + ("" if mc == 0 else "; bản cũ cũng chưa bật lại được, mở lối tắt"))
    return 1
