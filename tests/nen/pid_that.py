"""Cây tiến trình thử cho 8-2. PID của Popen KHÔNG đủ: qua Scripts\\python.exe của venv thì đó là trình chuyển tiếp, python chạy
thật là con của nó. Nên mỗi tiến trình python tự ghi os.getpid(); PID của Popen chỉ giữ thêm với đuôi "_chuyen_tiep".

ZB_CHUYEN_TIEP: đường tới một trình chuyển tiếp giả (test trên mac). Không đặt thì là sys.executable (venv Windows)."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

GOC = str(Path(__file__).resolve().parents[2])


def chuyen_tiep():
    return os.environ.get("ZB_CHUYEN_TIEP") or sys.executable


def ghi(tep, du_lieu):
    Path(str(tep) + ".tam").write_text(json.dumps(du_lieu), encoding="utf-8")
    os.replace(str(tep) + ".tam", tep)


def doc(tep, giay=20):
    han = time.time() + giay
    while time.time() < han:
        if os.path.exists(tep):
            return json.loads(Path(tep).read_text(encoding="utf-8"))
        time.sleep(0.05)
    raise AssertionError("tiến trình thử không ghi " + str(tep))


def mo(exe, ham, tep, env=None, **k):
    """Chạy một hàm của module này trong tiến trình python mới."""
    env = {**(os.environ if env is None else env), "PYTHONPATH": GOC}
    return subprocess.Popen([exe, "-m", "tests.nen.pid_that", ham, str(tep)], cwd=GOC, env=env, **k)


def ngu(tep):
    ghi(tep, os.getpid())
    time.sleep(300)


def con(tep):
    """Con sinh một cháu qua trình chuyển tiếp."""
    c = mo(chuyen_tiep(), "ngu", tep + ".chau")
    chau = doc(tep + ".chau")
    ghi(tep, {"con": os.getpid(), "chau": chau, "chau_chuyen_tiep": c.pid})
    time.sleep(300)


def cay(tep, gan=lambda p: True):
    """Mở con (gán Job ngay bằng `gan`), trả (Popen, {tên: pid}) gồm PID thật lẫn PID trình chuyển tiếp."""
    p = mo(chuyen_tiep(), "con", tep)
    assert gan(p)
    return p, {"con_chuyen_tiep": p.pid, **doc(tep)}


def trong_job(pid):
    """Tiến trình PID này có nằm trong Job của bot không. Ngoài Windows: None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes as w

    from zalobot.nen import windows

    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
    k.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, ctypes.POINTER(w.BOOL)]
    k.CloseHandle.argtypes = [w.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    r = w.BOOL(False)
    ok = bool(h and windows._CHINH and k.IsProcessInJob(h, windows._CHINH[0], ctypes.byref(r)))
    h and k.CloseHandle(h)
    return ok and bool(r.value)


def bot(tep):
    """Bot giả: vào Job của chính mình rồi sinh ba con, ghi PID thật của mình và của con."""
    from zalobot.nen import chung

    gan = chung.gan_chinh_minh()
    py, env = chung.lenh_python()
    goc = mo(py, "ngu", tep + ".goc", env)                # cách bot sinh python (MCP, bật nền)
    venv = mo(chuyen_tiep(), "ngu", tep + ".venv")        # qua trình chuyển tiếp của venv
    lenh = ["ping", "-n", "300", "127.0.0.1"] if sys.platform == "win32" else ["sleep", "300"]
    khac = subprocess.Popen(lenh, stdout=subprocess.DEVNULL)  # không phải python, như claude
    pid = {"python_goc": doc(tep + ".goc"), "python_goc_chuyen_tiep": goc.pid,
           "python_venv": doc(tep + ".venv"), "python_venv_chuyen_tiep": venv.pid, "khong_python": khac.pid}
    ghi(tep, {"bot": os.getpid(), "gan": gan, "executable": sys.executable, "base": getattr(sys, "_base_executable", None),
              "pid": pid, "trong_job": {k: trong_job(v) for k, v in pid.items()}})
    time.sleep(300)


if __name__ == "__main__":
    {"ngu": ngu, "con": con, "bot": bot}[sys.argv[1]](sys.argv[2])
