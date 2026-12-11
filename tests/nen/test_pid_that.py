"""Chứng minh trên mac: cây thử 8-2 lấy PID do chính tiến trình python ghi, không lấy PID của Popen (là trình chuyển tiếp)."""

import os
import signal
import sys

import pytest

from tests.helpers import tam
from tests.nen import pid_that
from tests.nen.bo_8b import cho

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="trình chuyển tiếp giả bằng sh; Windows có trình thật của venv")


def _song(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.fixture()
def chuyen_tiep_gia(monkeypatch):
    """Như venvlauncher: đứng làm cha, python thật là con (không exec)."""
    d = tam()
    f = d / "chuyen-tiep"
    f.write_text('#!/bin/sh\n"%s" "$@"\nexit $?\n' % sys.executable)
    f.chmod(0o755)
    monkeypatch.setenv("ZB_CHUYEN_TIEP", str(f))
    return d


def _don(*pids):
    for p in pids:
        if _song(p):
            os.kill(p, signal.SIGKILL)


def test_8_2_cay_thu_lay_pid_that_khac_pid_cua_popen(chuyen_tiep_gia):
    p, pid = pid_that.cay(str(chuyen_tiep_gia / "cay"))
    try:
        assert pid["con_chuyen_tiep"] == p.pid
        assert len(set(pid.values())) == 4 and all(_song(x) for x in pid.values()), pid
        p.kill()
        p.wait(5)
        assert _song(pid["con"]) and _song(pid["chau"])  # chỉ nhìn PID của Popen thì tưởng đã chết hết
    finally:
        _don(*pid.values())


def test_8_2_bot_gia_ghi_pid_that_cua_bot_va_cac_con(chuyen_tiep_gia):
    tep = str(chuyen_tiep_gia / "bot")
    p = pid_that.mo(pid_that.chuyen_tiep(), "bot", tep)
    tin = {}
    try:
        tin = pid_that.doc(tep)
        assert tin["bot"] != p.pid  # tiến trình giữ Job là python thật, không phải trình chuyển tiếp
        assert tin["pid"]["python_venv"] != tin["pid"]["python_venv_chuyen_tiep"]
        assert len(set(tin["pid"].values()) - {tin["bot"], p.pid}) >= 4 and all(cho(lambda x=x: _song(x), 5) for x in tin["pid"].values()), tin
    finally:
        _don(p.pid, *([tin["bot"], *tin["pid"].values()] if tin else []))
