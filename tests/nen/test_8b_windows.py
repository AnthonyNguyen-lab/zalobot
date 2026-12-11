"""Đợt 8b chạy THẬT trên Windows (máy Windows đo thật): `py -m pytest tests/nen/test_8b_windows.py`. Trên mac tự bỏ qua."""

import subprocess
import sys
import time

import pytest

from tests.nen.bo_8b import NEN, ban_chay, bat_bot, cho, db_toan_ven, ghi_moc, moi_truong, run_py
from zalobot.nen import chung

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="chỉ chạy trên Windows")


def _song(pid):
    r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, text=True)
    return ('"%d"' % pid) in r.stdout


@pytest.mark.parametrize("treo", [False, True], ids=["tu_don", "khong_phan_hoi"])
def test_8b_6_win_tat_bot_muoi_giay_sau_khong_con_cay_db_toan_ven(treo):
    d, env = moi_truong(GIA_CHAU="1", **({"GIA_TREO": "1"} if treo else {}))
    p = bat_bot(d, env)
    try:
        assert cho(lambda: (d / ("treo" if treo else "chrome-chay")).exists())
        chau = int((d / "chau").read_text())
        pid = ban_chay(d)["pid"]
        ghi_moc(d)
        t0 = time.time()
        r = run_py(env, "--tat")
        assert r.returncode == 0, r.stderr
        # cháu sinh TRƯỚC khi bot vào Job (bot giả mở cháu lúc nạp) không thuộc Job; taskkill /T chỉ chạy khi cưỡng bức
        assert cho(lambda: not _song(pid), 10)
        assert time.time() - t0 <= 12
        ok, kv = db_toan_ven(d)
        assert ok == "ok" and kv.get("moc_8b") == "con" and not chung.dang_chay(d / "dl")
    finally:
        p.poll() is None and p.kill()
        subprocess.run(["taskkill", "/F", "/PID", str(int((d / "chau").read_text()))], capture_output=True)


def test_8b_2_win_mo_web_bat_bot_nen_roi_lan_hai_khong_bat_them():
    d, env = moi_truong()
    env["BROWSER"] = "cmd /c rem %s"
    try:
        r = subprocess.run([sys.executable, str(NEN / "gia_mo_web.py")], env=env, cwd=str(d), capture_output=True, timeout=60)
        assert r.returncode == 0, r.stderr
        pid = ban_chay(d)["pid"]
        assert _song(pid)
        r = subprocess.run([sys.executable, str(NEN / "gia_mo_web.py")], env=env, cwd=str(d), capture_output=True, timeout=60)
        assert r.returncode == 0 and ban_chay(d)["pid"] == pid
        assert cho(lambda: (d / "quan-ly").exists(), 10)  # lệnh kênh qua named pipe tới bot, tab quản lý được yêu cầu
    finally:
        run_py(env, "--tat")
