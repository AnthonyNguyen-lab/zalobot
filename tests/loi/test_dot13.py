"""Đợt 13: số phiên bản (13-1), mở lại Chrome ngầm (13-2), luật 120 giây (13-3), nhớ chỗ đang làm (13-4)."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from tests.helpers import tam
from tests.web.test_may_chu import May
from zalobot import __version__
from zalobot.loi import chay, db as kho
from zalobot.nen import mac, trang_thai, windows
from zalobot.zalo import cau, trinh_duyet as td

GOC = Path(__file__).resolve().parents[2]


def test_13_1_phien_ban_in_mot_dong_khong_dung_du_lieu():
    d = tam() / "du-lieu"
    r = subprocess.run([sys.executable, str(GOC / "run.py"), "--phien-ban"], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "ZALOBOT_DU_LIEU": str(d), "PYTHONIOENCODING": "utf-8"})
    assert (r.returncode, r.stdout) == (0, f"ZaloBot v{__version__}\n") and not d.exists()
    assert re.fullmatch(r"0\.\d+\.\d+", __version__)


def test_13_1_state_co_so_ban_va_trang_hien_o_chan_thanh_ben():
    m = May()
    try:
        ck, _ = m.dang_nhap()
        assert json.loads(m.goi("GET", "/api/state", ck)[2])["phien_ban"] == __version__
    finally:
        m.dung()
    assert 'id="sb-ban"' in (GOC / "zalobot/web/index.html").read_text(encoding="utf-8")
    assert '$("#sb-ban").textContent = "v" + S.phien_ban' in (GOC / "zalobot/web/app.js").read_text(encoding="utf-8")


def test_13_1_mot_nguon_so_ban_va_tai_lieu_co_lich_su():
    tep = [GOC / "run.py", *(p for t in ("zalobot", "tests", "tools") for p in (GOC / t).rglob("*") if p.suffix in (".py", ".js", ".html", ".css"))]
    co = [p.relative_to(GOC).as_posix() for p in tep if "vendor" not in p.parts and __version__ in p.read_text(encoding="utf-8")]
    assert co == ["zalobot/__init__.py"]
    for ten in ("README.md", "CAI-DAT.md"):
        muc = (GOC / ten).read_text(encoding="utf-8").split("## Lịch sử phiên bản")[1].split("\n## ")[0]
        assert re.findall(r"(?m)^\| v([\d.]+) \|", muc) == [__version__, "0.11.1", "0.11.0", "0.10.3", "0.10.2", "0.10.1", "0.10.0", "0.9.0", "0.8.0", "0.7.0", "0.6.0", "0.5.0", "0.4.1", "0.4.0", "0.3.0", "0.2.1", "0.2.0", "0.1.0"], ten
        assert "--phien-ban" in muc
        so = [tuple(int(x) for x in v.split(".")) for v in re.findall(r"(?m)^\| v([\d.]+) \|", muc)]
        assert so == sorted(so, reverse=True) and (0, 10, 0) > (0, 9, 0), ten  # so theo số, không theo chữ (mười mới hơn chín)


class Dong:
    t = 1000.0

    def __call__(self):
        return self.t


def tao():
    d = tam()
    db, tt, cb, dong = kho.DB(d / "a.db"), trang_thai.TrangThai(d / "STATUS"), cau.FakeBridge(), Dong()
    bot = chay.Bot(db, cb, tt, dong)
    bot.kiem_tra()
    return bot, db, tt, cb, dong


def chet(bot, cb):
    cb.kn = "mat"
    cb.alive = lambda: False
    goc = cau.FakeBridge.reopen

    def mo():
        cb.alive = lambda: True
        return goc(cb)

    cb.reopen = mo
    return bot.kiem_tra()


def test_13_2_mo_lai_dat_co_nen_va_tab_quan_ly_mo_nen():
    bot, db, tt, cb, dong = tao()
    goi = []
    bot.mo_quan_ly = lambda nen=False: goi.append(nen)
    assert chet(bot, cb) == "da_mo_lai" and db.kv_lay("yeu_cau_mo_quan_ly") == "nen"
    bot.lam_yeu_cau()
    db.kv_dat("yeu_cau_mo_quan_ly", 1)  # bấm biểu tượng
    bot.lam_yeu_cau()
    assert goi == [True, False]


def test_13_2_bam_bieu_tuong_luc_chrome_vua_dong_thi_giu_co_va_hien_sau_khi_mo_lai():
    bot, db, tt, cb, dong = tao()
    goi = []
    bot.mo_quan_ly = lambda nen=False: goi.append(nen)
    cb.alive = lambda: False
    db.kv_dat("yeu_cau_mo_quan_ly", 1)
    bot.lam_yeu_cau()
    assert goi == [] and db.kv_lay("yeu_cau_mo_quan_ly")  # không mất lệnh
    assert chet(bot, cb) == "da_mo_lai" and db.kv_lay("yeu_cau_mo_quan_ly") != "nen"
    bot.lam_yeu_cau()
    assert goi == [False]


def test_13_2_reopen_cua_cau_that_mo_ngam(monkeypatch):
    t = td.TrinhDuyet(tam(), chrome="x")
    goi = []
    monkeypatch.setattr(t, "start", lambda nen=False: goi.append(nen))
    t.reopen()
    assert goi == [True]


def test_13_2_tra_focus_chi_khi_app_dung_truoc_la_cua_bot():
    da = []
    for truoc, mong in ((500, [7]), (9, []), (7, [])):  # 500: Chrome của bot; 9: admin đã sang app khác; 7: vẫn app cũ
        da.clear()
        mac.tra_focus(7, truoc=lambda t=truoc: t, cay=lambda _: [100, 500], kich=da.append)
        assert da == mong, truoc

    class U:
        def __init__(self, dang):
            self.dang, self.dat = dang, []

        def GetForegroundWindow(self):
            return self.dang

        def SetForegroundWindow(self, h):
            self.dat.append(h)

    u, v = U(500), U(7)
    windows.tra_focus(7, u)
    windows.tra_focus(7, v)
    windows.tra_focus(0, u)
    assert u.dat == [7] and v.dat == []


def test_13_3_chrome_song_lau_chet_khong_tinh_luot():
    bot, db, tt, cb, dong = tao()
    for _ in range(8):  # admin đóng cửa sổ 8 lần, mỗi lần Chrome đã chạy hơn 120 giây
        dong.t += chay.SONG_TOI_THIEU + 1
        assert chet(bot, cb) == "da_mo_lai"
        bot.kiem_tra()
    assert bot.cac_lan_chet == [] and tt.lay("mo_lai", "") == ""
    assert "dong cua so: mo lai Chrome ngam (khong tinh luot)" in (tt.duong).read_text(encoding="utf-8")


def test_13_3_chet_don_van_bi_tran_3_luot_trong_10_phut():
    assert chay.SONG_TOI_THIEU == 120
    bot, db, tt, cb, dong = tao()
    ket = []
    for _ in range(4):
        dong.t += 119
        ket.append(chet(bot, cb))
        bot.kiem_tra()
    assert ket == ["da_mo_lai"] * 3 + ["het_luot"] and tt.lay("mo_lai") == "het_luot"
    assert "(tinh luot 3/3)" in tt.duong.read_text(encoding="utf-8")


def test_13_4_url_quan_ly_khong_bao_gio_co_ma():
    class Tab:
        def __init__(self, url):
            self.url = url

        def is_closed(self):
            return False

    t = td.TrinhDuyet(tam(), chrome="x")
    t._goc = "http://127.0.0.1:8780/"
    for vao, ra in (("http://127.0.0.1:8780/?t=ma-gia#nhom", "http://127.0.0.1:8780/#nhom"),
                    ("http://127.0.0.1:8780/#luat?t=ma-gia", "http://127.0.0.1:8780/#luat"),
                    ("http://127.0.0.1:8780/?t=ma-gia", "http://127.0.0.1:8780/"),
                    ("https://example.invalid/#nhom", "")):
        t.qly = Tab(vao)
        assert t.url_quan_ly() == ra, vao


def test_13_4_nhip_giam_sat_luu_dia_chi_va_khong_xoa_khi_tab_da_dong():
    bot, db, tt, cb, dong = tao()
    cb.url_quan_ly = lambda: "http://127.0.0.1:1/#luat"
    bot.kiem_tra()
    cb.url_quan_ly = lambda: ""
    bot.kiem_tra()
    assert db.kv_lay("qly_url_cuoi") == "http://127.0.0.1:1/#luat"


def test_13_2_canh_ngam_chi_trong_han_va_bieu_tuong_thi_thoi_canh(monkeypatch):
    t = td.TrinhDuyet(tam(), chrome="x")
    thu, tra, kich = [], [], []
    t.page = type("P", (), {"bring_to_front": lambda self: None})()
    t._cua_so = lambda trang, tt: thu.append(tt)
    monkeypatch.setattr(td.chung, "tra_focus", tra.append)
    monkeypatch.setattr(td.chung, "dua_app_len", kich.append)
    t._ngam = (7, td.time.monotonic() + 60)
    t._canh_ngam()
    assert thu == ["minimized"] and tra == [7]
    t.dua_len_truoc()  # bấm biểu tượng: hiện cửa sổ, kích hoạt đúng Chrome của bot, thôi canh
    t._canh_ngam()
    assert thu == ["minimized", "normal"] and kich == ["x"] and t._ngam is None
    t._ngam = (7, td.time.monotonic() - 1)
    t._canh_ngam()
    assert thu == ["minimized", "normal"] and t._ngam is None


def test_13_2_dua_app_len_chi_chrome_trong_cay_cua_bot():
    da = []
    duong = {1: "/x/python", 2: "/x/node", 3: "/A/Google Chrome", 4: "/A/Google Chrome Helper (GPU)"}
    mac.dua_app_len("/Applications/G.app/Contents/MacOS/Google Chrome", cay=lambda _: [1, 2, 3, 4], duong=duong.get, kich=da.append)
    assert da == [3]
    if sys.platform == "darwin":
        assert os.path.basename(mac._duong_pid(os.getpid())).lower().startswith("python")


def test_13_het_luot_xoa_co_nho_mo():
    bot, db, tt, cb, dong = tao()
    db.kv_dat("yeu_cau_mo_quan_ly", 1)
    db.kv_dat("yeu_cau_mo_cua_so", 1)
    assert bot._het_luot("thu") == "het_luot"
    assert not db.kv_lay("yeu_cau_mo_quan_ly") and not db.kv_lay("yeu_cau_mo_cua_so")
