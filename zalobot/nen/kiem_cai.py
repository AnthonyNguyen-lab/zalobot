"""run.py --kiem-cai: 7 bước, MỖI bước đo thật (gọi lệnh, mở Chrome, ghi thử, mở cổng). In 'PASS <bước>' hoặc 'TRUOT <bước> <mã>'."""

import os
import re
import socket
import subprocess
import sys
from pathlib import Path

from zalobot.nen import chung

CHROME_CO = ["--use-mock-keychain", "--password-store=basic"]  # không bao giờ để hộp thoại chuỗi khoá hiện ra
BUOC = ("python", "chrome", "claude", "du_lieu", "cong_web", "playwright_chrome", "duong_dan_co_dau")


def kiem_python(_):
    if sys.version_info < (3, 10):
        return "python_cu"
    # Python từ Microsoft Store (đo máy Windows đo thật 3.13.14): tiến trình con ngoài gói thoát khỏi Job Object, bot chết là sót claude và Chrome.
    goc = (getattr(sys, "_base_executable", ""), getattr(sys, "base_prefix", ""))
    return "python_store" if any("windowsapps" in str(p).lower().replace("\\", "/").split("/") for p in goc) else None


def kiem_chrome(ctx):
    p = ctx["chrome"]
    if not p or not os.path.exists(p):
        return "khong_co"
    try:
        r = subprocess.run([p, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "khong_chay"
    return None if r.returncode == 0 and r.stdout.strip() else "khong_chay"


def kiem_claude(_):
    p = chung.lenh_claude()
    if not p:
        return "khong_co"
    try:
        r = subprocess.run([p, "auth", "status"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "khong_chay"
    if r.returncode != 0 or re.search(r'"loggedIn"\s*:\s*false|not logged in', r.stdout + r.stderr, re.I):
        return "chua_dang_nhap"
    return None


def kiem_du_lieu(ctx):
    try:
        d = chung.tao_thu_muc(ctx["du_lieu"])
        chung.ghi_bi_mat(d / "kiem-cai.tmp", "ok")
        (d / "kiem-cai.tmp").unlink()
    except OSError:
        return "khong_ghi"
    return None


def kiem_cong_web(ctx):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", ctx["cong"]))
    except OSError:
        # Đợt 20: cập nhật chạy kiem-cai khi bot cũ còn giữ cổng. Cổng do CHÍNH ZaloBot (bot đang chạy của thư mục dữ liệu này) giữ thì không phải lỗi.
        d = ctx.get("du_lieu")
        if d and chung.dang_chay(d) and (chung.doc_json(Path(d) / "bot.json", {}) or {}).get("cong") == ctx["cong"]:
            return None
        return "bi_chiem"
    finally:
        s.close()
    return None


def kiem_playwright_chrome(ctx):
    if not ctx["chrome"] or not os.path.exists(ctx["chrome"]):
        return "khong_co_chrome"
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:  # launch() dùng hồ sơ tạm riêng và xoá khi đóng
            pw.chromium.launch(executable_path=ctx["chrome"], args=CHROME_CO, timeout=30000).close()
    except Exception:  # noqa: BLE001 - mọi lỗi mở Chrome đều là TRUOT, không cần phân loại
        return "khong_mo_duoc"
    return None


def kiem_duong_dan(ctx):
    ok, ly = chung.kiem_duong(ctx["goc"])
    return None if ok else ly


KIEM = {"python": kiem_python, "chrome": kiem_chrome, "claude": kiem_claude, "du_lieu": kiem_du_lieu,
        "cong_web": kiem_cong_web, "playwright_chrome": kiem_playwright_chrome, "duong_dan_co_dau": kiem_duong_dan}


def chay(env=None, goc=None, ghi=sys.stdout.write):
    """Trả số bước TRUOT."""
    env = os.environ if env is None else env
    ctx = {"chrome": chung.duong_chrome(env), "du_lieu": chung.thu_muc_du_lieu(env), "cong": int(env.get("ZALOBOT_CONG") or 8780),
           "goc": str(goc or Path(__file__).resolve().parents[2])}
    hong = 0
    for b in BUOC:
        loi = KIEM[b](ctx)
        hong += loi is not None
        ghi("PASS " + b + "\n" if loi is None else "TRUOT " + b + " " + re.sub(r"[^\w.-]", "_", loi) + "\n")
    return hong
