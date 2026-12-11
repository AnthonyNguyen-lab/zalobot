"""8-2 trên mac: phần Windows chạy với lớp giả (đúng hàm, đúng thứ tự). Bản chạy thật nằm ở test_windows_that.py."""

import contextlib
import ctypes
import json
import struct
import threading

import pytest

from zalobot.nen import chung, kenh, windows

THE = "t" * 32


def khung(dl, the=THE):
    b = json.dumps({"the": the, **dl}).encode()
    return struct.pack(">I", len(b)) + b


class Ong:
    """Pipe giả: kết nối lần lượt, mỗi kết nối có sẵn byte client gửi; ghi lại byte server trả."""

    def __init__(self, ds):
        self.ds, self.ra, self.ngat, self.cur, self.dong = list(ds), [], 0, b"", 0

    def ConnectNamedPipe(self, h):
        if not self.ds:
            return False
        self.cur = self.ds.pop(0)
        return True

    def ReadFile(self, h, n):
        r, self.cur = self.cur[:n], self.cur[n:]
        return r

    def WriteFile(self, h, d):
        self.ra.append(d)
        return True

    def DisconnectNamedPipe(self, h):
        self.ngat += 1

    def CloseHandle(self, h):
        self.dong += 1


def chay(ds, xu=lambda dl: {"ok": dl}):
    api, dung = Ong(ds), threading.Event()
    t = threading.Thread(target=kenh.phuc_vu_pipe, args=(api, 5, THE, xu, dung), daemon=True)
    t.start()
    t.join(0.3)
    dung.set()
    t.join(2)
    return api


def test_8_2_pipe_phuc_vu_the_dung_tra_loi_the_sai_pickle_va_qua_1mb_bi_tu_choi():
    import pickle

    api = chay([khung({"x": 1}), khung({"x": 1}, "sai" * 11), pickle.dumps({"the": THE}), struct.pack(">I", (1 << 20) + 1) + b"x"])
    tra = [json.loads(b) for b in api.ra]
    assert tra == [{"ok": {"x": 1}}, {"loi": "tu_choi"}, {"loi": "tu_choi"}, {"loi": "tu_choi"}]
    assert api.ngat == 4 and api.dong == 1  # mỗi kết nối được ngắt; thoát vòng thì đóng pipe


def test_8_2_pipe_khoa_sau_5_lan_sai():
    api = chay([khung({}, "sai" * 11)] * 5 + [khung({"x": 1})])
    assert [json.loads(b) for b in api.ra] == [{"loi": "tu_choi"}] * 6


def test_8_2_tao_may_chu_windows_dung_sid_hien_tai_va_ten_ngau_nhien():
    class Api:
        def __init__(self):
            self.sddl = None
            self.ten = None

        def sid_hien_tai(self):
            return "S-1-5-21-77"

        def ConvertStringSecurityDescriptorToSecurityDescriptorW(self, s):
            self.sddl = s
            return "SA"

        def CreateNamedPipeW(self, ten, *a):
            self.ten = ten
            return 9

    a, b = Api(), Api()
    h, duong, _ = kenh.tao_may_chu_windows(a)
    _, duong2, _ = kenh.tao_may_chu_windows(b)
    assert h == 9 and a.sddl == "D:P(A;;GA;;;S-1-5-21-77)" and duong.startswith("\\\\.\\pipe\\zb-") and duong != duong2 and a.ten == duong


def test_8_2_job_object_gan_ngay_khi_mo_roi_dung_cay_giet_dung_job_do():
    class Api:
        def __init__(self):
            self.goi, self.n = [], 0

        def CreateJobObjectW(self, *a):
            self.n += 1
            return 100 + self.n

        def AssignProcessToJobObject(self, j, h):
            self.goi.append(("gan", j, h))
            return True

        def TerminateJobObject(self, j, m):
            self.goi.append(("giet", j))

        def CloseHandle(self, h):
            self.goi.append(("dong", h))

        def GetCurrentProcess(self):
            return -1

    class Q:
        _handle, pid = 5, 4242

    api = Api()
    assert chung.gan_cay(Q(), "win32", api) and chung.gan_chinh_minh("win32", api)
    assert chung.dung_cay(Q(), "win32", api)
    assert api.goi == [("gan", 101, 5), ("gan", 102, -1), ("giet", 101), ("dong", 101)]  # giết job của con, không đụng job của bot
    assert chung.gan_cay(Q(), "darwin", api) and chung.gan_chinh_minh("darwin", api) and len(api.goi) == 4  # mac: không làm gì
    assert windows._CHINH


