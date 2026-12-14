"""Phần riêng của Windows. Mọi lời gọi hệ thống đi qua đối tượng api (ctypes trên máy thật, lớp giả khi test trên mac)."""

import os
import subprocess
import sys
from pathlib import Path

TEN_CLAUDE = ("claude.cmd", "claude.exe", "claude")
DUONG_CHROME = r"Google\Chrome\Application\chrome.exe"
SO_DONG_TOAST = "[Windows.UI.Notifications.ToastNotificationManager]"


def _nguoi_dung():
    """Người dùng hiện tại cho icacls: *<SID> (không phụ thuộc tên có dấu, có cách). Không có ctypes Windows thì dùng tên trong môi trường.
    (Lỗi cũ: truyền nguyên chữ %USERNAME% không qua shell nên không được mở rộng, lệnh cấp quyền hỏng.)"""
    import os

    try:
        return "*" + kernel32().sid_hien_tai()
    except Exception:  # noqa: BLE001 - máy không phải Windows (test giả)
        return os.environ.get("USERNAME", "")


SID_HE_THONG, SID_QUAN_TRI = "S-1-5-18", "S-1-5-32-544"  # SYSTEM, Administrators: không gỡ trên Windows


def _user32():
    import ctypes

    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = ctypes.c_void_p
    u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    return u


def app_truoc(api=None):
    """Cửa sổ đang đứng trước (HWND). Không biết thì 0."""
    return (api or _user32()).GetForegroundWindow() or 0


def tra_focus(cu, api=None):
    """Trả cửa sổ trước đó lên trước sau khi bot mở Chrome ngầm. Thu nhỏ cửa sổ thường đã đủ; đây là lớp thứ hai.
    ponytail: không kiểm cửa sổ đang đứng trước có phải của bot; admin đổi app đúng trong một giây đó thì bị kéo về app cũ."""
    api = api or _user32()
    if cu and api.GetForegroundWindow() != cu:
        api.SetForegroundWindow(cu)


def han_che_quyen(p, thu_muc=False, chay=None):
    """ACL đúng 3 SID: người dùng hiện tại, SYSTEM, Administrators. /reset trước để bỏ mọi mục tường minh sẵn có (OWNER RIGHTS, Users...),
    rồi một lệnh vừa cấp vừa bỏ kế thừa (cấp hỏng thì không để thư mục mất hết quyền)."""
    chay = chay or subprocess.run
    quyen = ":(OI)(CI)F" if thu_muc else ":F"
    chay(["icacls", str(p), "/reset"], check=False, capture_output=True)
    cap = [_nguoi_dung() + quyen, "*" + SID_HE_THONG + quyen, "*" + SID_QUAN_TRI + quyen]
    r = chay(["icacls", str(p), "/grant:r", *cap, "/inheritance:r"], check=False, capture_output=True)
    return getattr(r, "returncode", 0) == 0


