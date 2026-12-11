import json
import time

from tests.helpers import tam
from zalobot.loi import db as kho, dieu_hanh, mcp_may, so_tin, xuat
from zalobot.nao.giao_dien import BoNao, KetQua
from zalobot.zalo import cau

BOT, ADMIN, NHOM, RIENG = "100", "200", "G1", "200"


class NaoMcp(BoNao):
    """Bộ não giả đi đường MCP thật: đọc tệp mcp-config, gọi server MCP (xu_ly) qua kênh về bot."""

    ten = "gia-mcp"

    def __init__(self, lam=("send",)):
        self.lam, self.dung_goi = lam, 0

    def chay_lo(self, lo):
        env = json.loads(open(lo.mcp_config).read())["mcpServers"]["zalo"]["env"]
        for i, c in enumerate(self.lam):
            tham = {"message": "tra loi %d" % i} if c == "send" else {"action": "done"}
            mcp_may.xu_ly({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": c, "arguments": tham}}, env)
        return KetQua(loai="ok", session="S", giay=0.1, chu="xong")

    def kiem_dang_nhap(self):
        return True

    def dung(self, cwd=None):
        self.dung_goi += 1


def tao(lam=("send", "reply")):
    d = tam()
    db = kho.DB(d / "a.db")
    db.kv_dat("bot_uid", BOT)
    cb = cau.FakeBridge(BOT)
    cb.dui_lai = False
    dh = dieu_hanh.DieuHanh(db, cb, NaoMcp(lam), d, gom_giay=0)
    return dh, db, cb, d


def tin(dh, db, msg, thread=NHOM, uid="300", chu="xin chao", loai="nhom", tay=False, ten="An"):
    t = dict(msg_id=msg, thread=thread, uid=uid, ten=ten, chu=chu, gio=int(time.time() * 1000), loai=loai)
    dh.truoc_luu(t)
    db.luu_tin(t, int(tay))
    dh.sau_luu({**t, "tay": tay})


def dat_admin(dh, db):
    ma = dh.sinh_ma()["ma"]
    time.sleep(0.01)  # giờ tin (mili giây, cắt) không được nhỏ hơn lúc sinh mã
    tin(dh, db, "m-ma", RIENG, ADMIN, ma, "rieng", ten="Max")
    uv = dh.xem_admin()["ung_vien"]
    assert dh.xac_nhan({"id_ung_vien": uv["id"], "ten_admin": "Max"})[0] == 200
    return ma


def bat_nhom(dh, db, quyen=("tl",)):
    assert dh.dat_nhom(NHOM, {"nghe": True, "phien": "bat", "quyen": list(quyen)})[0] == 200


def chay(dh, n=1):
    for _ in range(40):
        dh.may.cl.buoc()
        dh.may.cl.cho_xong(5)
        if len(dh.may.cl.chi_tiet) >= n:
            return
        time.sleep(0.05)


def test_d2_ad1_ma_dung_thanh_ung_vien_roi_xac_nhan_dat_admin():
    dh, db, _, _ = tao()
    tin(dh, db, "m0", NHOM, "300")  # thread phải có tin thì web mới biết
    ma = dat_admin(dh, db)
    s = dh.state()
    assert s["admin"]["ten"] == "Max" and ma not in json.dumps(dh.xem_admin()) and dh.may.cl.gom.admin == ADMIN


def test_d2_ad1_xac_nhan_sai_id_409_va_ma_trong_nhom_huy():
    dh, db, _, _ = tao()
    dh.sinh_ma()
    time.sleep(0.01)
    tin(dh, db, "m1", RIENG, ADMIN, "123456", "rieng")
    assert dh.xac_nhan({"id_ung_vien": "sai", "ten_admin": "Max"})[0] == 409
    ma = dh.sinh_ma()["ma"]
    time.sleep(0.01)
    tin(dh, db, "m2", NHOM, "300", "mã là " + ma, "nhom")
    assert dh.xem_admin()["co_ma"] is False


def test_d2_g4_quyen_chua_co_bi_400_va_khong_luu_thread_la_404():
    dh, db, _, _ = tao()
    tin(dh, db, "m0", NHOM, "300")
    for q in (["tl", "sr"], ["fm"], ["rx"], "tl"):
        assert dh.dat_nhom(NHOM, {"nghe": True, "quyen": q})[0] == 400
    assert dh.ds_nhom()["nhom"][0]["nghe"] is False
    assert dh.dat_nhom("khong-co", {"nghe": True})[0] == 404


def test_d2_lo_that_tin_vao_bo_nao_gui_qua_mcp_va_ghi_lo():
    dh, db, cb, d = tao()
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    tin(dh, db, "m3", NHOM, "300", "hỏi gì đó")
    chay(dh)
    assert [x[1] for x in cb.da_gui] == ["tra loi 0"] and cb.da_gui[0][0] == NHOM
    r = db.hang("SELECT * FROM lo WHERE chay IS NOT NULL")
    assert r["ket_qua"] == "tra_loi" and r["so_gui"] == 1 and r["mcp_dau"] and r["goi_luc"] and r["tin_cuoi_gio"]
    assert db.hang("SELECT lo FROM so_gui")[0] == str(r["id"])
    n = dh.nhat_ky("tat_ca")
    assert n["hom_nay"]["tra_loi"] == 1 and "hỏi gì đó" not in json.dumps(n, ensure_ascii=False)


def test_d2_t1_tin_tay_huy_lo_pending_va_ghi_ly_do():
    dh, db, cb, _ = tao()
    dh.may.cl.gom_giay = dh.may.cl.gom.gom = 30
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    tin(dh, db, "m4", NHOM, "300", "câu hỏi")
    tin(dh, db, "m5", NHOM, BOT, "tôi gõ tay", tay=True)
    dh.may.cl.buoc()
    assert cb.da_gui == []
    r = db.hang("SELECT ket_qua, chay FROM lo")
    assert r["ket_qua"] == "tin_tay" and r["chay"] is None


def test_d2_t5_tin_tay_giua_lo_chan_send_cua_lo_do():
    dh, db, cb, _ = tao()
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    id_ = 77
    the = dh.may.tram.mo_lo(id_, NHOM, ["tl"])
    dh.may.tram.tin_tay(NHOM)
    r = dh.may.tram.xu_ly({"lo": the, "cong_cu": "send", "tham_so": {"message": "muộn"}})
    assert not r["ok"] and cb.da_gui == [] and dh.may.tram.dong_lo(id_)["tay"] is True


def test_d2_dung_khan_chan_gui_va_chay_lai_khong_gui_bu():
    dh, db, cb, _ = tao()
    tin(dh, db, "m0", NHOM, "300")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    assert dh.dung(True)[0] == 200 and dh.state()["dung"] is True
    tin(dh, db, "m6", NHOM, "300", "trong lúc dừng")
    chay(dh, 0)
    assert cb.da_gui == []
    dh.dung(False)
    chay(dh, 0)
    assert cb.da_gui == [] and dh.dung("x")[0] == 400


def test_d2_xuat_che_chi_thread_thu_co_chu():
    dh, db, cb, d = tao()
    tin(dh, db, "m0", NHOM, "300", "bí mật nhóm khác")
    tin(dh, db, "m7", "G2", "300", "chữ ngoài nơi thử")
    dat_admin(dh, db)
    bat_nhom(dh, db)
    tin(dh, db, "m8", NHOM, "300", "hỏi")
    chay(dh)
    ra = d / "ra"
    xuat.xuat(db, ra, [NHOM], d)
    ds = [json.loads(x) for x in (ra / "tin.jsonl").read_text().splitlines()]
    assert any(x.get("thu") == "thu1" and x.get("chu") for x in ds)
    assert not any(x["thread"] == xuat.gia("G2") and "chu" in x for x in ds)
    sg = [json.loads(x) for x in (ra / "so_gui.jsonl").read_text().splitlines()]
    assert sg and sg[0]["thu"] == "thu1" and sg[0]["lo"]
    assert json.loads((ra / "admin.json").read_text())["co"] is True
    assert NHOM not in (ra / "lo.jsonl").read_text()


def test_d2_ad1_ma_tu_chat_rieng_chua_bat_van_nhan_du_khong_luu_tin():
    from zalobot.loi import vong

    dh, db, _, _ = tao()
    vg = vong.Vong(db, None, None, sau_luu=dh.sau_luu, truoc_luu=dh.truoc_luu)
    ma = dh.sinh_ma()["ma"]
    time.sleep(0.01)
    kq = vg.luu(dict(msg_id="x1", thread=RIENG, uid=ADMIN, ten="Max", chu=ma, gio=int(time.time() * 1000), loai="rieng"))
    assert kq == "dem" and db.so_tin() == 0 and dh.xem_admin()["ung_vien"]["ten"] == "Max"


def test_d2_han_muc_bao_admin_mot_tin_rieng_danh_dau_bao_admin():
    dh, db, cb, _ = tao()
    tin(dh, db, "r1", RIENG, ADMIN, "chào", "rieng", ten="Max")
    dh.admin.admin = ADMIN
    dh.may.cl.gom.bao_admin.append(1.0)
    dh.bao_admin()
    dh.bao_admin()
    assert len(cb.da_gui) == 1 and cb.da_gui[0][0] == RIENG
    assert db.hang("SELECT nhan, lo FROM so_gui")[0] == "bao_admin"


def test_d2_so_gui_luu_msg_id_zalo_tra_ve_va_bam_chu_goc():
    dh, db, cb, d = tao()
    tin(dh, db, "m0", NHOM, "300", "hi")
    bat_nhom(dh, db)
    cb.send = lambda t, chu, ln, cli: setattr(cb, "msg_id_cuoi", "555") or str(cli)
    dh.gui(NHOM, "Mã R bạn nhờ nhớ là R-AGUT.")
    xuat.xuat(db, d / "ra", [NHOM], d)
    sg = [json.loads(x) for x in (d / "ra" / "so_gui.jsonl").read_text().splitlines()]
    assert sg[0]["msg_id"] == "555" and sg[0]["chu_sha256"] == xuat.bam("Mã R bạn nhờ nhớ là R-AGUT.")


def test_d2_xuat_so_cu_khong_co_msg_id_xuat_null_khong_ghep_theo_chu():
    dh, db, _, d = tao()
    tin(dh, db, "m0", NHOM, "300", "Chào Bạn")
    db.chay("INSERT INTO so_gui(thread, cli, chu_chuan, gio, trang_thai) VALUES('G1', '1', ?, 5100, 'da_gui')",
            (so_tin.chuan_hoa("Chào Bạn"),))
    xuat.xuat(db, d / "ra", [NHOM], d)
    assert json.loads((d / "ra" / "so_gui.jsonl").read_text())["msg_id"] is None


def test_d2_xuat_admin_thu_lay_tu_admin_uid_khi_chat_rieng_chua_luu_tin():
    dh, db, _, d = tao()
    dat_admin(dh, db)
    xuat.xuat(db, d / "ra", [RIENG], d)
    assert json.loads((d / "ra" / "admin.json").read_text())["thu"] == "thu1"


def _cu(dh, db, msg, thread, uid="300", bot=False):
    """Tin lấy lại đi đúng đường Vong.luu: lưu lay_lai=1, không lô, không tin tay."""
    from zalobot.loi.vong import Vong
    v = Vong(db, None, None, sau_luu=dh.sau_luu, truoc_luu=dh.truoc_luu)
    return v.luu(dict(msg_id=msg, thread=thread, uid=uid, ten="An", chu="cu", gio=1600000000000, loai="nhom",
                      la_nick_bot=bot, lay_lai=True))


def test_d2_lay_lai_luu_khong_lo_khong_tin_tay_chong_trung():
    dh, db, cb, d = tao()
    tin(dh, db, "m0", NHOM, "300", "hi")
    db.bat_chat(NHOM, True, "nhom")
    assert _cu(dh, db, "old1", NHOM) == "luu"
    assert _cu(dh, db, "old1", NHOM) == "trung"
    assert _cu(dh, db, "old2", NHOM, uid=BOT, bot=True) == "luu"  # tin của nick trong khung cũ: không tay
    r = db.hang("SELECT lay_lai, tay, gio FROM tin WHERE msg_id='old1'")
    assert tuple(r) == (1, 0, 1600000000000)
    assert db.hang("SELECT tay FROM tin WHERE msg_id='old2'")[0] == 0
    assert db.kv_lay("lay_lai_so") == "2"
    assert db.hang("SELECT 1 FROM lo") is None  # lấy lại không tạo lô


def test_d2_lay_lai_thread_khong_luu_duoc_dem():
    dh, db, cb, d = tao()
    db.dat_pham_vi("da_bat")
    from zalobot.loi.vong import Vong
    r = Vong(db, None, None).luu(dict(msg_id="o", thread="Z9", uid="1", chu="c", gio=1, loai="nhom", lay_lai=True))
    assert r == "dem" and db.hang("SELECT 1 FROM tin WHERE msg_id='o'") is None
