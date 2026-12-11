"""Hai máy trong mã (Đ1-14): mỗi hàng bảng Mac và Windows có ít nhất một test."""

import os
import stat
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import pytest

from tests.helpers import GiaDong, tam
from zalobot.nen import chung, mac, windows


def test_d1_14_thu_muc_du_lieu_dung_duong_hai_may_va_bien_moi_truong_de():
    assert chung.thu_muc_du_lieu({}, "darwin", home="/Users/ten") == Path("/Users/ten/Library/Application Support/ZaloBot")
    w = chung.thu_muc_du_lieu({"LOCALAPPDATA": "C:\\Users\\ten\\AppData\\Local"}, "win32")
    assert str(w).endswith("ZaloBot") and "AppData" in str(w)
    assert chung.thu_muc_du_lieu({"ZALOBOT_DU_LIEU": "/tmp/x"}, "win32") == Path("/tmp/x")


@pytest.mark.skipif(sys.platform == "win32", reason="chmod 700/600: Windows dùng ACL (icacls), kiểm ở ca windows_goi_icacls")
def test_d1_14_tep_bi_mat_quyen_600_thu_muc_700_va_ghi_nguyen_tu():
    d = chung.tao_thu_muc(tam() / "a" / "b")
    assert stat.S_IMODE(d.stat().st_mode) == 0o700
    f = chung.ghi_bi_mat(d / "x.json", "một")
    chung.ghi_bi_mat(f, "hai")
    assert f.read_text() == "hai" and stat.S_IMODE(f.stat().st_mode) == 0o600
    assert [p.name for p in d.iterdir()] == ["x.json"]  # không để lại tệp tạm


def test_d1_14_tep_bi_mat_windows_goi_icacls_chi_nguoi_dung():
    g = GiaDong()
    windows.han_che_quyen(tam(), thu_muc=True, chay=g)
    reset, cap = g.goi[0], g.goi[1]
    assert reset[0] == cap[0] == "icacls" and reset[-1] == "/reset" and "/inheritance:r" in cap and sum("(OI)(CI)F" in x for x in cap) == 3
    assert "*S-1-5-18:(OI)(CI)F" in cap and "*S-1-5-32-544:(OI)(CI)F" in cap
    assert not any("%" in x for x in cap)  # không còn chữ %USERNAME% chưa mở rộng
    assert cap.index("/grant:r") < cap.index("/inheritance:r")


def test_d1_14_duong_chrome_mac_windows_va_bien_ZALOBOT_CHROME():
    assert chung.duong_chrome({}, "darwin", lambda p: True) == mac.CHROME
    assert chung.duong_chrome({}, "darwin", lambda p: False) is None
    assert chung.duong_chrome({"ZALOBOT_CHROME": "/x/chrome"}, "win32") == "/x/chrome"
    win = chung.duong_chrome({"PROGRAMFILES": "C:\\PF"}, "win32", lambda p: p.startswith("C:\\PF"))
    assert win.endswith("chrome.exe") and win.startswith("C:\\PF")


def test_d1_14_lenh_claude_windows_thu_cmd_roi_exe():
    thay = {"claude.exe": "C:\\c\\claude.exe"}
    assert chung.lenh_claude("win32", lambda t: thay.get(t)) == "C:\\c\\claude.exe"
    assert chung.lenh_claude("darwin", lambda t: "/bin/claude" if t == "claude" else None) == "/bin/claude"
    assert chung.lenh_claude("darwin", lambda t: None) is None


def test_d1_14_duong_co_dau_co_cach_dai_200_ky_tu_ba_dang():
    for d in ("/Users/ten Việt Á/ZaloBot thử", "/tmp/co dau cach/" + "a" * 200, unicodedata.normalize("NFD", "/tmp/Việt")):
        assert chung.kiem_duong(d, "darwin") == (True, "")
    p = tam() / ("Nguyễn Văn " + "d" * 200)
    if sys.platform != "win32":
        chung.tao_thu_muc(p)
        assert p.is_dir()
    else:  # Windows: MAX_PATH 260. Đường tổng dài hơn thì máy báo lỗi rõ (kiem_duong, dòng dai_hon_260 ở CAI-DAT mục 5), không tạo âm thầm
        assert chung.kiem_duong(str(p)) == (False, "dai_hon_260")
        p = tam() / ("Nguyễn Văn " + "d" * 100)
        assert len(str(p)) <= 260
        chung.tao_thu_muc(p)
        assert p.is_dir()
    assert chung.kiem_duong("C:\\" + "a" * 300, "win32")[0] is False


def test_d1_14_thong_bao_mac_osascript_windows_powershell_ma_la_bo_qua():
    g = GiaDong()
    assert chung.thong_bao("qr", g, "darwin") and g.goi[0][0] == "osascript"
    assert chung.thong_bao("qr", g, "win32") and g.goi[1][0] == "powershell"
    assert chung.thong_bao(12345, g, "darwin") is False and chung.thong_bao(None, g) is False and len(g.goi) == 2


def test_d1_14_chu_tien_trinh_con_la_utf8_tren_hai_may():
    e = chung.env_utf8({"LANG": ""})
    assert e["PYTHONIOENCODING"] == "utf-8" and e["PYTHONUTF8"] == "1" and e["LANG"]
    r = subprocess.run([sys.executable, "-c", "print('Việt')"], capture_output=True, env=e)
    assert r.stdout.decode("utf-8").strip() == "Việt"


