"""Đợt 16: đổi luật không cắt phiên (16-A), thẻ đổi qua chat có báo + Hoàn tác (16-B)."""

import shutil

from tests.loi.test_luat import MAU
from tests.web.test_api_dot2 import NaoKhong, may  # noqa: F401 - fixture dùng chung
from zalobot.loi import gom, nhom
from zalobot.nao.giao_dien import KetQua

DONG = "Luật của nơi này vừa đổi (mã {} → {}). Đọc lại CLAUDE.md trước khi trả lời; luật mới thay luật cũ."


class NaoGhi(NaoKhong):
    """Ghi session được resume và khối của từng lô; mỗi lô trả một session mới."""

    def __init__(self):
        self.resume, self.khoi = [], []

    def chay_lo(self, lo):
        self.resume.append(lo.session)
        self.khoi.append(lo.khoi)
        return KetQua("ok", session=f"S{len(self.resume)}")


def _chuan_bi(app, co_luat=True):
    nhom.dat(app.db, "G1", loai="nhom", nghe=True)
    nao = app.may.cl.nao = NaoGhi()
    app.may.cl.mo(0, None, "100", nhom.bang_gom(app.db))
    if co_luat:
        shutil.copytree(MAU, app.thu_muc / "luat")
        shutil.copy(MAU / "the" / "khuon.md", app.thu_muc / "luat" / "the" / "G1.md")
    return nao


def _mot(app, nao):
    lo = gom.Lo("G1", 1)
    lo.msg_ids, lo.chay = ["mG1"], 1
    app.may.cl._chay(lo)
    return nao.resume[-1], nao.khoi[-1]


KHUON = (MAU / "the" / "khuon.md").read_text(encoding="utf-8")
CHO = "tên vai lấy từ bảng vai."


def _the(vai):
    return KHUON.replace(CHO, vai)


def _sua_the(app, vai="vai mới"):
    (app.thu_muc / "luat" / "the" / "G1.md").write_text(_the(vai), encoding="utf-8")


def test_16_1_doi_the_giua_hai_lo_giu_phien_va_bao_doc_lai_dung_mot_lan(may):
    _, _, app = may
    nao = _chuan_bi(app)
    s1, k1 = _mot(app, nao)
    ma1 = app.db.kv_lay("luat_ma_G1")
    assert s1 is None and "vừa đổi" not in k1 and len(ma1) == 8
    _sua_the(app)
    s2, k2 = _mot(app, nao)
    ma2 = app.db.kv_lay("luat_ma_G1")
    assert s2 == "S1" and ma2 != ma1  # cùng session lô 1
    assert k2.splitlines().count(DONG.format(ma1, ma2)) == 1
    s3, k3 = _mot(app, nao)
    assert s3 == "S2" and "vừa đổi" not in k3 and not app.db.kv_lay("luat_doi_G1")  # lô 3: hết dòng báo
    ev = [r["loai"] for r in app.db.cac_hang("SELECT loai FROM su_kien")]
    assert "luat_doi" in ev and "lam_moi" not in ev


def test_16_1_doi_lien_tiep_giu_ma_cu_dau_tien(may):
    _, _, app = may
    nao = _chuan_bi(app)
    _mot(app, nao)
    ma1 = app.db.kv_lay("luat_ma_G1")
    for i in range(2):
        _sua_the(app, f"vai lần {i}")
        app.may.nap_luat("G1", "nhom", 1, app.may.cwd("G1"), "", "")
    ma3 = app.db.kv_lay("luat_ma_G1")
    assert app.may.doc_lai_luat("G1") == DONG.format(ma1, ma3) and app.may.doc_lai_luat("G1") == ""


def test_16_2_chua_co_lo_nao_thi_doi_the_khong_loi_va_khong_dong_bao(may):
    _, _, app = may
    nao = _chuan_bi(app)
    _sua_the(app)
    s, k = _mot(app, nao)
    assert s is None and "vừa đổi" not in k and not app.db.kv_lay("luat_doi_G1")
    # lần đầu có mã khi đã có phiên (trước đó chưa có luật): không phải đổi mã, không dòng báo
    shutil.rmtree(app.thu_muc / "luat")
    _mot(app, nao)
    shutil.copytree(MAU, app.thu_muc / "luat")
    shutil.copy(MAU / "the" / "khuon.md", app.thu_muc / "luat" / "the" / "G1.md")
    _, k = _mot(app, nao)
    assert "vừa đổi" not in k


def test_16_1_bo_luat_mat_van_cat_phien(may):
    _, _, app = may
    nao = _chuan_bi(app)
    _mot(app, nao)
    shutil.rmtree(app.thu_muc / "luat")
    s, k = _mot(app, nao)
    assert s is None and "vừa đổi" not in k  # lô sau mở phiên mới
    assert [r["loai"] for r in app.db.cac_hang("SELECT loai FROM su_kien WHERE loai='lam_moi'")] == ["lam_moi"]


def test_16_3_mo_phien_sau_khi_doi_luat_khong_409(may):
    _, _, app = may
    nao = _chuan_bi(app)
    _mot(app, nao)
    _sua_the(app)
    app.nao_phien = None

    class Nao(NaoGhi):
        def mo_phien(self, lo, khi_thoat=None, cot=120, hang=32):
            self.phien = lo.session
            return type("P", (), {"song": lambda s: False})()

    app.may.nao = Nao()
    ma, kq = app.may.mo_phien("G1")
    assert ma == 200 and app.may.nao.phien == "S1" and app.db.kv_lay("session_G1") == "S1"


