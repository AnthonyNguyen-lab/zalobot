"""8-2 chạy THẬT trên Windows (máy Windows đo thật): `py -m pytest tests/nen/test_windows_that.py`. Trên mac tự bỏ qua."""

import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from tests.nen import pid_that

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="chỉ chạy trên Windows")

THE = "k" * 32


def _win():
    from zalobot.nen import windows

    return windows.kernel32()


def _con_song(pid):
    r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, text=True)
    return ('"%d"' % pid) in r.stdout


def _doi_chet(pid, giay=10):
    han = time.time() + giay
    while time.time() < han and _con_song(pid):
        time.sleep(0.2)
    return not _con_song(pid)


def test_8_2_dacl_cua_pipe_chi_co_sid_nguoi_dung_hien_tai():
    from zalobot.nen import kenh

    h, duong, api = kenh.tao_may_chu_windows()
    try:
        sddl = api.dacl_sddl(h)
        sid = api.sid_hien_tai()
        assert sddl.count("(A;") == 1 and not re.search(r"\((?:D|OA|OD|AU|AL);", sddl) and sid in sddl, sddl  # đúng một mục cho đúng SID
        assert sddl.startswith("D:P"), sddl  # không kế thừa
    finally:
        api.CloseHandle(h)


def test_8_2_tao_pipe_trung_ten_thi_bot_dung():
    from zalobot.nen import kenh

    h, _duong, api = kenh.tao_may_chu_windows(None, "zb-trung-ten-kiem")
    try:
        with pytest.raises(OSError):
            kenh.tao_may_chu_windows(api, "zb-trung-ten-kiem")
    finally:
        api.CloseHandle(h)


def test_8_2_pipe_chay_that_the_dung_the_sai_pickle_khung_qua_to():
    import pickle

    from zalobot.nen import kenh

    h, duong, api = kenh.tao_may_chu_windows()
    dung, t = kenh.chay_nen_windows(api, h, duong, THE, lambda dl: {"tra": dl})
    try:
        assert json.loads(kenh.goi(duong, THE, {"x": 1}, 10)) == {"tra": {"x": 1}}

        def tho(du):  # gửi byte thô như một kẻ lạ cùng người dùng
            with kenh.mo_pipe(duong, 10) as f:
                f.write(du)
                return f.readline()

        assert json.loads(tho(struct.pack(">I", 5) + b"xxxxx")) == {"loi": "tu_choi"}
        assert json.loads(tho(pickle.dumps({"the": THE}))) == {"loi": "tu_choi"}
        assert json.loads(tho(struct.pack(">I", (1 << 20) + 1))) == {"loi": "tu_choi"}  # từ chối trước khi đọc thân
        assert json.loads(kenh.goi(duong, THE, {"y": 2}, 10)) == {"tra": {"y": 2}}  # vẫn sống sau các khung hỏng
    finally:
        dung.set()
        t.join(5)


def test_8_2_pipe_khong_nhan_ket_noi_tu_may_khac_co_co_reject_remote():
    from zalobot.nen import kenh

    assert kenh.PIPE_REJECT_REMOTE_CLIENTS == 0x8 and kenh.FILE_FLAG_FIRST_PIPE_INSTANCE == 0x00080000


def _don(pids):
    for p in pids:  # không để tiến trình thử nằm lại máy đo
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p)], capture_output=True)


def test_8_2_dung_cay_giet_ca_con_va_chau():
    """Con và cháu đều qua Scripts\\python.exe của venv; kiểm cả PID python chạy thật lẫn PID trình chuyển tiếp (xem pid_that)."""
    from zalobot.nen import chung

    p, pid = pid_that.cay(tempfile.mktemp(suffix=".cay"), chung.gan_cay)
    try:
        assert all(_con_song(x) for x in pid.values()), pid
        assert chung.dung_cay(p)
        sot = [k for k, x in pid.items() if not _doi_chet(x)]
        assert not sot, (sot, pid)
    finally:
        _don(pid.values())


