"""Đợt 8b trên mac: ZaloBot.app (8b-1), bấm biểu tượng (8b-2), không quarantine (8b-3), không lộ link (8b-4), tắt bot (8b-6)."""

import json
import os
import plistlib
import shutil
import subprocess
import sys
import time
import unicodedata

import pytest

from tests.helpers import tam
from tests.nen.bo_8b import NEN, REPO, ban_chay, bat_bot, cho, db_toan_ven, ghi_moc, moi_truong, run_py
from zalobot.nen import chung, kenh, mac

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="đợt 8b phần mac (Windows: test_8b_windows.py)")


def _cai_gia(ten="Thư mục cài có dấu cách"):
    """Thư mục cài giả: .venv/bin/python là script ghi lại đối số."""
    goc = tam() / ten / unicodedata.normalize("NFD", "ZaloBot bản Việt")
    (goc / ".venv" / "bin").mkdir(parents=True)
    py = goc / ".venv" / "bin" / "python"
    py.write_text('#!/bin/sh\nprintf "%s\\n" "$@" "$PWD" > "$(dirname "$0")/goi.txt"\n')
    py.chmod(0o755)
    (goc / "run.py").write_text("")
    return goc


def _nfc(ds):
    return sorted(unicodedata.normalize("NFC", p.name) for p in ds)


def test_8b_1_12_4_hai_app_dung_thu_muc_cai_info_plist_hop_le_hinh_that_chay_lai_khong_trung():
    goc, apps = _cai_gia(), tam() / "Applications"
    shutil.copytree(REPO / "bieu-tuong", goc / "bieu-tuong")
    mac.tao_app(apps, goc, {"PATH": "/usr/bin:/bin:/opt/x y/bin"})
    ds = mac.tao_app(apps, goc, {"PATH": "/usr/bin:/bin"})
    assert _nfc(apps.iterdir()) == ["Zalo Quản lý.app", "ZaloBot.app"]
    ma, hinh_da_thay = set(), set()
    for app, co in zip(ds, ("--mo-zalo", "--mo-web")):
        plist = app / "Contents" / "Info.plist"
        assert subprocess.run(["/usr/bin/plutil", "-lint", str(plist)], capture_output=True).returncode == 0
        tt = plistlib.loads(plist.read_bytes())
        ma.add(tt["CFBundleIdentifier"])
        chay = app / "Contents" / "MacOS" / tt["CFBundleExecutable"]
        assert os.access(chay, os.X_OK) and tt["CFBundlePackageType"] == "APPL"
        hinh = app / "Contents" / "Resources" / tt["CFBundleIconFile"]
        hinh_da_thay.add(hinh.read_bytes())
        ra = tam() / "x.iconset"  # iconutil đọc được thì .icns hợp lệ
        assert subprocess.run(["/usr/bin/iconutil", "-c", "iconset", str(hinh), "-o", str(ra)], capture_output=True).returncode == 0
        assert list(ra.glob("*.png"))
        assert subprocess.run([str(chay)], env={}, timeout=20).returncode == 0  # chạy script thật: đường có dấu, có cách
        goi = (goc / ".venv" / "bin" / "goi.txt").read_text(encoding="utf-8").splitlines()
        assert goi[0] == str(goc / "run.py") and goi[1] == co
        assert os.path.samefile(goi[2], goc)
    assert len(ma) == 2 and len(hinh_da_thay) == 2