def tim_chrome(env, ton_tai):
    cac_goc = (env.get("PROGRAMFILES", r"C:\Program Files"), env.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
    for goc in cac_goc + (env.get("LOCALAPPDATA", ""),):
        p = goc + "\\" + DUONG_CHROME
        if goc and ton_tai(p):
            return p
    return None


def hien_thong_bao(tieu_de, chu, chay=None):
    chay = chay or subprocess.run
    ps = "$t=%s::GetTemplateContent(1);$t.GetElementsByTagName('text')[0].AppendChild($t.CreateTextNode('%s: %s'))|Out-Null;" % (
        SO_DONG_TOAST, tieu_de, chu.replace("'", ""))
    ps += "%s::CreateToastNotifier('%s').Show([Windows.UI.Notifications.ToastNotification]::new($t))" % (SO_DONG_TOAST, tieu_de)
    chay(["powershell", "-NoProfile", "-Command", ps], check=False, timeout=15, capture_output=True)
    return True


ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


class _Giu:
    def __init__(self, api):
        self.api = api

    def dung(self):
        self.api.SetThreadExecutionState(ES_CONTINUOUS)


def giu_thuc(api=None):
    api = api or kernel32()
    api.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    return _Giu(api)


# Số thứ tự hàm trong bảng hàm COM (shobjidl.h): IShellLinkW và IPersistFile.
SL_DOC_MUC_TIEU, SL_MO_TA, SL_THU_MUC, SL_CUA_SO, SL_HINH, SL_MUC_TIEU = 3, 7, 9, 15, 17, 20
PF_NAP, PF_LUU = 5, 6
LNK_CU = ("ZaloBot chạy bot", "ZaloBot mở trang quản lý", "ZaloBot tắt bot")  # ba lối tắt của bản trước


def tao_lnk(duong_lnk, muc_tieu, thu_muc_lam_viec, mo_ta="", hinh=None, com=None):
    """Tạo lối tắt .lnk bằng IShellLinkW (Unicode). WScript.Shell đổi tên và mô tả có dấu thành "?" theo trang mã ANSI nên Save hỏng.
    Cửa sổ thu nhỏ (7). Lỗi thì in lý do ra stderr và trả False."""
    try:
        if com is None:
            from zalobot.nen.win_api import lnk as com
        with com() as goi:
            goi("link", SL_MUC_TIEU, str(muc_tieu))
            goi("link", SL_THU_MUC, str(thu_muc_lam_viec))
            goi("link", SL_MO_TA, str(mo_ta))
            goi("link", SL_CUA_SO, 7)
            if hinh:
                goi("link", SL_HINH, str(hinh), 0)
            goi("tep", PF_LUU, str(duong_lnk), 1)
        return True
    except Exception as e:  # noqa: BLE001 - mọi lỗi COM đều phải hiện ra, không nuốt
        sys.stderr.write(f"Không tạo được {duong_lnk}: {type(e).__name__}: {e}\n")
        return False


def doc_muc_tieu_lnk(duong_lnk, com=None):
    """Đường mục tiêu của một .lnk; "" nếu không đọc được."""
    import ctypes

    try:
        if com is None:
            from zalobot.nen.win_api import lnk as com
        with com() as goi:
            goi("tep", PF_NAP, str(duong_lnk), 0)
            ra = ctypes.create_unicode_buffer(1024)
            goi("link", SL_DOC_MUC_TIEU, ra, 1024, None, 4)  # SLGP_RAWPATH
        return ra.value
    except Exception:  # noqa: BLE001
        return ""


def xoa_lnk_cu(noi, goc, com=None):
    """Xoá lối tắt tên cũ CHỈ khi nó trỏ vào chính thư mục cài này; không đọc được thì để nguyên."""
    goc_chuan = os.path.normcase(os.path.normpath(str(goc)))
    for ten in LNK_CU:
        f = Path(noi) / (ten + ".lnk")
        muc = f.is_file() and doc_muc_tieu_lnk(f, com)
        if muc and os.path.normcase(os.path.dirname(os.path.normpath(muc.replace("\\", os.sep)))) == goc_chuan:
            f.unlink()


def desktop(chay=None):
    """Thư mục Desktop thật của người dùng (đúng cả khi OneDrive chuyển chỗ)."""
    chay = chay or subprocess.run
    ps = "[Console]::OutputEncoding=[Text.Encoding]::UTF8;[Environment]::GetFolderPath('Desktop')"
    try:
        r = chay(["powershell", "-NoProfile", "-Command", ps], check=False, timeout=30, capture_output=True)
        duong = r.stdout.decode("utf-8-sig", "replace").strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        duong = ""
    if duong:
        return Path(duong)
    sys.stderr.write("Không hỏi được Windows thư mục Desktop: dùng %USERPROFILE%\\Desktop\n")
    return Path(os.environ.get("USERPROFILE") or Path.home()) / "Desktop"


def kernel32():
    """Lớp ctypes thật (một bản dùng chung): kernel32 + advapi32 có đặt kiểu đầy đủ."""
    global _API
    if _API is None:
        from zalobot.nen import win_api

        _API = win_api.Win32()
    return _API


_API = None
_JOB = {}  # pid -> job của tiến trình con (gán ngay khi mở, để cháu chắt sinh sau đều nằm trong job)
_CHINH = []  # job của chính bot: bot tắt (kể cả chết) thì Chrome, claude, MCP chết theo


def gan_cay(tien_trinh, api=None):
    """Gọi NGAY sau Popen: tiến trình con vào một job riêng, mọi tiến trình nó sinh sau đó cũng vào job."""
    api = api or kernel32()
    job = api.CreateJobObjectW(None, None)
    if not job or not api.AssignProcessToJobObject(job, int(tien_trinh._handle)):
        job and api.CloseHandle(job)
        return False
    _JOB[getattr(tien_trinh, "pid", id(tien_trinh))] = job
    return True


def gan_chinh_minh(api=None):
    """Đưa chính tiến trình bot vào một job KILL_ON_JOB_CLOSE (con cháu kế thừa). Gọi một lần khi bot khởi động."""
    api = api or kernel32()
    job = api.CreateJobObjectW(None, None)
    if not job or not api.AssignProcessToJobObject(job, api.GetCurrentProcess()):
        job and api.CloseHandle(job)
        return False
    _CHINH.append(job)  # giữ handle tới hết đời tiến trình
    return True


def dung_cay(tien_trinh, api=None, chay=None):
    """Giết cả cây con bằng hai đường: taskkill /T theo quan hệ cha con (khi cha còn sống), rồi TerminateJobObject. Một mình Job không đủ:
    máy Windows đo thật Python 3.13.14 có cháu nằm ngoài Job. Chưa gán job lúc mở thì gán bây giờ."""
    if chay is None and api is None:  # lớp giả thì không gọi taskkill thật
        chay = subprocess.run
    if chay and tien_trinh.poll() is None:  # Popen còn giữ handle nên pid chưa bị cấp cho tiến trình khác
        try:
            giet_ds([tien_trinh.pid], chay)
        except (OSError, subprocess.SubprocessError):
            pass
    api = api or kernel32()
    job = _JOB.pop(getattr(tien_trinh, "pid", id(tien_trinh)), None)
    if job is None:
        job = api.CreateJobObjectW(None, None)
        if not job or not api.AssignProcessToJobObject(job, int(tien_trinh._handle)):
            tien_trinh.kill()
            return False
    api.TerminateJobObject(job, 1)
    api.CloseHandle(job)
    return True


def khoa_tep(f):
    """Khoá độc quyền 1 byte không chờ; OSError nếu tiến trình khác đang giữ."""
    import msvcrt

    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)


CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP = 0x08000000, 0x00000200


def bat_nen(argv, cwd, env, log):
    """Tiến trình nền tách, không cửa sổ (tắt bằng run.py --tat hoặc ZaloBot-Tat.bat)."""
    return subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                            creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP, close_fds=True)


CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def bat_tach(argv, cwd, env, log):
    """Tiến trình đổi bản (đợt 20, R1): THOÁT Job KILL_ON_JOB_CLOSE của bot để còn sống sau khi bot tắt. Job của bot đặt
    JOB_OBJECT_LIMIT_BREAKAWAY_OK nên chỉ tiến trình sinh bằng cờ này mới thoát; Chrome, claude, MCP vẫn chết theo bot.
    Không thoát được (Job ngoài cấm) thì ném OSError để người gọi giữ nguyên bot, không tắt."""
    return subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                            creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB, close_fds=True)


def cay_pid(pid):
    return [pid]  # cả cây đã ở trong Job KILL_ON_JOB_CLOSE của bot: tắt bot là tắt cả cây


def giet_ds(ds, chay=None):
    chay = chay or subprocess.run
    for p in ds:
        chay(["taskkill", "/F", "/T", "/PID", str(int(p))], check=False, capture_output=True, timeout=15)