def test_d1_14_giu_may_thuc_caffeinate_va_set_thread_execution_state():
    class P:
        def poll(self):
            return None

        def terminate(self):
            self.xong = True

    p = P()
    g = chung.giu_may_thuc("darwin", lambda lenh: (setattr(p, "lenh", lenh), p)[1])
    assert p.lenh == ["caffeinate", "-i"]
    g.dung()
    assert p.xong

    class Api:
        def __init__(self):
            self.goi = []

        def SetThreadExecutionState(self, v):
            self.goi.append(v)

    api = Api()
    chung.giu_may_thuc("win32", api).dung() if False else windows.giu_thuc(api).dung()
    assert api.goi[0] & windows.ES_SYSTEM_REQUIRED and api.goi[-1] == windows.ES_CONTINUOUS


def test_d1_14_dung_cay_mac_killpg_va_windows_job_object():
    if sys.platform != "win32":  # killpg chỉ có trên mac/Linux
        p = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(60)"], start_new_session=True)
        assert chung.dung_cay(p, "darwin") and p.poll() is not None

    class Api:
        def __init__(self):
            self.goi = []

        def CreateJobObjectW(self, *a):
            self.goi.append("tao")
            return 7

        def AssignProcessToJobObject(self, j, h):
            self.goi.append("gan")
            return True

        def TerminateJobObject(self, j, m):
            self.goi.append("giet")

        def CloseHandle(self, h):
            self.goi.append("dong")

    class Q:
        _handle = 5

    api = Api()
    assert chung.dung_cay(Q(), "win32", api) and api.goi == ["tao", "gan", "giet", "dong"]


def test_d1_14_ten_nguoi_dung_co_dau_trong_duong_du_lieu():
    d = chung.thu_muc_du_lieu({}, "darwin", home="/Users/ten Thị Ánh")
    assert "Thị Ánh" in str(d)
    t = tam() / "Nguyễn Thị Ánh"
    f = chung.ghi_json(t / "du-lieu" / "a.json", {"ten": "Ánh"})
    assert chung.doc_json(f) == {"ten": "Ánh"}


def test_d1_14_mui_gio_ghi_ca_do_lech_utc_va_ten():
    lech, ten = chung.mui_gio(time.time())
    assert isinstance(lech, int) and isinstance(ten, str) and ten
    assert chung.mui_gio(0)[0] == time.localtime(0).tm_gmtoff


def test_d1_14_may_nhan_dien_windows_con_lai_la_mac():
    assert chung.may("win32") == "windows" and chung.may("darwin") == "mac" and chung.may("linux") == "mac"


def test_d1_14_ghi_bi_mat_loi_giua_chung_khong_de_tep_tam():
    d = tam()
    try:
        chung.ghi_bi_mat(d / "x", 123)  # kiểu sai
    except Exception:  # noqa: BLE001
        pass
    assert not [p for p in os.listdir(d) if p.endswith(".tmp")]


@pytest.mark.skipif(sys.platform == "win32", reason="/bin/sh, SIGTERM, killpg: POSIX")
def test_d2_t10_dung_cay_tien_trinh_lo_tin_hieu_term_van_bi_giet_het_cay():
    import subprocess

    p = subprocess.Popen(["/bin/sh", "-c", "trap '' TERM; sleep 60 & wait"], start_new_session=True)
    time.sleep(0.3)
    assert chung.dung_cay(p, "darwin")
    assert p.wait(5) in (-9, -15)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows không có SIGTERM mềm; tắt cứng đã phủ bởi Job Object (test_windows_that)")
def test_d2_t10_hai_sigterm_cach_50ms_khong_cat_khoi_don_dep(tmp_path):
    """Tiến trình con run.chay_bot() thật (Chrome giả, giữ máy thức giả) nhận 2 SIGTERM cách 50 ms: dọn xong 3/3."""
    import os
    import signal
    import subprocess
    import sys
    import time
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    for lan in range(3):
        d = tmp_path / f"l{lan}"
        (d / "dl").mkdir(parents=True)
        env = {**os.environ, "GIA_REPO": str(repo), "GIA_DAU": str(d), "ZALOBOT_DU_LIEU": str(d / "dl"), "ZALOBOT_CONG": "0"}
        p = subprocess.Popen([sys.executable, str(Path(__file__).with_name("gia_chay_bot.py"))], env=env, stdout=subprocess.DEVNULL,
                             stderr=open(d / "err", "w"), cwd=str(d))
        han = time.time() + 20
        while time.time() < han and not (d / "chrome-chay").exists():
            time.sleep(0.05)
        time.sleep(1.0)  # vào vòng chạy, hàm xử lý tín hiệu đã cài
        p.send_signal(signal.SIGTERM)
        time.sleep(0.05)
        p.send_signal(signal.SIGTERM)
        p.wait(timeout=20)
        assert (d / "chrome-dung").exists() and (d / "giu-dung").exists(), (lan, (d / "err").read_text()[-600:])
        assert Path((d / "mo-coi").read_text()) == d / "dl" / "nhom", lan  # dọn tiến trình claude mồ côi của lần trước ngay lúc khởi động
        assert "da_tat: 1" in (d / "dl" / "STATUS").read_text(), lan