@pytest.mark.parametrize("bien", [False, True], ids=["Applications", "ZALOBOT_THU_MUC_LOI_TAT"])
def test_8b_1_12_4_tao_loi_tat_tren_mac_dung_noi(monkeypatch, capsys, bien):
    import run

    goc, nha, khac = _cai_gia(), tam(), tam() / "nơi khác"
    monkeypatch.setattr(run, "__file__", str(goc / "run.py"))
    monkeypatch.setenv("HOME", str(nha))
    monkeypatch.delenv("ZALOBOT_THU_MUC_LOI_TAT", raising=False)
    if bien:
        monkeypatch.setenv("ZALOBOT_THU_MUC_LOI_TAT", str(khac))
    noi = khac if bien else nha / "Applications"
    assert run.main(["--tao-loi-tat"]) == 0
    assert _nfc(noi.iterdir()) == ["Zalo Quản lý.app", "ZaloBot.app"] and (nha / "Applications").exists() is (not bien)
    assert capsys.readouterr().out.count("Đã tạo ") == 2
    assert str(goc.resolve() / "run.py") in (noi / "ZaloBot.app" / "Contents" / "MacOS" / "ZaloBot").read_text(encoding="utf-8")


def test_8b_3_8b_4_app_tao_tai_cho_khong_quarantine_khong_chua_link_hay_bi_mat():
    goc = _cai_gia()
    shutil.copytree(REPO / "bieu-tuong", goc / "bieu-tuong")
    for app in mac.tao_app(tam(), goc, {"PATH": "/usr/bin", "ANTHROPIC_API_KEY": "sk-bi-mat", "ZALOBOT_CONG": "8781"}):
        for p in [app, *app.rglob("*")]:
            r = subprocess.run(["/usr/bin/xattr", str(p)], capture_output=True, text=True)
            assert "com.apple.quarantine" not in r.stdout, p
            if p.is_file():
                s = p.read_bytes()
                assert b"?t=" not in s and b"sk-bi-mat" not in s and b"ANTHROPIC" not in s


def _trinh_duyet_gia(d):
    """BROWSER giả: ghi link nhận được vào tệp thay vì mở trình duyệt."""
    s = d / "mo.sh"
    s.write_text('#!/bin/sh\necho "$1" >> "%s"\n' % (d / "link.txt"))
    s.chmod(0o755)
    return str(s) + " %s"


def _mo_web(d, env):
    return subprocess.run([sys.executable, str(NEN / "gia_mo_web.py")], env=env, cwd=str(d), capture_output=True, text=True,
                          encoding="utf-8", timeout=60)


def _dong(f):
    return f.read_text(encoding="utf-8").split() if f.exists() else []


def test_8b_2_12_1_bam_bieu_tuong_bot_tat_thi_bat_nen_dang_chay_thi_chi_gui_lenh_khong_mo_trinh_duyet():
    d, env = moi_truong()
    env["BROWSER"] = _trinh_duyet_gia(d)
    try:
        r1 = _mo_web(d, env)
        assert r1.returncode == 0, r1.stderr + (d / "dl" / "bot.log").read_text()[-600:]
        pid = ban_chay(d)["pid"]
        assert os.getpgid(pid) == pid and os.getsid(pid) == pid  # tiến trình nền tách phiên, lệnh mở web đã thoát mà bot còn sống
        assert chung.dang_chay(d / "dl")
        assert cho(lambda: len(_dong(d / "quan-ly")) >= 1, 10)  # bot tự mở tab quản lý khi bật
        time.sleep(1.5)  # cho lệnh của lần bấm đầu được làm xong
        da = len(_dong(d / "quan-ly"))
        r2 = _mo_web(d, env)
        assert r2.returncode == 0 and ban_chay(d)["pid"] == pid  # không bật bot thứ hai
        assert cho(lambda: len(_dong(d / "quan-ly")) == da + 1, 5) and not _dong(d / "zalo-len")
        assert set(_dong(d / "quan-ly")) == {str(ban_chay(d)["cong"])}
        r_zalo = subprocess.run([sys.executable, str(NEN / "gia_mo_web.py"), "--mo-zalo"], env=env, cwd=str(d), capture_output=True,
                                text=True, encoding="utf-8", timeout=60)
        assert r_zalo.returncode == 0 and ban_chay(d)["pid"] == pid and cho(lambda: len(_dong(d / "zalo-len")) == 1, 5)
        assert len(_dong(d / "quan-ly")) == da + 1  # biểu tượng ZaloBot không mở trang quản lý
        assert not (d / "link.txt").exists()  # 12-1: không gọi trình duyệt của admin
        # 8b-4: link không in ra, không vào log
        for chu in (r1.stdout, r1.stderr, r2.stdout, r2.stderr, r_zalo.stdout, (d / "dl" / "bot.log").read_text(encoding="utf-8")):
            assert "?t=" not in chu
        assert (d / "dl" / "bot.log").stat().st_mode & 0o077 == 0 and (d / "dl" / "bot.json").stat().st_mode & 0o077 == 0
        # 12-5: sai thẻ bị từ chối, lệnh lạ ok=false, bot không làm gì
        ban = ban_chay(d)
        assert json.loads(kenh.goi(ban["kenh"], "s" * 32, {"lenh": "quan_ly"}, 5)) == {"loi": "tu_choi"}
        for la in ("xoa", None, ["zalo"], ""):
            assert json.loads(kenh.goi(ban["kenh"], ban["the"], {"lenh": la}, 5)) == {"ok": False}, la
        time.sleep(1)
        assert len(_dong(d / "quan-ly")) == da + 1 and len(_dong(d / "zalo-len")) == 1
        # bản thứ hai chạy tay trên cùng thư mục dữ liệu: từ chối, không đụng bản đang chạy
        r3 = subprocess.run([sys.executable, str(NEN / "gia_chay_bot.py")], env=env, cwd=str(d), capture_output=True, timeout=30)
        assert r3.returncode == 3 and ban_chay(d)["pid"] == pid
    finally:
        run_py(env, "--tat")


