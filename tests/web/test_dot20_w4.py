"""Đợt 20 W4: POST /api/tat-bot. Hàm sinh thật được thay bằng hàm giả; phần tắt thật đo ở tools/do_tat_bot.py."""

import threading
import time

from tests.web.test_api_dot2 import goi, may  # noqa: F401  (fixture)
from zalobot.loi import doi_ban


def _doi(cond, han=3.0):
    t = time.time() + han
    while time.time() < t and not cond():
        time.sleep(0.02)
    return cond()


def test_20_w4_khong_cookie_hoac_sai_origin_403(may, monkeypatch):
    cong, ck, app = may
    goi_ra = []
    monkeypatch.setattr(doi_ban, "sinh_tach", lambda *a, **k: goi_ra.append(a))
    assert goi(cong, None, "POST", "/api/tat-bot")[0] in (401, 403)
    assert goi(cong, ck, "POST", "/api/tat-bot", origin=False)[0] == 403
    time.sleep(0.6)
    assert goi_ra == []


def test_20_w4_dang_cap_nhat_409_khong_sinh(may, monkeypatch):
    cong, ck, app = may
    goi_ra = []
    monkeypatch.setattr(doi_ban, "sinh_tach", lambda *a, **k: goi_ra.append(a))
    doi_ban.cua_app(app).dang_chay = True
    st, r = goi(cong, ck, "POST", "/api/tat-bot")
    assert st == 409 and "cập nhật" in r["loi"]
    time.sleep(0.6)
    assert goi_ra == []


def test_20_w4_200_roi_sinh_dung_1_lan_run_py_tat(may, monkeypatch):
    cong, ck, app = may
    goi_ra = []
    monkeypatch.setattr(doi_ban, "sinh_tach", lambda *a, **k: goi_ra.append(a))
    da_tat = []
    app.dung_bot = lambda: da_tat.append(1)
    st, r = goi(cong, ck, "POST", "/api/tat-bot")
    assert (st, r) == (200, {"ok": True})
    assert _doi(lambda: goi_ra)
    time.sleep(0.5)
    assert len(goi_ra) == 1
    argv = goi_ra[0][1]
    assert argv[-2:][1] == "--tat" and argv[-2].endswith("run.py")
    assert da_tat == []  # không đặt cờ tắt từ luồng web: chỉ đi đường --tat


def test_20_w4_dung_chung_ham_sinh_voi_doi_ban():
    import inspect
    assert "sinh_tach(" in inspect.getsource(doi_ban.sinh_doi_ban)
    assert "sinh_tach" in inspect.getsource(doi_ban.tat_bot_tu_web)
