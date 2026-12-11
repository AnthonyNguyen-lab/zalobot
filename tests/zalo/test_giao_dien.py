"""Giao diện cầu (Bridge): FakeBridge phải tuân đúng hợp đồng mà vòng bot dùng."""

import inspect

import pytest

from tests.helpers import khung_tin, tin_json
from zalobot.zalo import cau


def test_d1_06_fake_co_du_ham_cua_bridge():
    ten = {n for n, f in inspect.getmembers(cau.Bridge, inspect.isfunction) if not n.startswith("_")}
    assert ten <= {n for n, _ in inspect.getmembers(cau.FakeBridge, inspect.isfunction)}


def test_d1_06_send_nhan_cli_msg_id_tu_ngoai():
    b = cau.FakeBridge()
    assert b.send("2000", "hi", False, 12345) == "12345"
    assert b.da_gui == [("2000", "hi", False, 12345)]


def test_d1_06_send_hong_nem_loi_an_toan():
    b = cau.FakeBridge()
    b.hong = True
    with pytest.raises(cau.UnsafeSendError):
        b.send("1", "x", False, 1)


def test_fetch_new_rut_het_va_khong_lap():
    b = cau.FakeBridge("1000")
    b.nap_khung([{"chu": khung_tin([tin_json("a"), tin_json("b")])}])
    assert [t["msg_id"] for t in b.fetch_new()] == ["a", "b"] and b.fetch_new() == []


def test_health_co_ket_noi_va_phien():
    h = cau.FakeBridge().health()
    assert h["ket_noi"] in ("song", "mat") and h["phien"] in ("dang_nhap", "dang_xuat", "doi_nick")


def test_d1_13_chia_tin_gioi_han_nho_hon_1():
    for g in (0, -1):
        with pytest.raises(ValueError):
            cau.chia_tin("abc", g)


def test_d1_13_chia_tin_tinh_chat():
    import random

    rnd = random.Random(3)
    for _ in range(300):
        chu = "".join(rnd.choice("ab  \n.é") for _ in range(rnd.randrange(0, 60)))
        g = rnd.randrange(1, 12)
        ps = cau.chia_tin(chu, g)
        assert all(1 <= len(p) <= g and p.strip() for p in ps)
        assert "".join("".join(ps).split()) == "".join(chu.split())


def test_bridge_goc_khong_gui_duoc():
    with pytest.raises(NotImplementedError):
        cau.Bridge().send("1", "x", False, 1)
