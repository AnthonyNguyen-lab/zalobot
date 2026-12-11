"""Guard cấm cửa sổ thật (tests/__init__.py) đang bật và chặn đúng đường (admin #16f441).

Không mở gì ở đây: mọi lời gọi đều giả, hoặc chính guard bắt.
"""

import os
import subprocess
import sys

import pytest

import tests as guard
from zalobot.nen import chung


@pytest.fixture(autouse=True)
def _sach_nhat_ky():
    guard.dat_lai()
    if not guard.BAT:
        pytest.skip("ZB_CHO_CUA_SO=1: guard cố ý tắt")


def test_guard_dang_bat_khi_import_goi_tests():
    """Guard bật ngay lúc import tests (không phải fixture), nên --noconftest của bộ chấm vẫn có guard."""
    assert guard.BAT
    assert getattr(chung.mo_thu_muc, "__name__", "") == "mo_thu_muc"
    assert guard.GOC["mo_thu_muc"] is not chung.mo_thu_muc


def test_guard_boc_ca_playwright():
    try:
        from playwright.sync_api import BrowserType
    except ImportError:
        pytest.skip("máy chưa cài Playwright")
    assert getattr(BrowserType.launch, "goc", None) is not None
    assert getattr(BrowserType.launch_persistent_context, "goc", None) is not None


def test_tuy_chon_chrome_cua_bot_la_headless():
    from zalobot.zalo import trinh_duyet as td

    o = td.tuy_chon_chrome("/x/chrome")
    assert o["headless"] is True and o["executable_path"] == "/x/chrome"
    assert guard.GOC["tuy_chon_chrome"]("/x/chrome")["headless"] is False  # hàm sản phẩm vẫn mở cửa sổ thật


def test_boc_headless_ep_headless_va_them_chuoi_khoa_gia():
    class Gia:
        def launch(self, *a, **k):
            self.nhan = k
            return "da-mo"

    g = Gia()
    assert guard.boc_headless(Gia.launch)(g, headless=False, args=["--x"], no_viewport=True) == "da-mo"
    assert g.nhan["headless"] is True and g.nhan["no_viewport"] is True
    assert g.nhan["args"][0] == "--x" and set(guard.CHUOI_KHOA_GIA) <= set(g.nhan["args"])
    g2 = Gia()  # đã có sẵn thì không thêm lần nữa
    guard.boc_headless(Gia.launch)(g2, args=["--use-mock-keychain"])
    assert g2.nhan["args"].count("--use-mock-keychain") == 1


def test_mo_thu_muc_khong_goi_open_that():
    chung.mo_thu_muc("/tmp/khong-mo-that")
    assert guard.DA_GOI["mo_thu_muc"] == [(("/tmp/khong-mo-that",), {})]
    assert guard.BI_CHAN == []  # không lệnh nào bị chặn nghĩa là cũng không lệnh nào chạy
    assert guard.GOC["mo_thu_muc"] is not chung.mo_thu_muc


def test_dua_app_len_ghi_lai_chu_khong_giang_focus():
    chung.dua_app_len("/x/chrome")
    assert guard.DA_GOI["dua_app_len"] == [(("/x/chrome",), {})]


@pytest.mark.parametrize("lenh", [
    ["open", "/tmp/x"],
    ["/usr/bin/open", "/tmp/x"],
    ["osascript", "-e", "beep"],
    ["explorer", "."],
    ["explorer.exe", "."],
])
def test_lenh_mo_cua_so_bi_chan_ca_bon_duong(lenh):
    """Cả bốn đường gọi subprocess đều phải nổ, không cái nào lọt xuống máy."""
    for ham in (subprocess.run, subprocess.call, subprocess.check_output, subprocess.Popen):
        with pytest.raises(AssertionError):
            ham(lenh)
    assert len(guard.BI_CHAN) == 4


def test_os_startfile_bi_chan():
    with pytest.raises(AssertionError):
        os.startfile("/tmp/x")  # noqa: S606
    assert guard.BI_CHAN[0].startswith("os.startfile")


def test_chuoi_lenh_mot_dong_cung_bi_chan():
    with pytest.raises(AssertionError):
        subprocess.run("open /tmp/x", shell=False)


def test_lenh_binh_thuong_van_chay_qua_guard():
    """Guard chỉ chặn lệnh mở cửa sổ: lệnh khác phải chuyển tiếp nguyên vẹn cho test dùng."""
    r = subprocess.run([sys.executable, "-c", "print('qua')"], capture_output=True, text=True)
    assert r.returncode == 0 and "qua" in r.stdout
    p = subprocess.Popen([sys.executable, "-c", "print('qua2')"], stdout=subprocess.PIPE, text=True)
    assert p.communicate()[0].strip() == "qua2" and p.returncode == 0
    assert guard.BI_CHAN == []


def test_ten_lenh_chi_xet_phan_tu_dau():
    assert guard.ten_lenh("open /tmp/x") == "open"
    assert guard.ten_lenh(["/usr/bin/open", "/tmp/x"]) == "open"
    assert guard.ten_lenh([sys.executable, "-m", "open"]) == os.path.basename(sys.executable)
    assert guard.ten_lenh([]) == "" and guard.ten_lenh("") == ""


def test_boc_lanh_chan_dung_ten_va_chuyen_tiep_lai():
    goi = []

    class R:
        returncode = 0

    def goc(lenh, *a, **k):
        goi.append(list(lenh))
        return R()

    boc = guard.boc_lanh("subprocess.run", goc)
    assert boc([sys.executable, "-c", "1"]).returncode == 0 and goi == [[sys.executable, "-c", "1"]]
    with pytest.raises(AssertionError):
        boc(["open", "/tmp/x"])
    assert goi == [[sys.executable, "-c", "1"]]  # lệnh bị chặn không tới hàm gốc


def test_dat_lai_xoa_nhat_ky():
    chung.mo_thu_muc("/tmp/a")
    guard.dat_lai()
    assert guard.DA_GOI["mo_thu_muc"] == [] and guard.BI_CHAN == []
