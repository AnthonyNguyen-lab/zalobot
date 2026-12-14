"""Test của ZaloBot. Tệp này bật luôn GUARD CẤM CỬA SỔ THẬT (admin #16f441).

Vì sao không dùng conftest.py: bộ chấm (kiem/pytest.py) cấm conftest.py trong repo (CAM_TEP) và chạy
pytest với --noconftest, nên guard nằm ở đây — mọi test dưới tests/ đều import gói này trước khi chạy.

Guard bật khi import, trừ khi đặt ZB_CHO_CUA_SO=1 (đo tay, muốn nhìn thấy cửa sổ):
  a) Playwright luôn headless: BrowserType.launch, BrowserType.launch_persistent_context, và
     tuy_chon_chrome của zalobot.zalo.trinh_duyet.
  b) chung.mo_thu_muc / chung.dua_app_len thay bằng hàm ghi lại: không mở Finder, không giành focus.
  c) subprocess.Popen/run/call/check_output gọi open, /usr/bin/open, osascript, explorer -> AssertionError;
     os.startfile bị chặn hẳn.

Hàm gốc để trong GOC cho test nào cần tự kiểm riêng; DA_GOI là nhật ký lời gọi, BI_CHAN là lệnh đã bị chặn.
"""

import os
import subprocess
import sys

BAT = os.environ.get("ZB_CHO_CUA_SO") != "1"

# Chỉ xét phần tử ĐẦU của lệnh (basename) nên không bắt nhầm chữ "open" nằm giữa dòng lệnh.
TEN_LENH_CAM = ("open", "osascript", "explorer", "explorer.exe")

GOC = {}  # tên -> hàm gốc
DA_GOI = {"mo_thu_muc": [], "dua_app_len": []}  # lời gọi đã ghi lại (không mở gì)
BI_CHAN = []  # lệnh đã bị chặn


def dat_lai():
    """Xoá nhật ký lời gọi và lệnh bị chặn (test cần đếm thì gọi ở đầu test)."""
    for v in DA_GOI.values():
        v.clear()
    del BI_CHAN[:]


def ten_lenh(lenh):
    """Tên chương trình của một lời gọi subprocess (chuỗi hoặc danh sách)."""
    if isinstance(lenh, (str, bytes, os.PathLike)):
        s = os.fsdecode(lenh).strip()
        return os.path.basename(s.split()[0]) if s else ""
    if isinstance(lenh, (list, tuple)) and lenh:
        return os.path.basename(os.fsdecode(lenh[0]))
    return ""


def kiem_lenh(lenh, ham):
    """Ném AssertionError nếu lệnh mở cửa sổ / chiếm màn hình."""
    ten = ten_lenh(lenh)
    if ten in TEN_LENH_CAM:
        BI_CHAN.append("%s: %r" % (ham, lenh))
        raise AssertionError(
            "Test bị cấm mở cửa sổ thật (%s gọi %r). Đặt ZB_CHO_CUA_SO=1 nếu thật sự cần, "
            "hoặc monkeypatch riêng chỗ gọi." % (ham, ten))


def boc_lanh(ten_ham, goc):
    """Bọc một hàm subprocess: chặn lệnh xấu, còn lại chuyển tiếp nguyên vẹn."""

    def boc(lenh, *a, **k):
        kiem_lenh(lenh, ten_ham)
        return goc(lenh, *a, **k)

    boc.__name__ = ten_ham
    boc.goc = goc
    return boc


CHUOI_KHOA_GIA = ("--use-mock-keychain", "--password-store=basic")  # Chrome của test không chạm chuỗi khoá thật


def boc_headless(goc):
    """Bọc launch / launch_persistent_context: ép headless, giữ nguyên mọi tham số khác."""

    def boc(self, *a, **k):
        k["headless"] = True
        args = list(k.get("args") or [])
        k["args"] = args + [x for x in CHUOI_KHOA_GIA if x not in args]
        return goc(self, *a, **k)

    boc.__name__ = getattr(goc, "__name__", "boc")
    boc.goc = goc
    return boc


def ghi_lai(ten):
    """Thay cho mo_thu_muc / dua_app_len: ghi lại, không mở gì, không giành focus."""

    def thay(*a, **k):
        DA_GOI[ten].append((a, k))
        return None

    thay.__name__ = ten
    return thay


def _startfile_cam(duong, *a, **k):
    BI_CHAN.append("os.startfile: %r" % (duong,))
    raise AssertionError("Test bị cấm mở cửa sổ thật (os.startfile %r)." % (duong,))


def bat_guard():
    """Bật guard (gọi khi import; gọi lại được, không bọc hai lớp)."""
    if not BAT:
        return
    if sys.platform == "win32":  # nạp asyncio TRƯỚC khi thay Popen: windows_utils kế thừa subprocess.Popen, thay xong mới nạp thì TypeError (tiến trình con của test Job vỡ)
        import asyncio  # noqa: F401
        import asyncio.windows_events  # noqa: F401
        import asyncio.windows_utils  # noqa: F401
    from zalobot.nen import chung
    from zalobot.zalo import trinh_duyet as td

    for ten in ("Popen", "run", "call", "check_output"):
        goc = getattr(subprocess, ten)
        goc = getattr(goc, "goc", goc)
        GOC["subprocess." + ten] = goc
        setattr(subprocess, ten, boc_lanh("subprocess." + ten, goc))

    goc_startfile = getattr(os, "startfile", None)
    GOC["os.startfile"] = getattr(goc_startfile, "goc", goc_startfile)
    os.startfile = _startfile_cam  # noqa: S606 (không bao giờ chạy: đã bị thay)

    for ten in ("mo_thu_muc", "dua_app_len"):
        goc = getattr(chung, ten)
        goc = getattr(goc, "goc", goc)
        GOC[ten] = goc
        setattr(chung, ten, ghi_lai(ten))

    goc_tuy_chon = getattr(td.tuy_chon_chrome, "goc", td.tuy_chon_chrome)
    GOC["tuy_chon_chrome"] = goc_tuy_chon

    def tuy_chon_headless(*a, **k):
        return {**goc_tuy_chon(*a, **k), "headless": True}

    tuy_chon_headless.goc = goc_tuy_chon
    td.tuy_chon_chrome = tuy_chon_headless

    try:
        from playwright.sync_api import BrowserType
    except ImportError:  # máy chưa cài Playwright: các test Chrome tự skip
        return
    for ten in ("launch", "launch_persistent_context"):
        goc = getattr(BrowserType, ten)
        goc = getattr(goc, "goc", goc)
        GOC["BrowserType." + ten] = goc
        setattr(BrowserType, ten, boc_headless(goc))


bat_guard()