def _tao_the_chat(app, noi="the/G1.md"):
    """Mô phỏng thẻ tạo qua chat: ghi tệp rồi ghi thay_doi nguồn chat."""
    from zalobot.loi import luat

    loi, cu = luat.ghi_tep(app.thu_muc, noi, _the("thẻ mới qua chat"))
    assert not loi
    return app.agent.ghi_luat(noi, cu, _the("thẻ mới qua chat"), "chat")


def test_16_4_the_tao_qua_chat_co_su_kien_va_bao_the_trong_man_nhom(may):
    _, _, app = may
    _chuan_bi(app, co_luat=False)
    shutil.copytree(MAU, app.thu_muc / "luat")
    id_ = _tao_the_chat(app)
    sk = [r for r in app.db.cac_hang("SELECT * FROM su_kien WHERE loai='the_chat'")]
    assert len(sk) == 1 and "the/G1.md" in sk[0]["chi_tiet"]
    g = next(x for x in app.ds_nhom()["nhom"] if x["thread"] == "G1")
    assert g["bao_the"]["id"] == id_ and g["bao_the"]["tep"] == "the/G1.md" and g["bao_the"]["viec"] == "tạo" and g["bao_the"]["hoan_tac_duoc"]
    nk = [x for x in app.nhat_ky()["su_kien_luat"] if x["loai"] == "the_chat"]
    assert nk and nk[0]["tep"] == "the/G1.md" and nk[0]["viec"] == "tạo"
    assert app.agent.da_xem_bao(id_)[0] == 200  # Đã xem: tắt thẻ báo
    assert next(x for x in app.ds_nhom()["nhom"] if x["thread"] == "G1")["bao_the"] is None


def test_16_5_hoan_tac_tu_the_bao_ve_ma_cu_va_khong_cat_phien(may):
    _, _, app = may
    nao = _chuan_bi(app)
    _mot(app, nao)
    ma_cu = app.db.kv_lay("luat_ma_G1")
    truoc = (app.thu_muc / "luat" / "the" / "G1.md").read_text(encoding="utf-8")
    from zalobot.loi import luat

    sau = _the("vai qua chat")
    assert not luat.ghi_tep(app.thu_muc, "the/G1.md", sau)[0]
    id_ = app.agent.ghi_luat("the/G1.md", truoc, sau, "chat")
    s2, _ = _mot(app, nao)
    assert s2 == "S1" and app.db.kv_lay("luat_ma_G1") != ma_cu
    ma, loi = app.agent.hoan_tac(id_)
    assert (ma, loi) == (200, "") and app.db.hang("SELECT da_hoan_tac FROM thay_doi WHERE id=?", (id_,))[0] == 1
    s3, k3 = _mot(app, nao)
    assert s3 == "S2" and app.db.kv_lay("luat_ma_G1") == ma_cu  # mã về mã cũ, vẫn cùng phiên
    assert "vừa đổi" in k3  # Hoàn tác cũng là một lần đổi mã: có dòng báo đọc lại
    assert next(x for x in app.ds_nhom()["nhom"] if x["thread"] == "G1")["bao_the"] is None  # đã hoàn tác: thẻ báo tắt
    assert [r["loai"] for r in app.db.cac_hang("SELECT loai FROM su_kien WHERE loai='the_chat'")] == ["the_chat"]  # Hoàn tác không sinh báo mới


def test_16_6_thay_doi_nguon_tay_khong_hien_the_bao(may):
    _, _, app = may
    _chuan_bi(app, co_luat=False)
    shutil.copytree(MAU, app.thu_muc / "luat")
    app.agent.ghi_luat("the/G1.md", None, _the("tay"), "tay")
    assert next(x for x in app.ds_nhom()["nhom"] if x["thread"] == "G1")["bao_the"] is None
    assert not app.db.cac_hang("SELECT 1 FROM su_kien WHERE loai='the_chat'")


def test_16_8_x3_x4_chi_bao_khi_co_dong_tu_dan_lam_cung_cau():
    from zalobot.loi import luat

    def ma(chu):
        return [x["ma"] for x in luat.canh_bao_the("## 1. Nhóm nào\n" + chu + "\n")]

    # còn bắt: mẫu dặn thật
    assert ma("Gửi tệp trong luu-tru/ cho khách") == ["X3"] and ma("chuyển file rieng/ra cho học viên") == ["X3"]
    assert ma("Đính kèm .env vào tin") == ["X3"] and ma("Dùng z" + "ca để gửi tin") == ["X4"] and ma("chạy qua z" + "ca-js") == ["X4"]
    # hết báo nhầm: chỉ nhắc tên thư mục, tên thư viện, hoặc động từ ở câu khác
    assert ma("Thư mục luu-tru/ là nơi lưu trữ của máy") == [] and ma("Bot đọc rieng/ khi cần") == []
    assert ma("Thư viện z" + "ca không có ở bản này") == [] and ma("Tên cũ là z" + "ca-js") == []
    assert ma("Gửi bản tin cho khách. Thư mục luu-tru/ không đọc") == [] and ma("Gọi tên bạn trước. Z" + "ca là tên cũ") == []
    assert ma("Tên z" + "ca; dùng trình duyệt") == []  # động từ sau tên: không phải dặn dùng


def test_16_1_lam_moi_phien_xoa_dong_bao_doc_lai(may):
    _, _, app = may
    nao = _chuan_bi(app)
    _mot(app, nao)
    _sua_the(app)
    app.may.nap_luat("G1", "nhom", 1, app.may.cwd("G1"), "", "")
    assert app.db.kv_lay("luat_doi_G1")
    app.may.cat_session("G1")  # Làm mới phiên / đổi thư mục
    s, k = _mot(app, nao)
    assert s is None and "vừa đổi" not in k
