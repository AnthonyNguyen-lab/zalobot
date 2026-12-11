"""Phần dùng chung của hai máy (mac, Windows). Phần riêng từng máy ở mac.py và windows.py; mọi chỗ gọi hệ điều hành đi qua đây."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

from zalobot.nen import mac, windows

TEN_THU_MUC = "ZaloBot"
GIOI_HAN_DUONG = {"mac": 1024, "windows": 260}


def may(nen=None):
    """'mac' hoặc 'windows' (máy khác coi như mac: cùng kiểu Unix)."""
    nen = nen or sys.platform
    return "windows" if str(nen).startswith("win") else "mac"


def phan_rieng(nen=None):
    return windows if may(nen) == "windows" else mac


def thu_muc_du_lieu(env=None, nen=None, home=None):
    """ZALOBOT_DU_LIEU đè đường mặc định (bộ kiểm dùng). mac: ~/Library/Application Support/ZaloBot; Windows: %LOCALAPPDATA%\\ZaloBot."""
    env = os.environ if env is None else env
    if env.get("ZALOBOT_DU_LIEU"):
        return Path(env["ZALOBOT_DU_LIEU"])
    if may(nen) == "windows":
        goc = env.get("LOCALAPPDATA") or str(Path(home or Path.home()) / "AppData" / "Local")
        return Path(goc) / TEN_THU_MUC
    return Path(home or Path.home()) / "Library" / "Application Support" / TEN_THU_MUC


def tao_thu_muc(p, nen=None, chay=None):
    """Tạo thư mục (và cha thiếu) với quyền chỉ người dùng hiện tại: mac 700, Windows ACL."""
    p = Path(p)
    p.mkdir(parents=True, exist_ok=True)
    phan_rieng(nen).han_che_quyen(p, thu_muc=True, chay=chay)
    return p


LUI_GHI = (0.05, 0.05, 0.07, 0.07, 0.1, 0.1, 0.15, 0.2, 0.3, 0.4)  # tổng ~1,5 giây
ngu = time.sleep  # test thay để khỏi chờ thật


def thu_lai(viec):
    """Windows: tệp đích hoặc tệp tạm đang bị chương trình khác mở (PowerShell Get-Content, trình diệt virus) thì os.replace/unlink báo
    PermissionError [WinError 5] trong chốc lát. Thử lại có lùi; hết lần thì ném lỗi cũ."""
    for cho in LUI_GHI:
        try:
            return viec()
        except PermissionError:
            ngu(cho)
    return viec()


def ghi_bi_mat(duong, noi_dung, nen=None, chay=None):
    """Ghi tệp bí mật nguyên tử: tệp tạm RIÊNG mỗi lần ghi (quyền 600 ngay khi tạo) rồi đổi tên. noi_dung: str hoặc bytes."""
    duong = Path(duong)
    duong.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(noi_dung, str):
        noi_dung = noi_dung.encode("utf-8")
    fd, tam = tempfile.mkstemp(prefix=duong.name + ".", suffix=".tmp", dir=str(duong.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(noi_dung)
        phan_rieng(nen).han_che_quyen(Path(tam), thu_muc=False, chay=chay)
        thu_lai(lambda: os.replace(tam, duong))
    except BaseException:
        try:
            thu_lai(lambda: os.path.exists(tam) and os.unlink(tam))
        except OSError:
            pass  # tệp tạm mồ côi vô hại; lỗi gốc mới là thứ cần báo
        raise
    return duong


def ghi_json(duong, doi_tuong, **k):
    return ghi_bi_mat(duong, json.dumps(doi_tuong, ensure_ascii=False, sort_keys=True), **k)


def doc_json(duong, mac_dinh=None):
    try:
        return json.loads(Path(duong).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return mac_dinh


def duong_chrome(env=None, nen=None, ton_tai=os.path.exists):
    """ZALOBOT_CHROME nếu có; không thì đường mặc định của máy. Trả chuỗi hoặc None."""
    env = os.environ if env is None else env
    if env.get("ZALOBOT_CHROME"):
        return env["ZALOBOT_CHROME"]
    return phan_rieng(nen).tim_chrome(env, ton_tai)


def lenh_claude(nen=None, tim=None):
    """Đường tới claude trong PATH (Windows thử claude.cmd, claude.exe). None nếu không có."""
    import shutil

    tim = tim or shutil.which
    for ten in phan_rieng(nen).TEN_CLAUDE:
        p = tim(ten)
        if p:
            return p
    return None


def kiem_duong(duong, nen=None):
    """Đường có dấu, có dấu cách, dài: chỉ từ chối khi vượt giới hạn của máy (Windows 260 ký tự). Trả (ok, ly_do)."""
    s = unicodedata.normalize("NFC", str(duong))
    if "\0" in s:
        return False, "co_byte_0"
    gh = GIOI_HAN_DUONG[may(nen)]
    return (len(s) <= gh, "" if len(s) <= gh else f"dai_hon_{gh}")


def thong_bao(ma, chay=None, nen=None):
    """Báo ngoài băng. ma phải là chuỗi (khác thì bỏ qua, không lỗi); chữ lấy từ bảng hằng, không ghép nội dung tin."""
    if not isinstance(ma, str):
        return False
    chu = BAO.get(ma, BAO["mac_dinh"])
    try:
        return phan_rieng(nen).hien_thong_bao("ZaloBot", chu, chay)
    except Exception:  # noqa: BLE001 - báo ngoài băng không được làm sập bot
        return False


BAO = {
    "qr": "Quét mã QR Zalo trong cửa sổ Chrome của bot",
    "mat_ket_noi": "Bot mất kết nối Zalo, đang mở lại cửa sổ",
    "phien_hong": "Nick bot đã đăng xuất hoặc đổi nick, bot dừng gửi",
    "khong_bat_duoc": "Không bật được ZaloBot, xem bot.log trong thư mục dữ liệu",
    "mac_dinh": "ZaloBot cần chú ý, mở trang quản lý",
}


def env_utf8(env=None):
    """Môi trường cho tiến trình con: chữ UTF-8 trên cả hai máy."""
    e = dict(os.environ if env is None else env)
    e.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", LANG=e.get("LANG") or "en_US.UTF-8")
    return e


def lenh_python(env=None, nen=None):
    """(python, env) để sinh một tiến trình python con. Windows trong venv: Scripts\\python.exe chỉ là trình chuyển tiếp, sinh thêm
    python gốc và đặt nó vào một Job riêng cho cháu thoát ra (SILENT_BREAKAWAY). Sinh thẳng python gốc, báo nó thuộc venv nào
    bằng __PYVENV_LAUNCHER__ (cách multiprocessing của thư viện chuẩn làm). Nơi khác: sys.executable."""
    env = dict(os.environ if env is None else env)
    goc = getattr(sys, "_base_executable", None)
    if may(nen) == "windows" and goc and goc != sys.executable:
        env["__PYVENV_LAUNCHER__"] = sys.executable
        return goc, env
    return sys.executable, env


def app_truoc(nen=None):
    """App (mac: PID) hoặc cửa sổ (Windows: HWND) đang đứng trước. Không đọc được thì 0."""
    try:
        return phan_rieng(nen).app_truoc()
    except (OSError, AttributeError):
        return 0


def tra_focus(cu, nen=None):
    try:
        cu and phan_rieng(nen).tra_focus(cu)
    except (OSError, AttributeError):
        pass


def dua_app_len(chrome, nen=None):
    """Kích hoạt app Chrome CỦA BOT. Windows chưa có (chờ số đo): SetForegroundWindow từ tiến trình nền thường bị chặn."""
    try:
        phan_rieng(nen).dua_app_len(chrome)
    except (OSError, AttributeError):
        pass


def giu_may_thuc(nen=None, chay=None):
    """Chặn máy ngủ khi bot chạy: mac caffeinate -i, Windows SetThreadExecutionState. Trả một đối tượng có .dung()."""
    return phan_rieng(nen).giu_thuc(chay)


def dung_cay(tien_trinh, nen=None, api=None):
    """Dừng tiến trình con và cả cây con: mac killpg, Windows Job Object."""
    return phan_rieng(nen).dung_cay(tien_trinh, api)


def gan_cay(tien_trinh, nen=None, api=None):
    """Gọi ngay sau Popen. Windows: tiến trình con vào Job Object riêng (cháu chắt sinh sau cũng vào). mac: không cần (start_new_session)."""
    return phan_rieng(nen).gan_cay(tien_trinh, api) if may(nen) == "windows" else True


def gan_chinh_minh(nen=None, api=None):
    """Khi bot khởi động. Windows: cả bot vào Job KILL_ON_JOB_CLOSE, bot tắt thì Chrome/claude/MCP chết theo. mac: không cần."""
    return phan_rieng(nen).gan_chinh_minh(api) if may(nen) == "windows" else True


def giet_nhom(pid):
    """SIGKILL cả nhóm tiến trình của pid (chỉ mac/Linux; Windows chưa có đường này)."""
    mac.giet_nhom(pid)


def khoa_mot_ban(thu_muc, nen=None):
    """Khoá "chỉ một bot cho một thư mục dữ liệu". Trả tệp đang giữ khoá (giữ mở tới hết đời bot) hoặc None nếu bot khác đang giữ."""
    f = open(Path(thu_muc) / "bot.khoa", "a+b")
    try:
        phan_rieng(nen).khoa_tep(f)
    except OSError:
        f.close()
        return None
    return f


def dang_chay(thu_muc):
    """Có bot đang giữ khoá của thư mục dữ liệu này không."""
    if not (Path(thu_muc) / "bot.khoa").exists():
        return False
    f = khoa_mot_ban(thu_muc)
    if f:
        f.close()
    return f is None


def mo_thu_muc(p):
    """Mở thư mục bằng trình quản lý tệp của máy (nút trên web)."""
    if may() == "windows":
        os.startfile(str(p))  # noqa: S606
    else:
        subprocess.Popen(["/usr/bin/open", str(p)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mui_gio(now=None):
    """(độ lệch UTC giây, tên múi giờ) — luôn ghi cả hai vì tên có thể trùng giữa các máy."""
    t = time.localtime(now if now is not None else time.time())
    return t.tm_gmtoff or 0, t.tm_zone or "UTC"