@pytest.mark.parametrize("cach", ["bat_nen", "tep_bat"])
def test_8_2_dong_job_cua_bot_thi_cay_chet_het_ca_khi_bot_chet_dot_ngot(cach):
    """Bot (tiến trình giả) tự vào job KILL_ON_JOB_CLOSE rồi sinh con; giết đúng python giữ Job bằng taskkill /F thì con cũng chết.
    bat_nen: bật như biểu tượng (python gốc). tep_bat: bật như ZaloBot-Chay.bat (Scripts\\python.exe)."""
    from zalobot.nen import chung

    tep = tempfile.mktemp(suffix=".bot")
    py, env = chung.lenh_python() if cach == "bat_nen" else (sys.executable, dict(os.environ))
    mo = pid_that.mo(py, "bot", tep, env)
    tin = {}
    try:
        tin = pid_that.doc(tep)
        assert all(_con_song(x) for x in [tin["bot"], *tin["pid"].values()]), tin
        assert tin["gan"] and all(tin["trong_job"].values()), tin
        subprocess.run(["taskkill", "/F", "/PID", str(tin["bot"])], capture_output=True)
        assert _doi_chet(tin["bot"]) and _doi_chet(mo.pid), tin
        sot = [k for k, x in tin["pid"].items() if not _doi_chet(x)]
        assert not sot, (sot, tin)
    finally:
        _don([mo.pid, *([tin["bot"], *tin["pid"].values()] if tin else [])])


def test_8_2_acl_tep_va_thu_muc_bi_mat_dung_ba_sid_thay_cho_chmod_700_600():
    """ACL đúng tập {người dùng hiện tại, SYSTEM, Administrators}: không OWNER RIGHTS, không SID nào khác, không mục kế thừa."""
    import secrets
    import shutil
    from pathlib import Path

    from zalobot.nen import chung

    lenh = ("(Get-Acl -LiteralPath $env:ZB_P).GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier])"
            " | ForEach-Object { $_.IdentityReference.Value + ' ' + $_.IsInherited }")
    d = Path(tempfile.gettempdir()) / ("zb-acl-" + secrets.token_hex(4))
    try:
        chung.tao_thu_muc(d)
        f = chung.ghi_bi_mat(d / "x.json", "bí mật")
        mong = {_win().sid_hien_tai(), "S-1-5-18", "S-1-5-32-544"}
        for p in (d, f):
            r = subprocess.run(["powershell", "-NoProfile", "-Command", lenh], capture_output=True, text=True, env={**os.environ, "ZB_P": str(p)})
            muc = [x.split() for x in r.stdout.split("\n") if x.strip()]
            assert muc and {m[0] for m in muc} == mong, (r.stdout, r.stderr)
            assert all(m[1] == "False" for m in muc), r.stdout
        assert f.read_text(encoding="utf-8") == "bí mật"  # vẫn đọc ghi được sau khi siết ACL
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_8_4_conpty_that_pywinpty_chay_lenh_doc_dau_ra_nhieu_lan_va_dong_cay():
    """ConPTY gốc qua pywinpty: cmd /c echo; đầu ra có mã ANSI/VT nên lọc escape trước khi so chuỗi."""
    from zalobot.nen import phien_conpty

    ph = phien_conpty.Phien(["cmd", "/c", "echo xin chao ConPTY"], os.getcwd(), dict(os.environ), 100, 30)
    ra, vt, han = b"", 0, time.time() + 15
    while time.time() < han:
        d, vt, dong = ph.doc(vt, 1)
        ra += d
        if dong:
            break
    chu = re.sub(r"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\))", "", ra.decode("utf-8", "replace"))
    assert "xin chao ConPTY" in chu, repr(ra)
    ph2 = phien_conpty.Phien(["cmd", "/k"], os.getcwd(), dict(os.environ), 100, 30)
    assert ph2.song() and ph2.ghi(b"echo dong-cay\r\n") and ph2.dong(10) and not ph2.song()
    assert _doi_chet(ph2.pid)


