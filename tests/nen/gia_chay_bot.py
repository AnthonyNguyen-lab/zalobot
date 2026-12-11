"""Tiến trình con cho test_d2_t10: chạy run.chay_bot() thật với Chrome giả và máy-giữ-thức giả (chỉ ghi dấu ra tệp)."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["GIA_REPO"])
import run  # noqa: E402
from zalobot.zalo import cau  # noqa: E402

D = Path(os.environ["GIA_DAU"])


class ChromeGia(cau.FakeBridge):
    def start(self):
        (D / "chrome-chay").write_text("1")
        return self

    def stop(self):
        time.sleep(0.6)  # dọn dẹp mất thời gian: tín hiệu thứ hai tới giữa chừng
        (D / "chrome-dung").write_text("1")

    def mo_quan_ly(self, cong, kho, **_):
        with open(D / "quan-ly", "a") as f:
            f.write("%d\n" % cong)

    def dua_len_truoc(self):
        with open(D / "zalo-len", "a") as f:
            f.write("1\n")


class GiuGia:
    def dung(self):
        (D / "giu-dung").write_text("1")


class NaoGia:
    ten = "gia"
    kha_nang = frozenset()

    def __init__(self, *a, **k):
        pass

    def kiem_dang_nhap(self):
        return True

    def don_mo_coi(self, *a):
        (D / "mo-coi").write_text(str(a[0]))
        return []

    def dung(self):
        pass


run.trinh_duyet.TrinhDuyet = lambda thu_muc: ChromeGia("1000")
run.chung.giu_may_thuc = lambda *a, **k: GiuGia()
run.claude.Claude = NaoGia
if os.environ.get("GIA_CHAU"):  # một tiến trình cháu tách phiên (như claude): --tat phải dọn cả nó
    import subprocess

    c = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(120)"], start_new_session=True)
    (D / "chau").write_text(str(c.pid))
if os.environ.get("GIA_TREO"):  # vòng chính treo: bot không phản hồi lệnh tắt
    def _treo(self):
        (D / "treo").write_text("1")
        time.sleep(120)

    run.dieu_hanh.DieuHanh.nhip = _treo
(D / "san-sang").write_text("1")
sys.exit(run.chay_bot())
