"""Phần riêng của mac: quyền tệp, đường Chrome, thông báo, giữ máy thức, dừng cây tiến trình."""

import ctypes
import os
import re
import signal
import subprocess

TEN_CLAUDE = ("claude",)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def app_truoc(chay=None):
    """PID của app đang đứng trước (lsappinfo, không cần cấp quyền). Không biết thì 0."""
    chay = chay or subprocess.run
    try:
        asn = chay(["lsappinfo", "front"], capture_output=True, text=True, timeout=5).stdout.strip()
        ra = chay(["lsappinfo", "info", "-only", "pid", asn], capture_output=True, text=True, timeout=5).stdout
        return int(re.search(r'pid"?\s*=\s*(\d+)', ra).group(1))
    except (OSError, subprocess.SubprocessError, AttributeError):
        return 0


def _kich_hoat(pid):
    """Đưa app ĐANG CHẠY có đúng PID này lên trước (NSRunningApplication). Không mở app nào; PID đã chết thì không làm gì."""
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
    objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p

    def gui(doi_tuong, ten, kieu_ra, kieu_vao, gia_tri):
        ham = ctypes.CFUNCTYPE(kieu_ra, ctypes.c_void_p, ctypes.c_void_p, kieu_vao)(("objc_msgSend", objc))
        return ham(doi_tuong, objc.sel_registerName(ten), gia_tri)

    app = gui(objc.objc_getClass(b"NSRunningApplication"), b"runningApplicationWithProcessIdentifier:", ctypes.c_void_p, ctypes.c_int, pid)
    app and gui(app, b"activateWithOptions:", ctypes.c_bool, ctypes.c_ulong, 2)  # NSApplicationActivateIgnoringOtherApps


def tra_focus(cu, truoc=None, cay=None, kich=None):
    """Bot vừa mở Chrome ngầm: nếu app đang đứng trước là tiến trình CỦA BOT thì trả lại cho app `cu`. Admin đã sang app khác thì thôi."""
    moi = (truoc or app_truoc)()
    if cu and moi != cu and moi in (cay or cay_pid)(os.getpid()):
        (kich or _kich_hoat)(cu)


def _duong_pid(pid):
    buf = ctypes.create_string_buffer(4096)
    n = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidpath(pid, buf, len(buf))
    return os.fsdecode(buf.raw[:max(0, n)])


def dua_app_len(chrome, cay=None, duong=None, kich=None):
    """Kích hoạt Chrome do bot mở: chỉ tìm trong cây tiến trình của bot nên không thể chạm Chrome cá nhân của admin."""
    for p in (cay or cay_pid)(os.getpid())[1:]:
        if os.path.basename((duong or _duong_pid)(p)) == os.path.basename(chrome):
            (kich or _kich_hoat)(p)


def han_che_quyen(p, thu_muc=False, chay=None):
    os.chmod(p, 0o700 if thu_muc else 0o600)


def tim_chrome(env, ton_tai):
    return CHROME if ton_tai(CHROME) else None


def hien_thong_bao(tieu_de, chu, chay=None):
    chay = chay or subprocess.run
    kich_ban = 'display notification "%s" with title "%s"' % (chu.replace('"', "'"), tieu_de)
    chay(["osascript", "-e", kich_ban], check=False, timeout=10, capture_output=True)
    return True


class _Giu:
    def __init__(self, p):
        self.p = p

    def dung(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()


def giu_thuc(chay=None):
    chay = chay or subprocess.Popen
    return _Giu(chay(["caffeinate", "-i"]))


def giet_nhom(pid):
    """SIGKILL cả nhóm tiến trình của pid (pid là trưởng nhóm: mở bằng start_new_session=True)."""
    os.killpg(pid, signal.SIGKILL)


def dung_cay(tien_trinh, api=None):
    """Tiến trình con phải mở bằng start_new_session=True: nó là trưởng nhóm, killpg dừng cả cây."""
    killpg = (api or os).killpg
    try:
        killpg(tien_trinh.pid, signal.SIGTERM)
    except ProcessLookupError:
        return False
    try:
        tien_trinh.wait(timeout=5)
    except subprocess.TimeoutExpired:
        killpg(tien_trinh.pid, signal.SIGKILL)
    return True


def khoa_tep(f):
    """Khoá độc quyền không chờ; OSError nếu tiến trình khác đang giữ. Tiến trình giữ chết thì khoá tự nhả."""
    import fcntl

    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def bat_nen(argv, cwd, env, log):
    """Tiến trình nền tách phiên (setsid): app hay terminal thoát thì bot vẫn chạy."""
    return subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, close_fds=True)