def test_8_4_tao_lnk_dua_chu_co_dau_nguyen_ven_vao_ishelllinkw():
    g = []

    @contextlib.contextmanager
    def com():
        yield lambda *a: g.append(a)

    ten = "ZaloBot mở trang quản lý"
    assert windows.tao_lnk(f"C:\\Users\\a b\\Desktop\\{ten}.lnk", "C:\\ZaloBot\\ZaloBot-Mo-Web.bat", "C:\\ZaloBot", ten, com=com)
    assert g == [("link", 20, "C:\\ZaloBot\\ZaloBot-Mo-Web.bat"), ("link", 9, "C:\\ZaloBot"), ("link", 7, ten), ("link", 15, 7),
                 ("tep", 6, f"C:\\Users\\a b\\Desktop\\{ten}.lnk", 1)]


def test_8_4_tao_lnk_loi_com_thi_in_ly_do_va_tra_false(capsys):
    @contextlib.contextmanager
    def com():
        def goi(*a):
            raise OSError("COM hàm 6 trả HRESULT 0x80070002")

        yield goi

    assert windows.tao_lnk("x.lnk", "m.bat", "C:\\ZaloBot", "mo ta", com=com) is False
    assert "x.lnk" in (loi := capsys.readouterr().err) and "0x80070002" in loi


def test_8_4_bat_goi_dung_python_venv_windows_va_run_py():
    import pathlib

    goc = pathlib.Path(__file__).resolve().parents[2]
    chay, web = (goc / "ZaloBot-Chay.bat").read_bytes(), (goc / "ZaloBot-Mo-Web.bat").read_bytes()
    assert b".venv\\Scripts\\python.exe" in chay and b"run.py" in chay and b"\r\n" in chay and b"cd /d" in chay
    assert b"run.py --mo-web" in web and b"\r\n" in web
    zalo = (goc / "ZaloBot-Mo-Zalo.bat").read_bytes()
    assert b"run.py --mo-zalo" in zalo and b".venv\\Scripts\\python.exe" in zalo and b"\r\n" in zalo


class Pty:
    """PtyProcess giả: read trả từng mẩu str rồi EOFError."""

    def __init__(self, mau):
        self.mau, self.pid, self.viet, self.co = list(mau), 77, [], None

    def read(self, n):
        if not self.mau:
            raise EOFError
        return self.mau.pop(0)

    def write(self, s):
        self.viet.append(s)

    def setwinsize(self, h, c):
        self.co = (h, c)

    def isalive(self):
        return bool(self.mau)


def test_8_4_phien_conpty_doc_ghi_co_dem_nua_va_dong_cay():
    import time

    from zalobot.nen import phien_conpty

    giet, xong = [], []
    p = Pty(["xin ", "chào\x1b[0m"])
    ph = phien_conpty.Phien(["claude"], "C:\\x", {"A": 1}, 100, 30, khi_thoat=xong.append, dem=8, spawn=lambda *a: p, giet=giet.append)
    han = time.time() + 3
    while ph.song() and time.time() < han:
        time.sleep(0.02)
    d, cuoi, dong = ph.doc(0, 0.1)
    assert dong and cuoi == len("xin chào\x1b[0m".encode()) and len(d) == 8 and d.endswith(b"\x1b[0m")  # đệm cắt còn 8 byte, vị trí tính theo byte
    assert giet == [77] and xong == [77]  # hết phiên thì dọn cả cây, báo thoát
    assert ph.ghi(b"a") is False  # đã đóng thì không ghi
    ph2 = phien_conpty.Phien(["claude"], "C:\\x", {}, spawn=lambda *a: Pty(["y"]), giet=lambda pid: None)
    ph2.dong_roi = False
    ph2.co(80, 24)
    assert ph2.p.co == (24, 80)
    ph2.dong_roi = False
    assert ph2.ghi("tiếng Việt".encode()) is True and ph2.p.viet == ["tiếng Việt"]


