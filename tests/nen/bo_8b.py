"""Dụng cụ chung cho test đợt 8b (mac và Windows): môi trường bot giả, chờ, đọc bot.json."""

import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from tests.helpers import tam

REPO = Path(__file__).resolve().parents[2]
NEN = Path(__file__).resolve().parent


def moi_truong(**them):
    d = tam()
    (d / "dl").mkdir()
    env = {**os.environ, "GIA_REPO": str(REPO), "GIA_DAU": str(d), "ZALOBOT_DU_LIEU": str(d / "dl"), "ZALOBOT_CONG": "0",
           "PYTHONUTF8": "1", **them}
    if sys.platform != "win32":
        env["PATH"] = "/usr/bin:/bin"  # không gọi claude thật
    return d, env


def cho(dk, giay=30):
    han = time.time() + giay
    while time.time() < han:
        if dk():
            return True
        time.sleep(0.1)
    return False


def ban_chay(d):
    try:
        return json.loads((d / "dl" / "bot.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def bat_bot(d, env):
    p = subprocess.Popen([sys.executable, str(NEN / "gia_chay_bot.py")], env=env, cwd=str(d), stdout=subprocess.DEVNULL,
                         stderr=open(d / "err", "w"), start_new_session=True)
    assert cho(lambda: ban_chay(d).get("cong")), (d / "err").read_text()[-800:]
    return p


def run_py(env, *a):
    return subprocess.run([sys.executable, str(REPO / "run.py"), *a], env=env, capture_output=True, text=True, encoding="utf-8", timeout=40)


def db_toan_ven(d):
    c = sqlite3.connect(d / "dl" / "zalobot.db")
    try:
        return c.execute("PRAGMA integrity_check").fetchone()[0], dict(c.execute("SELECT khoa, gia_tri FROM kv").fetchall())
    finally:
        c.close()


def ghi_moc(d):
    """Một dòng ghi trước khi tắt, phải còn nguyên sau khi tắt."""
    c = sqlite3.connect(d / "dl" / "zalobot.db", timeout=10)
    with c:
        c.execute("INSERT OR REPLACE INTO kv(khoa, gia_tri) VALUES('moc_8b', 'con')")
    c.close()
