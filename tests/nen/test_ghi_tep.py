"""Bản sửa lỗi ghi tệp: ghi tệp bí mật không chết vì PermissionError nhất thời (Windows: tệp đang bị chương trình khác mở) và STATUS không làm sập bot."""

import os

import pytest

from tests.helpers import tam
from zalobot.loi import media
from zalobot.nen import chung, trang_thai


@pytest.fixture()
def gia_replace(monkeypatch):
    """os.replace ném PermissionError k lần rồi thành công (k=None: ném mãi). Trả danh sách số lần gọi và lần chờ."""
    st = {"k": 0, "goi": 0, "ngu": []}
    that = os.replace

    def replace(a, b):
        st["goi"] += 1
        if st["k"] is None or st["goi"] <= st["k"]:
            raise PermissionError(5, "Access is denied")
        return that(a, b)

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(chung, "ngu", st["ngu"].append)
    return st


def _con_tmp(d):
    return [p.name for p in d.iterdir() if p.name.endswith(".tmp")]


def test_ghi_bi_mat_thu_lai_roi_thanh_cong(gia_replace):
    d = tam()
    gia_replace["k"] = 4
    chung.ghi_bi_mat(d / "STATUS", "xin chao")
    assert (d / "STATUS").read_text() == "xin chao" and gia_replace["goi"] == 5 and len(gia_replace["ngu"]) == 4 and _con_tmp(d) == []


def test_ghi_bi_mat_het_lan_thi_nem_loi_cu_va_don_tep_tam(gia_replace):
    d = tam()
    gia_replace["k"] = None
    with pytest.raises(PermissionError):
        chung.ghi_bi_mat(d / "STATUS", "x")
    assert gia_replace["goi"] == len(chung.LUI_GHI) + 1 and not (d / "STATUS").exists() and _con_tmp(d) == []
    assert sum(chung.LUI_GHI) < 2  # tổng thời gian chờ dưới 2 giây


def test_ghi_bi_mat_loi_khac_khong_thu_lai(monkeypatch):
    d, goi = tam(), []
    monkeypatch.setattr(os, "replace", lambda a, b: goi.append(1) or (_ for _ in ()).throw(OSError(28, "day dia")))
    with pytest.raises(OSError):
        chung.ghi_bi_mat(d / "STATUS", "x")
    assert goi == [1]


def test_unlink_tep_tam_bi_chan_cung_khong_che_loi_goc(monkeypatch, gia_replace):
    d = tam()
    gia_replace["k"] = None
    that = os.unlink

    def unlink(p, *a):
        if str(p).endswith(".tmp"):
            raise PermissionError(5, "Access is denied")
        return that(p, *a)

    monkeypatch.setattr(os, "unlink", unlink)
    with pytest.raises(PermissionError) as e:
        chung.ghi_bi_mat(d / "STATUS", "x")
    assert "replace" not in str(e.value) and e.value.errno == 5


def test_trang_thai_ghi_loi_khong_nem_ra_va_lan_sau_ghi_lai_du(gia_replace, caplog):
    d = tam()
    tt = trang_thai.TrangThai(d / "STATUS")
    gia_replace["k"] = None
    tt.dat(phien="dang_nhap")  # không ném
    tt.ghi_chu_moi("dong mot")
    assert not (d / "STATUS").exists() and "ghi STATUS loi PermissionError" in caplog.text
    gia_replace["k"] = 0
    tt.dat(ket_noi="song")
    muon = (d / "STATUS").read_text(encoding="utf-8")
    assert "phien: dang_nhap" in muon and "ket_noi: song" in muon and "dong mot" in muon


def test_media_luu_thu_lai_khi_tep_dich_bi_mo(gia_replace, tmp_path):
    gia_replace["k"] = 2
    p = media.luu(lambda link, f: f.write(b"abc"), "https://x/y.png", tmp_path, "m1", "a.png", "photo")
    assert open(p, "rb").read() == b"abc" and gia_replace["goi"] == 3