def test_8b_bat_tat_goi_run_py_tat_va_bat_nen_khong_cua_so():
    import pathlib

    b = (pathlib.Path(__file__).resolve().parents[2] / "ZaloBot-Tat.bat").read_bytes()
    assert b"run.py --tat" in b and b".venv\\Scripts\\python.exe" in b and b"\r\n" in b
    g = []
    windows.giet_ds([77], lambda argv, **k: g.append(argv))
    assert g == [["taskkill", "/F", "/T", "/PID", "77"]] and windows.cay_pid(77) == [77]


def test_8_4_lop_ctypes_goi_dung_bang_ham_com(monkeypatch):
    """Chạy win_api.lnk trên bảng hàm COM giả (dựng bằng ctypes): đúng ô trong bảng, chữ có dấu qua nguyên vẹn, Release đủ hai."""
    from ctypes import CFUNCTYPE, POINTER, c_int, c_long, c_void_p, c_wchar_p

    from zalobot.nen import win_api

    da, giu = [], []
    monkeypatch.setattr(ctypes, "WINFUNCTYPE", CFUNCTYPE, raising=False)

    def doi_tuong(ten, ham):
        bang = (c_void_p * 21)()
        for so, (kieu, f) in ham.items():
            giu.append(CFUNCTYPE(c_long, c_void_p, *kieu)(f))
            bang[so] = ctypes.cast(giu[-1], c_void_p)
        o = c_void_p(ctypes.addressof(bang))
        giu.extend((bang, o))
        return ctypes.addressof(o)

    def nho(ten, so):
        return lambda this, *a: da.append((ten, so) + a) or 0

    tep = doi_tuong("tep", {2: ((), nho("tep", 2)), 6: ((c_wchar_p, c_int), nho("tep", 6))})

    def hoi(this, iid, ra):
        ctypes.cast(ra, POINTER(c_void_p))[0] = tep
        return 0

    link = doi_tuong("link", {0: ((c_void_p, c_void_p), hoi), 2: ((), nho("link", 2)), 7: ((c_wchar_p,), nho("link", 7)),
                              9: ((c_wchar_p,), nho("link", 9)), 15: ((c_int,), nho("link", 15)), 20: ((c_wchar_p,), lambda this, a: -2147024894)})

    class Ole:
        def CoInitialize(self, _):
            return 0

        def CoCreateInstance(self, clsid, ngoai, ngu_canh, iid, ra):
            ra._obj.value = link
            return 0

        def CoUninitialize(self):
            da.append(("ole", "dong"))

    monkeypatch.setattr(ctypes, "WinDLL", lambda ten: Ole(), raising=False)
    with win_api.lnk() as goi:
        goi("link", 7, "mở trang quản lý")
        goi("link", 15, 7)
        goi("tep", 6, "C:\\ố.lnk", 1)
    assert da == [("link", 7, "mở trang quản lý"), ("link", 15, 7), ("tep", 6, "C:\\ố.lnk", 1), ("tep", 2), ("link", 2), ("ole", "dong")]
    with pytest.raises(OSError, match="0x80070002"), win_api.lnk() as goi:
        goi("link", 20, "x")


def _com_gia(goi_ham):
    @contextlib.contextmanager
    def com():
        yield goi_ham

    return com


