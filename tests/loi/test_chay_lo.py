import time

from tests.helpers import tam
from zalobot.loi import chay_lo, db as kho
from zalobot.nao.giao_dien import BoNao, KetQua

TH = {"A": {"loai": "nhom", "nghe": True, "phien": "bat", "quyen": ["tl"]}}


class NaoGia(BoNao):
    """Bộ não giả: ghi lại lô vào, trả kết quả cho trước. Chứng minh lõi chạy không cần Claude (Đ2-T2)."""

    ten = "gia"

    def __init__(self, loai="ok"):
        self.vao, self.loai, self.dung_goi = [], loai, 0

    def chay_lo(self, lo):
        self.vao.append(lo)
        return KetQua(loai=self.loai, session="S1" if self.loai == "ok" else None, ma_thoat=0, giay=0.1, chu="tl")

    def kiem_dang_nhap(self):
        return True

    def dung(self, cwd=None):
        self.dung_goi += 1


def tao(loai="ok"):
    d = tam()
    db = kho.DB(d / "a.db")
    for i, m in enumerate("12"):
        db.luu_tin({"msg_id": m, "thread": "A", "uid": "u", "ten": "An", "chu": "xin chao " + m, "gio": 1000 + i, "loai": "nhom"})
    nao = NaoGia(loai)
    cl = chay_lo.ChayLo(db, nao, lambda th: {"loai": "nhom", "ten": "Nhom", "tick": ["tl", "rx"], "model": "haiku", "thanh_vien": ["u"]},
                        lambda th, i, q, ma="": ("/m.json", "the", str(d), "/h.md"), dong_ho=lambda: cl.t if hasattr(cl, "t") else 1000.0,
                        gom_giay=0)
    cl.mo(0, "ad", "bot", TH)
    return cl, db, nao


def chay(cl, msgs=("1", "2")):
    for m in msgs:
        cl.gom.tin(1000.0, "A", m, "u", 1000 * 1000)
    cl.t = 1000.0
    assert cl.buoc() == 1
    cl.cho_xong()


def test_d2_t2_loi_chay_voi_bo_nao_gia_khoi_tin_session_va_ghi_lo():
    cl, db, nao = tao()
    chay(cl)
    lo = nao.vao[0]
    assert "xin chao 1" in lo.khoi and "xin chao 2" in lo.khoi and lo.quyen == ("tl",) and lo.model == "haiku" and lo.session is None
    assert cl.ket == [("A", "tra_loi")] and db.kv_lay("session_A") == "S1"
    r = db.hang("SELECT thread, trang_thai, ket_qua, quyen, bo_quyen FROM lo")
    assert tuple(r)[:3] == ("A", "done", "tra_loi") and '"rx": "chua_co"' in r[4]


def test_d2_chay_lo_lo_ke_resume_session_cu():
    cl, db, nao = tao()
    chay(cl, ("1",))
    cl.gom.tin(1001.0, "A", "2", "u", 1001 * 1000)
    cl.t = 1001.0
    cl.buoc()
    cl.cho_xong()
    assert nao.vao[1].session == "S1"


def test_d2_13_timeout_va_loi_khong_luu_session_va_dem_vao_thread():
    cl, db, nao = tao("timeout")
    chay(cl)
    assert cl.ket == [("A", "timeout")] and db.kv_lay("session_A") == ""
    cl, db, nao = tao("han_muc")
    chay(cl)
    assert cl.ket == [("A", "loi")] and cl.gom.bao_admin and cl.gom.han_muc_den > 1000


def test_d2_11_1_mat_session_xoa_session_chet_lo_ke_mo_session_moi():
    cl, db, nao = tao("mat_session")
    db.kv_dat("session_A", "SCHET")
    chay(cl, ("1",))
    assert cl.ket == [("A", "loi")] and db.kv_lay("session_A") == ""
    nao.loai = "ok"
    cl.gom.tin(1001.0, "A", "2", "u", 1001 * 1000)
    cl.t = 1001.0
    cl.buoc()
    cl.cho_xong()
    assert nao.vao[0].session == "SCHET" and nao.vao[1].session is None and db.kv_lay("session_A") == "S1"


def test_d2_13_chay_lo_nem_ngoai_le_ghi_lo_loi_dong_the_giai_phong_thread():
    cl, db, nao = tao()
    dong = []
    cl.dong_mcp = lambda id_: dong.append(id_) or {"gui": [], "tu_choi": [], "loc": 0}
    nao.chay_lo = lambda lo: (_ for _ in ()).throw(TypeError("JSON sai kieu"))
    chay(cl, ("1",))
    assert cl.ket == [("A", "loi")] and len(dong) == 1
    assert db.hang("SELECT trang_thai, ket_qua FROM lo")[0:2] == ("done", "loi") and "A" not in cl.gom.dang_chay
