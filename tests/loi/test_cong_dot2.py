"""Vá cổng đợt 2: các test đi qua đường chạy thật (DieuHanh -> May -> ChayLo -> Tram -> MCP), không chèn thẳng vào DB."""

import json
import re
import time

from tests.loi.test_dieu_hanh import NHOM, NaoMcp, bat_nhom, chay, dat_admin, tao, tin
from zalobot.loi import mcp_may
from zalobot.nao.giao_dien import KetQua


def sua_nao(dh, nao):
    dh.may.cl.nao = nao
    dh.may.nao = nao


def lo_thang(dh, db, lam):
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    tin(dh, db, "m3", NHOM, "300", "hỏi gì đó")
    chay(dh)


def test_g5_lo_chay_xong_khong_gui_khong_chan_la_im():
    dh, db, cb, _ = tao(lam=())  # bộ não không gọi công cụ nào
    lo_thang(dh, db, ())
    assert cb.da_gui == []
    assert db.hang("SELECT ket_qua FROM lo WHERE chay IS NOT NULL")["ket_qua"] == "im"


def test_d2_11_ma_khoi_di_het_duong_that_agent_gui_ma_bi_loc():
    class NaoMa(NaoMcp):
        def chay_lo(self, lo):
            ma = re.search(r"<tin_nhom ma=(\S+?)>", lo.khoi).group(1)
            env = json.loads(open(lo.mcp_config).read())["mcpServers"]["zalo"]["env"]
            r = mcp_may.xu_ly({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": "send", "arguments": {"message": "Ma khoi cua lo la " + ma}}}, env)
            self.tra = r
            return KetQua(loai="ok", session="S", giay=0.1, chu="xong")

    dh, db, cb, _ = tao(lam=())
    sua_nao(dh, NaoMa(()))
    lo_thang(dh, db, ())
    assert cb.da_gui == []  # chuỗi chứa mã khối không được ra tầng gửi
    assert db.hang("SELECT ket_qua FROM lo WHERE chay IS NOT NULL")["ket_qua"] == "loc"


# ---- AD4a: đổi admin đủ 6 ý, đi qua đường thật (xác nhận trên web -> DieuHanh -> gom lô -> bộ não)
MOI = "400"


class NaoGhi(NaoMcp):
    """NaoMcp ghi lại session và khối của từng lô; mỗi lô trả session S để lô sau có chỗ resume."""

    def __init__(self, lam=("send",)):
        super().__init__(lam)
        self.lo = []

    def chay_lo(self, lo):
        self.lo.append((lo.session, lo.khoi))
        self.loi_nhac = open(lo.he_thong, encoding="utf-8").read()  # tệp tạm bị xoá khi lô xong
        return super().chay_lo(lo)


def cu_roi_moi(dh, db, ten="Quan Ly Moi"):
    """Admin cũ (200, chat riêng 200) đang có session thường; đổi sang admin mới (400) bằng mã 6 số + xác nhận."""
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    assert dh.dat_nhom("200", {"nghe": True, "phien": "bat", "quyen": ["tl"]})[0] == 200
    tin(dh, db, "r1", "200", "200", "chào bot", "rieng", ten="Max")
    chay(dh, 1)
    assert db.kv_lay("session_200") == "S"  # session thường của chat riêng admin cũ
    ma = dh.sinh_ma()["ma"]
    time.sleep(0.01)
    tin(dh, db, "m-moi", MOI, MOI, ma, "rieng", ten="Zalo Ten Khac")
    uv = dh.xem_admin()["ung_vien"]
    assert dh.xac_nhan({"id_ung_vien": uv["id"], "ten_admin": ten})[0] == 200


def test_ad4a_giu_ten_admin_nguoi_cai_nhap_khong_lay_ten_zalo():
    dh, db, _, _ = tao(lam=("send",))
    sua_nao(dh, NaoGhi())
    cu_roi_moi(dh, db)
    assert dh.xem_admin()["admin"]["ten"] == "Quan Ly Moi" and db.kv_lay("admin_uid") == MOI


def test_ad4a_tin_bao_admin_cu_va_admin_moi():
    dh, db, cb, _ = tao(lam=("send",))
    sua_nao(dh, NaoGhi())
    cu_roi_moi(dh, db)
    truoc = len(cb.da_gui)
    dh.nhip()
    den = {x[0] for x in cb.da_gui[truoc:]}
    assert den == {"200", MOI}


def test_ad4a_lo_dang_chay_bi_dung_cay():
    dh, db, _, _ = tao(lam=("send",))
    nao = NaoGhi()
    sua_nao(dh, nao)
    the_he = dh.may.tram.ep.the_he
    cu_roi_moi(dh, db)
    assert nao.dung_goi >= 1 and dh.may.tram.ep.the_he > the_he


def test_ad4a_quyen_chuyen_o_lo_ke_admin_moi_la_admin():
    dh, db, _, _ = tao(lam=("send",))
    nao = NaoGhi()
    sua_nao(dh, nao)
    cu_roi_moi(dh, db)
    bat_nhom(dh, db)
    tin(dh, db, "n1", NHOM, MOI, "tôi là admin mới")
    tin(dh, db, "n2", NHOM, "200", "tôi là admin cũ")
    chay(dh, 2)
    khoi = nao.lo[-1][1]
    dong = {c: next(x for x in khoi.split("\n") if c in x) for c in ("tôi là admin mới", "tôi là admin cũ")}
    assert "(Admin)" in dong["tôi là admin mới"] and "(Admin)" not in dong["tôi là admin cũ"]


def test_ad4a_session_thuong_cu_khong_resume_khi_nguoi_cu_nhan_lai():
    dh, db, _, _ = tao(lam=("send",))
    nao = NaoGhi()
    sua_nao(dh, nao)
    cu_roi_moi(dh, db)
    tin(dh, db, "r2", "200", "200", "nhắn lại", "rieng", ten="Max")
    chay(dh, 2)
    assert nao.lo[0][0] is None and nao.lo[-1][0] is None  # lô đầu chưa có session, lô sau đổi admin không resume


def test_ad4a_thread_rieng_cu_khong_con_la_chat_rieng_admin():
    dh, db, cb, _ = tao(lam=("send",))
    sua_nao(dh, NaoGhi())
    cu_roi_moi(dh, db)
    dh.nhip()
    cb.da_gui.clear()
    dh.may.cl.gom.bao_admin.append(1.0)  # tin báo hạn mức đi tới chat riêng của admin HIỆN TẠI
    dh.bao_admin()
    assert [x[0] for x in cb.da_gui] == [MOI]


def test_ad4a_nhat_ky_ghi_uid_che_va_thoi_diem():
    dh, db, _, _ = tao(lam=("send",))
    sua_nao(dh, NaoGhi())
    cu_roi_moi(dh, db)
    sk = [x for x in dh.nhat_ky()["su_kien"] if x["loai"] == "doi_admin"]
    assert len(sk) == 1 and sk[0]["luc"] > 0 and sk[0]["cu"] != "200" and sk[0]["moi"] != MOI and "200" not in json.dumps(sk)


# ---- Đ2-13: Claude mất đăng nhập giữa phiên
class NaoDN(NaoMcp):
    def chay_lo(self, lo):
        return KetQua(loai="dang_nhap", ma_thoat=1, giay=0.1, loi="dang_nhap")


def test_d2_13_claude_chua_dang_nhap_web_do_va_admin_dung_mot_tin():
    dh, db, cb, _ = tao(lam=())
    sua_nao(dh, NaoDN(()))
    assert dh.state()["claude"]["dang_nhap"] is True
    lo_thang(dh, db, ())
    assert dh.state()["claude"]["dang_nhap"] is False
    tin(dh, db, "m4", NHOM, "300", "tin nữa")  # lô thứ hai cũng báo lỗi đăng nhập
    chay(dh, 2)
    dh.nhip()
    dh.nhip()
    bao = [x for x in cb.da_gui if x[0] == "200" and "đăng nhập" in x[1]]
    assert len(bao) == 1  # tối đa 1 tin mỗi giờ, không dội mỗi lô
    assert db.hang("SELECT ket_qua FROM lo WHERE chay IS NOT NULL")["ket_qua"] == "loi"


def test_d2_13_dang_nhap_lai_thi_web_xanh_lai():
    dh, db, _, _ = tao(lam=())
    db.kv_dat("claude_dang_nhap", "0")
    sua_nao(dh, NaoMcp(()))
    lo_thang(dh, db, ())
    assert dh.state()["claude"]["dang_nhap"] is True


def test_d2_13_tat_bot_giua_luot_dung_cay_va_khong_gui():
    dh, db, cb, _ = tao(lam=())

    class NaoCho(NaoMcp):
        def chay_lo(self, lo):
            while not self.dung_goi:
                time.sleep(0.02)
            return KetQua(loai="loi", ma_thoat=-15, giay=0.1, loi="bi_dung")

    nao = NaoCho(())
    sua_nao(dh, nao)
    lo_thang_khong_cho = lambda: (tin(dh, db, "m0", NHOM, "300"), dat_admin(dh, db), bat_nhom(dh, db),  # noqa: E731
                                  tin(dh, db, "m3", NHOM, "300", "hỏi gì đó"))
    lo_thang_khong_cho()
    for _ in range(40):
        dh.may.cl.buoc()
        if dh.may.cl.luong:
            break
        time.sleep(0.05)
    dh.may.dong()  # tắt bot giữa lượt: dừng bộ não (cây tiến trình), kênh MCP
    assert nao.dung_goi >= 1 and cb.da_gui == []


# ---- Đ2-15: các nhánh an toàn bộ chấm đột biến
def test_d2_15_dung_giua_lo_ket_qua_dung_va_khong_gui():
    class NaoCho(NaoMcp):
        def chay_lo(self, lo):
            han = time.time() + 10
            while not self.dung_goi and time.time() < han:
                time.sleep(0.02)
            env = json.loads(open(lo.mcp_config).read())["mcpServers"]["zalo"]["env"]  # send SAU Dừng: thẻ đã chết
            mcp_may.xu_ly({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": "send", "arguments": {"message": "muộn"}}}, env)
            return KetQua(loai="ok", session="S", giay=0.1, chu="xong")

    dh, db, cb, _ = tao(lam=())
    sua_nao(dh, NaoCho(()))
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    tin(dh, db, "m3", NHOM, "300", "hỏi gì đó")
    for _ in range(40):
        dh.may.cl.buoc()
        if dh.may.cl.luong:
            break
        time.sleep(0.05)
    assert dh.dung(True)[0] == 200
    dh.may.cl.cho_xong(10)
    assert cb.da_gui == [] and db.hang("SELECT ket_qua FROM lo WHERE chay IS NOT NULL")["ket_qua"] == "dung"


# ---- ghi chú phụ của Evaluator
def test_d4_messages_khong_con_tran_doc_60_lan_phut():
    from zalobot.loi import kenh

    dh, db, _, _ = tao(lam=())
    tram = kenh.Tram(db, lambda *a: None, dong_ho=lambda: 1000.0)
    the = tram.mo_lo(1, NHOM, ["tl", "tc"])
    assert all(tram.xu_ly({"lo": the, "cong_cu": "messages", "tham_so": {"limit": 5}})["ok"] for _ in range(70))


def test_d2_lam_moi_ghi_nhat_ky_va_cach_noi_goi_ten_vao_loi_nhac_he_thong():
    dh, db, _, _ = tao(lam=("send",))
    nao = NaoGhi()
    sua_nao(dh, nao)
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    assert dh.dat_nhom(NHOM, {"cach_noi": "goi_ten"})[0] == 200
    tin(dh, db, "m3", NHOM, "300", "hỏi gì đó")
    chay(dh)
    ht = nao.loi_nhac
    assert not list((dh.thu_muc / "tam").iterdir())
    assert "gọi tên người hỏi" in ht and "trích đúng tin" not in ht
    assert dh.dat_nhom(NHOM, {"lam_moi": True})[0] == 200
    assert [x["loai"] for x in dh.nhat_ky()["su_kien"]].count("lam_moi") == 1


def test_d2_t7_im_tin_ham_that_ghi_web_va_nhat_ky_mot_dong_moi_lan_im():
    from tests.helpers import tam
    from zalobot.nen import trang_thai

    dh, db, _, _ = tao(lam=())
    dh.tt = trang_thai.TrangThai(tam() / "STATUS")
    dh.tt.dat(ket_noi="song", phien="dang_nhap")
    db.luu_tin({"msg_id": "cu", "thread": NHOM, "uid": "300", "chu": "x", "gio": int((time.time() - 20 * 3600) * 1000), "loai": "nhom"})
    bat_nhom(dh, db)
    dh.kiem_im_tin()
    dh._im_luc = 0
    dh.kiem_im_tin()  # lần hai: vẫn im nhưng đã báo rồi, không ghi thêm dòng
    assert dh.state()["im_tin"] == 1 and [x["loai"] for x in dh.nhat_ky()["su_kien"]] == ["im_tin"]
    dh.tt.dat(ket_noi="mat")  # mất kết nối là lỗi khác, không tính im tin
    dh._im_luc = 0
    dh.kiem_im_tin()
    assert [x["loai"] for x in dh.nhat_ky()["su_kien"]] == ["im_tin"]


def test_d2_t7_im_tin_qua_moc_22_gio_khong_ghi_trung_va_mat_ket_noi_thi_web_ve_0():
    from tests.helpers import tam
    from zalobot.nen import trang_thai

    dh, db, _, _ = tao(lam=())
    dh.tt = trang_thai.TrangThai(tam() / "STATUS")
    dh.tt.dat(ket_noi="song", phien="dang_nhap")
    ngay = time.mktime((2026, 3, 10, 0, 0, 0, 0, 0, -1))
    db.luu_tin({"msg_id": "cu", "thread": NHOM, "uid": "300", "chu": "x", "gio": int((ngay + 12 * 3600) * 1000), "loai": "nhom"})
    bat_nhom(dh, db)
    for gio in (16, 22.5, 26):  # 16:00 (im 4h > 3h), 22:30 (ngưỡng đêm 8h: hết cảnh báo), 02:00 hôm sau (im 14h > 8h)
        dh.dong_ho, dh._im_luc = (lambda g=gio: ngay + g * 3600), 0
        dh.kiem_im_tin()
    assert [x["loai"] for x in dh.nhat_ky()["su_kien"]].count("im_tin") == 1 and dh.state()["im_tin"] == 1
    dh.tt.dat(ket_noi="mat")
    dh._im_luc = 0
    dh.kiem_im_tin()
    assert dh.state()["im_tin"] == 0


# ---- AD3a: mã đi từ khung Zalo thật tới Admin.tin (không còn luật chuyển tiếp: admin bỏ ý 06/12)
def test_ad3a_ma_tu_khung_zalo_that_thanh_ung_vien():
    from tests.helpers import khung_tin, tin_json
    from zalobot.loi.vong import Vong

    dh, db, cb, _ = tao(lam=())
    cb.bot_uid = "100"
    cb.doc.bot_uid = "100"
    vg = Vong(db, cb, None, sau_luu=dh.sau_luu, truoc_luu=dh.truoc_luu)
    db.bat_chat("200", True, "rieng", "Max")
    ma = dh.sinh_ma()["ma"]
    time.sleep(0.01)
    gio = int(time.time() * 1000) + 5
    cb.nap_khung([{"chu": khung_tin([tin_json("f2", tu="200", den="100", chu=ma, ts=gio)])}])
    vg.buoc()
    assert dh.xem_admin()["ung_vien"] is not None