def test_12_5_kenh_chi_dat_co_khong_cham_chrome():
    """Bộ xử lý chạy ở luồng kênh: chỉ được đặt cờ (Playwright chỉ dùng ở luồng chính)."""
    import threading

    import run

    co, tat = [], threading.Event()
    duong, the, dung = run.mo_kenh_dieu_khien(tat, co.append)
    try:
        hoi = lambda lenh: json.loads(kenh.goi(duong, the, {"lenh": lenh}, 5))
        assert hoi("zalo") == {"ok": True} and hoi("quan_ly") == {"ok": True} and hoi("la") == {"ok": False}
        assert co == ["yeu_cau_mo_cua_so", "yeu_cau_mo_quan_ly"] and not tat.is_set()
        assert hoi("tat") == {"ok": True} and tat.is_set()
    finally:
        dung.set()


def _het(pid, p=None):
    if p is not None:
        return p.poll() is not None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


@pytest.mark.parametrize("treo", [False, True], ids=["tu_don", "khong_phan_hoi"])
def test_8b_6_tat_bot_muoi_giay_sau_khong_con_tien_trinh_nao_db_toan_ven(treo):
    d, env = moi_truong(GIA_CHAU="1", **({"GIA_TREO": "1"} if treo else {}))
    p = bat_bot(d, env)
    try:
        chau = int((d / "chau").read_text())
        assert cho(lambda: (d / ("treo" if treo else "chrome-chay")).exists())
        ghi_moc(d)
        t0 = time.time()
        r = run_py(env, "--tat")
        assert r.returncode == 0, r.stderr
        assert cho(lambda: _het(p.pid, p) and _het(chau), 10 - (time.time() - t0)) and time.time() - t0 <= 10.5
        ok, kv = db_toan_ven(d)
        assert ok == "ok" and kv.get("moc_8b") == "con"
        assert not ban_chay(d) and not chung.dang_chay(d / "dl")
        assert (d / "chrome-dung").exists() is (not treo)  # tự dọn: đóng Chrome đàng hoàng; treo: cưỡng bức
    finally:
        p.poll() is None and p.kill()
        (d / "chau").exists() and mac.giet_ds([int((d / "chau").read_text())])


def test_8b_6_tat_khi_bot_khong_chay_thi_bao_va_thoat_0():
    _, env = moi_truong()
    r = run_py(env, "--tat")
    assert r.returncode == 0 and "không chạy" in r.stdout