def bat_tach(argv, cwd, env, log):
    """Tiến trình đổi bản (đợt 20): phiên riêng, bot tắt thì vẫn sống (cùng cách với bat_nen)."""
    return subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, close_fds=True)


def cay_pid(pid):
    """[pid, con, cháu...] đọc qua libproc (không gọi ps: hộp cát cấm)."""
    import ctypes

    try:
        lp = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    except OSError:
        return [pid]
    liet = lp.proc_listchildpids  # trả SỐ pid đã ghi vào bộ đệm, không phải số byte
    liet.argtypes, liet.restype = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int], ctypes.c_int
    ra, cho = [pid], [pid]
    while cho:
        buf = (ctypes.c_int * 4096)()
        for c in buf[:max(0, liet(cho.pop(), buf, ctypes.sizeof(buf)))]:
            if c > 0 and c not in ra:
                ra.append(c)
                cho.append(c)
    return ra


def giet_ds(ds):
    """SIGKILL từng tiến trình; tiến trình nào làm trưởng nhóm thì killpg cả nhóm (bắt cả cháu đã đổi cha)."""
    for p in ds:
        if p <= 1 or p == os.getpid():
            continue
        for lam in (lambda: os.getpgid(p) == p and p != os.getpgrp() and os.killpg(p, signal.SIGKILL), lambda: os.kill(p, signal.SIGKILL)):
            try:
                lam()
            except OSError:
                pass


APP = (("ZaloBot", "ZaloBot", "local.zalobot.app", "--mo-zalo", "zalobot.icns"),
       ("Zalo Quản lý", "ZaloQuanLy", "local.zalobot.quanly", "--mo-web", "quan-ly.icns"))


def tao_app(thu_muc_apps, goc, env):
    """Hai app tạo tại chỗ (không ký, không quarantine): Info.plist + hình + một script gọi run.py của thư mục cài.
    App mở từ Finder chỉ có PATH tối thiểu nên chép PATH lúc tạo (để thấy lệnh claude). Chạy lại thì ghi đè chính nó. Trả [đường app]."""
    import plistlib
    import shlex
    import shutil
    from pathlib import Path

    goc, ra = Path(goc), []
    for ten, lenh_chay, ma, co, hinh in APP:
        app = Path(thu_muc_apps) / (ten + ".app")
        trong = app / "Contents"
        (trong / "MacOS").mkdir(parents=True, exist_ok=True)
        thong_tin = {"CFBundleName": ten, "CFBundleDisplayName": ten, "CFBundleIdentifier": ma, "CFBundleExecutable": lenh_chay,
                     "CFBundlePackageType": "APPL", "CFBundleVersion": "1", "CFBundleShortVersionString": "1.0", "LSUIElement": True}
        if (goc / "bieu-tuong" / hinh).is_file():
            (trong / "Resources").mkdir(exist_ok=True)
            shutil.copyfile(goc / "bieu-tuong" / hinh, trong / "Resources" / hinh)
            thong_tin["CFBundleIconFile"] = hinh
        (trong / "Info.plist").write_bytes(plistlib.dumps(thong_tin))
        dong = ["#!/bin/sh", "export LANG=en_US.UTF-8 PYTHONUTF8=1"]
        dong += ["export %s=%s" % (k, shlex.quote(env[k])) for k in ("PATH", "ZALOBOT_DU_LIEU", "ZALOBOT_CONG", "ZALOBOT_CHROME") if env.get(k)]
        dong += ["cd %s || exit 1" % shlex.quote(str(goc)),
                 "exec %s %s %s" % (shlex.quote(str(goc / ".venv" / "bin" / "python")), shlex.quote(str(goc / "run.py")), co)]
        chay = trong / "MacOS" / lenh_chay
        chay.write_text("\n".join(dong) + "\n", encoding="utf-8")
        os.chmod(chay, 0o755)
        os.utime(app)  # Finder nạp lại hình khi tạo đè
        ra.append(app)
    return ra