def test_12_4_tao_loi_tat_windows_hai_lnk_co_hinh_don_dung_lnk_cu(monkeypatch, tmp_path):
    from pathlib import Path

    import run

    goc, noi, tao, muc = tmp_path / "cai", tmp_path / "Desktop thật", [], {}
    noi.mkdir(parents=True)
    for ten in windows.LNK_CU:
        (noi / (ten + ".lnk")).write_bytes(b"x")
    (noi / "Khac.lnk").write_bytes(b"x")
    # cũ 1: trỏ vào thư mục cài này (xoá); cũ 2: trỏ bản cài khác (giữ); cũ 3: không đọc được (giữ)
    muc = {windows.LNK_CU[0]: str(goc / "ZaloBot-Chay.bat"), windows.LNK_CU[1]: str(tmp_path / "cai-khac" / "ZaloBot-Mo-Web.bat")}

    class Rieng:
        def desktop(self):
            return noi

        def tao_lnk(self, *a):
            tao.append(a)
            return True

        def xoa_lnk_cu(self, n, g):
            tep = []

            def goi(doi_tuong, so, *a):
                if (doi_tuong, so) == ("tep", windows.PF_NAP):
                    tep.append(a[0])
                else:
                    ten = Path(tep[-1]).stem  # đường Windows dùng "\\"
                    if ten not in muc:
                        raise OSError("hỏng")
                    a[0].value = muc[ten]

            windows.xoa_lnk_cu(n, g, _com_gia(goi))

    goc.mkdir()
    monkeypatch.setattr(run, "__file__", str(goc / "run.py"))
    monkeypatch.setattr(chung, "may", lambda: "windows")
    monkeypatch.setattr(chung, "phan_rieng", lambda *a: Rieng())
    monkeypatch.delenv("ZALOBOT_THU_MUC_LOI_TAT", raising=False)
    assert run.tao_loi_tat() == 0
    g = goc.resolve()
    assert tao == [(noi / "ZaloBot.lnk", g / "ZaloBot-Mo-Zalo.bat", g, "ZaloBot", g / "bieu-tuong" / "zalobot.ico"),
                   (noi / "Zalo Quản lý.lnk", g / "ZaloBot-Mo-Web.bat", g, "Zalo Quản lý", g / "bieu-tuong" / "quan-ly.ico")]
    assert sorted(p.stem for p in noi.glob("*.lnk")) == sorted(["Khac", windows.LNK_CU[1], windows.LNK_CU[2]])


def test_12_4_tao_lnk_dat_iconlocation():
    g = []
    assert windows.tao_lnk("a.lnk", "m.bat", "d", "mo ta", "h.ico", com=_com_gia(lambda *a: g.append(a)))
    assert ("link", 17, "h.ico", 0) in g and g[-1] == ("tep", 6, "a.lnk", 1)


def test_12_4_hinh_ico_co_du_co_16_den_256():
    import pathlib

    goc = pathlib.Path(__file__).resolve().parents[2] / "bieu-tuong"
    hinh = []
    for ten in ("zalobot.ico", "quan-ly.ico"):
        b = (goc / ten).read_bytes()
        _, loai, n = struct.unpack_from("<HHH", b)
        co = set()
        for i in range(n):
            rong, _, _, _, _, _, dai, vt = struct.unpack_from("<BBBBHHII", b, 6 + 16 * i)
            co.add(rong or 256)
            assert vt + dai <= len(b)
        assert loai == 1 and {16, 32, 48, 256} <= co, (ten, co)
        hinh.append(b)
    assert hinh[0] != hinh[1]


def test_12_4_desktop_hoi_windows_va_lui_ve_userprofile(monkeypatch, capsys):
    class R:
        def __init__(self, ma, ra):
            self.returncode, self.stdout = ma, ra

    g = []
    duong = "D:\\OneDrive\\Máy tính"
    assert str(windows.desktop(lambda argv, **k: g.append(argv) or R(0, ("\ufeff" + duong + "\r\n").encode("utf-8")))) == duong
    assert g[0][0] == "powershell" and "[Environment]::GetFolderPath('Desktop')" in g[0][-1]
    monkeypatch.setenv("USERPROFILE", "D:\\nha")
    assert str(windows.desktop(lambda *a, **k: R(1, b""))).endswith("Desktop") and "Không hỏi được" in capsys.readouterr().err


