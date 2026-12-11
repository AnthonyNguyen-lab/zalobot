"""Đ2-13: dọn tiến trình mồ côi (khớp CẢ BA: dòng lệnh claude/run.py mcp, cwd dưới thư mục nhóm, giờ bắt đầu khớp bản ghi)."""

import json
import os
import subprocess
import sys
import threading
import time

from tests.helpers import tam
from zalobot.nao import claude
from zalobot.nao.giao_dien import LoVao
from zalobot.nen import chung

NGU = "import time\ntime.sleep(60)\n"


def tao_claude(d, py):
    """Tệp chạy giả mà dòng lệnh của tiến trình có tên claude (giống claude thật: <trình chạy> <đường>/claude)."""
    (d / "claude").write_text(py)
    sh = d / "cl"
    sh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{d / "claude"}" "$@"\n')
    sh.chmod(0o755)
    return sh


def co_song(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def lo(cwd, han=60):
    return LoVao(khoi="a", cwd=str(cwd), quyen=("tl",), model="haiku", mcp_config="/m", he_thong="/h", han_gio=han, ma_lo="L")


def cho(dk, giay=10):
    han = time.time() + giay
    while time.time() < han and not dk():
        time.sleep(0.05)
    return dk()


def bat_dau_chay_dang_do(d):
    """Một Claude chạy lô thật (claude giả ngủ) rồi 'chết đột ngột': trả (so_ghi, thư mục nhóm, luồng)."""
    nhom = d / "nhom" / "G1"
    nhom.mkdir(parents=True)
    so_ghi = d / "tien-trinh.json"
    bo = claude.Claude(env={**os.environ, "ZALOBOT_CLAUDE": str(tao_claude(d, NGU))}, so_ghi=so_ghi)
    t = threading.Thread(target=lambda: bo.chay_lo(lo(nhom)), daemon=True)
    t.start()
    assert cho(lambda: so_ghi.exists() and json.loads(so_ghi.read_text()))
    pid = json.loads(so_ghi.read_text())[0]["pid"]
    assert cho(lambda: claude.la_lenh_cua_bot((claude.doc_tien_trinh(pid) or ("", [], ""))[1]))  # đợi sh exec xong sang claude giả
    return so_ghi, d / "nhom", t, bo


def test_d2_13_mo_coi_khop_ca_ba_dieu_kien_bi_dung():
    d = tam()
    so_ghi, thu_muc_nhom, t, bo = bat_dau_chay_dang_do(d)
    pid = json.loads(so_ghi.read_text())[0]["pid"]
    kq = claude.Claude(so_ghi=so_ghi).don_mo_coi(thu_muc_nhom)  # lần khởi động sau
    assert kq == [pid]
    t.join(10)
    assert not co_song(pid) and json.loads(so_ghi.read_text()) == []


def test_d2_13_cwd_ngoai_thu_muc_nhom_khong_bi_giet():
    d = tam()
    so_ghi, _, t, bo = bat_dau_chay_dang_do(d)
    pid = json.loads(so_ghi.read_text())[0]["pid"]
    assert claude.Claude(so_ghi=so_ghi).don_mo_coi(d / "thu-muc-khac") == []
    assert co_song(pid)
    bo.dung()
    t.join(10)


def test_d2_13_tien_trinh_gia_trung_pgid_khac_dong_lenh_khong_bi_giet():
    d = tam()
    nhom = d / "nhom" / "G1"
    nhom.mkdir(parents=True)
    gia = subprocess.Popen(["sleep", "60"], cwd=nhom, start_new_session=True)  # cùng chỗ, cùng giờ, nhưng KHÔNG phải claude/mcp
    try:
        tt = claude.doc_tien_trinh(gia.pid)
        so_ghi = d / "tien-trinh.json"
        so_ghi.write_text(json.dumps([{"pid": gia.pid, "bd": tt[0]}]))
        assert claude.Claude(so_ghi=so_ghi).don_mo_coi(d / "nhom") == [] and gia.poll() is None
    finally:
        chung.giet_nhom(gia.pid)
        gia.wait()


def test_d2_13_gio_bat_dau_khac_ban_ghi_thi_la_tien_trinh_khac_khong_giet():
    d = tam()
    so_ghi, thu_muc_nhom, t, bo = bat_dau_chay_dang_do(d)
    ds = json.loads(so_ghi.read_text())
    ds[0]["bd"] = "Mon Jan  1 00:00:00 2001"
    so_ghi.write_text(json.dumps(ds))
    assert claude.Claude(so_ghi=so_ghi).don_mo_coi(thu_muc_nhom) == [] and co_song(ds[0]["pid"])
    bo.dung()
    t.join(10)


def test_d2_13_khong_mo_coi_theo_pgid_ke_ca_sau_luot_thanh_cong():
    d = tam()
    nhom = d / "nhom"
    nhom.mkdir()
    py = ("import json, subprocess, sys\n"
          f"c = subprocess.Popen(['sleep', '60'], stdin=-3, stdout=-3, stderr=-3)\nopen({str(d / 'con')!r}, 'w').write(str(c.pid))\n"
          "print(json.dumps({'type': 'result', 'result': 'xong', 'session_id': 'S'}))\n")
    bo = claude.Claude(env={**os.environ, "ZALOBOT_CLAUDE": str(tao_claude(d, py))}, so_ghi=d / "tien-trinh.json")
    kq = bo.chay_lo(lo(nhom))
    con = int((d / "con").read_text())
    assert kq.loai == "ok" and cho(lambda: not co_song(con)) and json.loads((d / "tien-trinh.json").read_text()) == []


def test_d2_13_mo_coi_duong_dan_co_hai_khoang_trang_van_bi_dung():
    d = tam() / "thu muc co hai khoang"  # '.../thu muc co hai khoang/claude': split() cũ chỉ thấy 'thu' 'muc' và bỏ sót
    d.mkdir()
    so_ghi, thu_muc_nhom, t, bo = bat_dau_chay_dang_do(d)
    pid = json.loads(so_ghi.read_text())[0]["pid"]
    dt = cho(lambda: claude.doc_tien_trinh(pid))  # ps có thể chưa thấy tiến trình ngay (chạy song song): đợi tới khi đọc được
    assert dt and claude.la_lenh_cua_bot(dt[1]) and any(" " in x for x in dt[1])
    assert claude.Claude(so_ghi=so_ghi).don_mo_coi(thu_muc_nhom) == [pid]
    t.join(10)
    assert not co_song(pid)