def test_WIN_PCTA_tao_lnk_ten_co_dau_doc_lai_dung(tmp_path):
    import ctypes

    from zalobot.nen import windows
    from zalobot.nen.win_api import lnk

    goc = tmp_path / "thư mục có dấu"
    goc.mkdir()
    bat = goc / "ZaloBot-Mo-Web.bat"
    bat.write_bytes(b"@echo off\r\n")
    ten = "Zalo Quản lý"
    tep = tmp_path / (ten + ".lnk")
    hinh = goc / "quan-ly.ico"
    hinh.write_bytes((Path(__file__).resolve().parents[2] / "bieu-tuong" / "quan-ly.ico").read_bytes())
    assert windows.tao_lnk(tep, bat, goc, ten, hinh)
    assert [p.name for p in tmp_path.glob("*.lnk")] == [ten + ".lnk"]
    with lnk() as goi:
        goi("tep", 5, str(tep), 0)  # IPersistFile.Load
        doc = [ctypes.create_unicode_buffer(1024) for _ in range(3)]
        goi("link", 3, doc[0], 1024, None, 4)  # GetPath, SLGP_RAWPATH
        goi("link", 8, doc[1], 1024)  # GetWorkingDirectory
        goi("link", 6, doc[2], 1024)  # GetDescription
        doi_so, noi_hinh, so_hinh = ctypes.create_unicode_buffer(1024), ctypes.create_unicode_buffer(1024), ctypes.c_int(-1)
        goi("link", 10, doi_so, 1024)  # GetArguments
        goi("link", 16, noi_hinh, 1024, ctypes.byref(so_hinh))  # GetIconLocation
    assert [d.value for d in doc] == [str(bat), str(goc), ten]
    assert (doi_so.value, noi_hinh.value, so_hinh.value) == ("", str(hinh), 0)
    assert windows.doc_muc_tieu_lnk(tep) == str(bat)
    tho = tep.read_bytes()
    assert struct.unpack_from("<I", tho, 60)[0] == 7  # ShowCommand ở phần đầu tệp .lnk: cửa sổ thu nhỏ
    assert ten.encode("utf-16-le") in tho  # mô tả lưu bằng Unicode, không qua trang mã ANSI


def test_WIN_PCTA_xoa_lnk_cu_chi_xoa_cai_tro_vao_thu_muc_cai_nay(tmp_path):
    from zalobot.nen import windows

    goc, khac, noi = tmp_path / "bản cài", tmp_path / "bản khác", tmp_path / "Desktop thử"
    for d in (goc, khac, noi):
        d.mkdir()
    for d in (goc, khac):
        (d / "ZaloBot-Tat.bat").write_bytes(b"@echo off\r\n")
    chay, web, tat = (noi / (t + ".lnk") for t in windows.LNK_CU)
    assert windows.tao_lnk(chay, goc / "ZaloBot-Tat.bat", goc) and windows.tao_lnk(web, khac / "ZaloBot-Tat.bat", khac)
    tat.write_bytes(b"khong phai lnk")
    windows.xoa_lnk_cu(noi, goc)
    assert not chay.exists() and web.exists() and tat.exists()


def test_WIN_PCTA_desktop_that_la_thu_muc_co_that(capsys):
    from zalobot.nen import windows

    assert windows.desktop().is_dir() and capsys.readouterr().err == ""


def test_WIN_PCTA_status_bi_chuong_trinh_khac_mo_thi_bot_van_ghi_duoc(tmp_path):
    """Bản sửa lỗi ghi tệp: một tiến trình mở STATUS không chia sẻ xoá/đổi tên (như Get-Content) trong lúc bot ghi: ghi chờ rồi thành công, không văng."""
    import threading

    from zalobot.nen import chung, trang_thai

    f = tmp_path / "STATUS"
    tt = trang_thai.TrangThai(f)
    tt.dat(a="1")
    mo, het = threading.Event(), threading.Event()

    def giu():
        with open(f, "rb"):  # Python mở không kèm FILE_SHARE_DELETE: os.replace đè lên bị WinError 5
            mo.set()
            het.wait(5)

    t = threading.Thread(target=giu)
    t.start()
    mo.wait(5)
    threading.Timer(0.5, het.set).start()
    t0 = time.time()
    tt.dat(b="2")
    t.join()
    assert time.time() - t0 >= 0.3 and "b: 2" in f.read_text(encoding="utf-8")
    # giữ mãi: bot không được văng
    het.clear()
    mo.clear()
    t = threading.Thread(target=giu)
    t.start()
    mo.wait(5)
    tt.dat(c="3")
    het.set()
    t.join()
    assert chung.LUI_GHI and "b: 2" in f.read_text(encoding="utf-8")
    tt.dat(d="4")
    assert "c: 3" in f.read_text(encoding="utf-8") and "d: 4" in f.read_text(encoding="utf-8")