def test_8_2_python_con_trong_venv_windows_di_thang_python_goc(monkeypatch, tmp_path):
    """Trình chuyển tiếp của venv đặt python gốc vào Job cho cháu thoát ra: mọi chỗ bot sinh python (bật nền, MCP) đi thẳng python gốc."""
    import sys
    from pathlib import Path

    import run
    from zalobot.loi import kenh as kenh_bot

    monkeypatch.setattr(sys, "executable", "C:\\ZaloBot\\.venv\\Scripts\\python.exe")
    monkeypatch.setattr(sys, "_base_executable", "C:\\Python313\\python.exe", raising=False)
    py, env = chung.lenh_python({"A": "1"}, "win32")
    assert py == "C:\\Python313\\python.exe" and env == {"A": "1", "__PYVENV_LAUNCHER__": sys.executable}
    assert chung.lenh_python({}, "darwin") == (sys.executable, {})
    monkeypatch.setattr(chung, "may", lambda nen=None: "windows")
    monkeypatch.setattr(chung, "ghi_bi_mat", lambda p, s: Path(p).write_text(s, encoding="utf-8"))
    tep = kenh_bot.tep_mcp(str(tmp_path), "kenh", "the", "lo", "run.py")
    cfg = chung.doc_json(tep)["mcpServers"]["zalo"]
    assert cfg["command"] == py and cfg["env"]["__PYVENV_LAUNCHER__"] == sys.executable and cfg["env"]["ZALOBOT_THE_LO"] == "lo"
    g = []

    class Rieng:
        def bat_nen(self, argv, cwd, env, log):
            g.append((argv, env))

    monkeypatch.setattr(chung, "phan_rieng", lambda *a: Rieng())
    run.bat_bot_nen(tmp_path)
    assert g[0][0][0] == py and g[0][1]["__PYVENV_LAUNCHER__"] == sys.executable and g[0][1]["PYTHONUTF8"] == "1"


def test_8_2_dung_cay_giet_theo_cha_con_truoc_roi_moi_giet_job():
    thu_tu = []

    class Api:
        def CreateJobObjectW(self, *a):
            return 7

        def AssignProcessToJobObject(self, *a):
            return True

        def TerminateJobObject(self, *a):
            thu_tu.append("job")

        def CloseHandle(self, h):
            pass

    class P:
        pid, _handle, ma = 4242, 5, None

        def poll(self):
            return self.ma

    assert windows.dung_cay(P(), Api(), lambda argv, **k: thu_tu.append(argv))
    assert thu_tu == [["taskkill", "/F", "/T", "/PID", "4242"], "job"]
    del thu_tu[:]
    p = P()
    p.ma = 0  # đã thoát: không taskkill theo pid cũ
    assert windows.dung_cay(p, Api(), lambda argv, **k: thu_tu.append(argv)) and thu_tu == ["job"]


@pytest.mark.parametrize("base,prefix,mong", [
    ("C:\\Program Files\\WindowsApps\\PythonSoftwareFoundation.Python.3.13_x\\python3.13.exe", "C:\\ZaloBot\\.venv", "python_store"),
    ("C:\\ZaloBot\\python.exe", "C:\\Program Files\\windowsapps\\PythonSoftwareFoundation.Python.3.13_x", "python_store"),
    ("C:\\Programs\\Python\\Python313\\python.exe", "C:\\Programs\\Python\\Python313", None),
    ("C:\\WindowsAppsCu\\python.exe", "/usr/local", None),
], ids=["store_exe", "store_prefix", "python_org", "ten_gan_giong"])
def test_12_kiem_cai_tu_choi_python_microsoft_store(monkeypatch, base, prefix, mong):
    import sys

    from zalobot.nen import kiem_cai

    monkeypatch.setattr(sys, "_base_executable", base, raising=False)
    monkeypatch.setattr(sys, "base_prefix", prefix)
    assert kiem_cai.kiem_python(None) == mong
