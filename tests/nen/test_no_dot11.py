"""Trả nợ đợt 11: NK-50 (thư mục socket zbd-*), NK-51 (bot.json cũ), NK-52 (cay_pid), NK-54 (--bat-nen)."""

import ctypes
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

import run
from tests.helpers import tam
from tests.nen.bo_8b import NEN, ban_chay, bat_bot, cho, moi_truong, run_py
from zalobot.nen import chung, mac


@pytest.mark.skipif(sys.platform == "win32", reason="socket UNIX chỉ có trên mac")
def test_nk50_bot_thoat_thi_khong_con_thu_muc_zbd():
    d, env = moi_truong()
    p = bat_bot(d, env)
    try:
        assert cho(lambda: ban_chay(d).get("cong"))
        goc = Path(ban_chay(d)["kenh"]).parent
        assert goc.name.startswith("zbd-") and goc.exists()
        assert run_py(env, "--tat").returncode == 0
        assert cho(lambda: p.poll() is not None) and not goc.exists()
    finally:
        p.poll() is None and p.kill()


def test_nk51_mo_web_xoa_bot_json_cu_truoc_khi_bat_va_giu_khi_bot_dang_chay(monkeypatch):
    d = tam()
    monkeypatch.setenv("ZALOBOT_DU_LIEU", str(d))
    thay = []
    monkeypatch.setattr(run, "bat_bot_nen", lambda t: thay.append((t / "bot.json").exists()))
    monkeypatch.setattr(run, "cho_web_san_sang", lambda t, p: False)
    monkeypatch.setattr(chung, "thong_bao", lambda *a: None)
    (d / "bot.json").write_text('{"cong": 1}')
    assert run.mo_web() == 1 and thay == [False]
    khoa = chung.khoa_mot_ban(d)
    (d / "bot.json").write_text('{"cong": 1}')
    assert run.mo_web() == 1 and thay == [False] and (d / "bot.json").exists()
    khoa.close()


def test_nk52_cay_pid_khai_kieu_va_doc_dung_so_tra_ve(monkeypatch):
    class Liet:
        def __call__(self, pid, buf, co):
            if pid != 100:
                return 0
            buf[0], buf[1], buf[2] = 101, 102, 999  # ô thứ 3 là rác sau số trả về
            return 2

    class Lib:
        proc_listchildpids = Liet()

    monkeypatch.setattr(ctypes, "CDLL", lambda *a, **k: Lib())
    assert sorted(mac.cay_pid(100)) == [100, 101, 102]
    assert Lib.proc_listchildpids.restype is ctypes.c_int and len(Lib.proc_listchildpids.argtypes) == 3


@pytest.mark.skipif(sys.platform == "win32", reason="đóng cả nhóm tiến trình bằng killpg (mac)")
def test_nk54_bat_nen_dong_phien_cha_bot_van_song_khong_mo_trinh_duyet():
    d, env = moi_truong()
    env["BROWSER"] = "/usr/bin/false %s"
    lenh = '"%s" "%s" --bat-nen; echo "XONG $?"; sleep 60' % (sys.executable, NEN / "gia_mo_web.py")
    cha = subprocess.Popen(["/bin/sh", "-c", lenh], env=env, cwd=str(d), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", start_new_session=True)  # như shell của một phiên agent
    try:
        ra = []
        while not (ra and ra[-1].startswith("XONG")):
            ra.append(cha.stdout.readline())
            assert ra[-1], ra
        assert ra[-1].strip() == "XONG 0" and "?t=" not in "".join(ra), ra
        os.killpg(cha.pid, signal.SIGKILL)  # phiên đóng: giết cả nhóm tiến trình của nó
        cha.wait()
        time.sleep(0.3)  # sh đang fork `sleep 60` đúng lúc bị giết: đứa con sinh sau lượt killpg đầu sống sót (ppid 1) và giữ ống; giết lượt hai
        try:
            os.killpg(cha.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        cha.communicate(timeout=10)  # bot không giữ ống ra của phiên (không thì treo ở đây)
        ban = ban_chay(d)
        time.sleep(1)
        assert chung.dang_chay(d / "dl")
        socket.create_connection(("127.0.0.1", ban["cong"]), timeout=2).close()
        r = subprocess.run([sys.executable, str(NEN / "gia_mo_web.py"), "--bat-nen"], env=env, cwd=str(d), capture_output=True, timeout=30)
        assert r.returncode == 0 and ban_chay(d)["pid"] == ban["pid"]  # chạy lại: không bật bot thứ hai
    finally:
        cha.poll() is None and cha.kill()
        run_py(env, "--tat")
    assert cho(lambda: not chung.dang_chay(d / "dl")) and not ban_chay(d)
