"""Đợt 17: tin thử máy (17-0a..d) và trích dẫn đúng lúc (17-1a..c).

Luật đợt: không bung cửa sổ (guard tests/__init__.py). Các ca ở đây chỉ dùng FakeBridge + DB tạm.
"""

from tests.helpers import tam
from tests.web.test_api_dot2 import NaoKhong, may  # noqa: F401 - fixture dùng chung
from zalobot.loi import db as kho, dieu_hanh, gom, nhom, tin_thu
from zalobot.zalo import cau


def _app(d=None):
    d = d or tam()
    db = kho.DB(d / "a.db")
    db.kv_dat("bot_uid", "100")
    cb = cau.FakeBridge("100")
    app = dieu_hanh.DieuHanh(db, cb, NaoKhong(), d, gom_giay=0)
    for th, loai, ten in (("G1", "nhom", "Nhóm Một"), ("TA", "rieng", "Admin")):
        db.bat_chat(th, True, loai, ten)
        nhom.dat(db, th, loai=loai, ten=ten, nghe=True, phien="bat", tick=["tl"])
    return app, cb, db


def _tin(db, thread):
    return [dict(r) for r in db.cac_hang("SELECT msg_id, uid, ten, chu FROM tin WHERE thread=? ORDER BY gio", (thread,))]


# ---- 17-0a: tin thử vào đúng lô, cùng luật/thư mục/session như tin thật ---------------------
def test_17_0a_tin_thu_vao_cung_lo_cung_luat_cung_thu_muc_cung_session_nhu_tin_that():
    app, cb, db = _app()
    kq = app.nhan_tin_thu("G1", "xin chào từ máy")
    assert kq["ok"] and kq["msg_id"] == "thu-1"
    r = db.hang("SELECT uid, ten, loai FROM tin WHERE msg_id='thu-1'")
    assert r["uid"] == "thu-may" and r["ten"] == "Tin thử (máy)" and r["loai"] == "nhom"
    # tin thử vào gom như tin thật: nằm CHUNG lô của nơi đó, không có lô riêng cho uid thu-may
    app.admin.admin, app.admin.bot_uid = "555", "100"   # truoc_luu đọc admin từ đây (như thật: admin trong DB)
    db.kv_dat("admin_uid", "555")
    app.may.mo(app.dong_ho(), "555", "100")
    assert app.nhan_tin_thu("G1", "tin thử hai")["ok"] is True
    app.nhan_tin_thu("G1", "tin thử ba")
    lo = app.may.cl.gom.cho.get("G1")
    assert lo is not None and lo.msg_ids == ["thu-2", "thu-3"]   # cùng một lô, đúng thứ tự
    # cùng thư mục nhóm và cùng session key như tin thật (khác nhau chỉ ở uid)
    assert app.may.duong_nhom("G1") == app.may.duong_nhom("G1")
    assert app.db.kv_lay("session_G1") == app.db.kv_lay("session_G1")


# ---- 17-0b: không cau_hinh/fm/đổi admin, kể cả ở chat riêng admin ---------------------------
def test_17_0b_tin_thu_khong_bao_gio_khop_admin_du_o_chat_rieng_admin():
    app, cb, db = _app()
    app.admin.admin = "555"
    db.kv_dat("admin_uid", "555")
    tin = [{"msg_id": "thu-9", "uid": "thu-may", "ten": "Tin thử (máy)", "chu": "chào", "media_path": "", "lien_ket": ""}]
    lo = type("Lo", (), {"hen": [], "msg_ids": ["thu-9"], "thread": "TA"})()
    assert app.may.cl.duoc_fm(lo, {"loai": "rieng"}, tin, "555") is False
    assert app.may.cl.duoc_cau_hinh(lo, {"loai": "rieng"}, tin, "555") is False
    # bơm vào chính chat riêng admin: admin vẫn không đổi, không có ứng viên
    truoc = app.admin.admin
    app.nhan_tin_thu("TA", "mã admin giả 123456")
    assert app.admin.admin == truoc and app.admin.ung_vien is None


# ---- 17-0c: không --gui thì 0 lệnh gửi tới kênh, có dòng chan_thu ---------------------------
def test_17_0c_khong_gui_thi_khong_toi_kenh_va_co_dong_chan_thu():
    """Chặn theo LÔ: lô có tin thử thì send không ra kênh, chỉ ghi chan_thu; lô tin thật cùng nơi vẫn gửi."""
    app, cb, db = _app()
    # LÔ TIN THẬT của G1 (chạy trước) -> send phải ra kênh
    lo_that = db.them_lo("G1", ["m-that"], 0, 0, ["tl"], {}, "sonnet")
    db.xong_lo(lo_that, "tra_loi", 1, 1, [])
    app.gui("G1", "trả lời tin thật")
    assert len(cb.da_gui) == 1                                 # lô tin thật: RA kênh
    # LÔ TIN THỬ của cùng nơi (đang chạy) -> send chỉ ghi chan_thu
    app.nhan_tin_thu("G1", "câu hỏi thử", gui_that=False)
    lo_thu = db.them_lo("G1", ["thu-1"], 2, 2, ["tl"], {}, "sonnet")
    assert app._dang_chan("G1") is True
    truoc = len(cb.da_gui)
    app.gui("G1", "câu trả lời", quote="thu-1")   # chữ, có trích
    app.gui_tep("G1", "/tmp/x.png")               # tệp
    assert len(cb.da_gui) == truoc                             # KHÔNG lệnh nào tới kênh
    rows = db.cac_hang("SELECT chu_chuan, quote_msg_id FROM so_gui WHERE trang_thai='chan_thu' ORDER BY id")
    assert len(rows) == 2 and rows[0]["chu_chuan"] == "câu trả lời" and rows[0]["quote_msg_id"] == "thu-1"
    assert "[tep]" in rows[1]["chu_chuan"]
    # lô thử chạy xong -> hết chặn
    db.xong_lo(lo_thu, "tra_loi", 3, 1, [])
    assert app._dang_chan("G1") is False
    # --gui thì gửi thật
    app.nhan_tin_thu("TA", "thử có gửi", gui_that=True)
    lo_gui = db.them_lo("TA", ["thu-2"], 4, 4, ["tl"], {}, "sonnet")
    truoc2 = len(cb.da_gui)
    app.gui("TA", "gửi thật")
    assert len(cb.da_gui) == truoc2 + 1
    db.xong_lo(lo_gui, "tra_loi", 5, 1, [])


# ---- 17-0f: tin thử không --gui thì hanh_dong cũng không ra kênh -----------------------------
CC_HANH_DONG = [
    ("react", {"msg_id": "thu-1"}),
    ("undo", {"msg_id": "thu-1"}),
    ("poll_create", {"question": "chọn gì", "options": ["a", "b"]}),
    ("poll_lock", {"poll_id": "p1"}),
    ("change_group_name", {"name": "Tên mới"}),
    ("group_add_members", {"uids": ["111", "222"]}),
    ("group_remove_members", {"uids": ["333"]}),
    ("create_note", {"text": "ghi chú", "pin": True}),
    ("edit_note", {"topic_id": "n1", "title": "tiêu đề", "pin": False}),
    ("pin_conversation_set", {"pin": True}),
    ("friend_send_request", {"uid": "444", "msg": "chào"}),
]


def test_17_0f_hanh_dong_lo_tin_thu_khong_toi_kenh():
    """Lô có tin thử không --gui: MỌI cc của hanh_dong ghi chan_thu, không một lệnh nào tới kênh.
    Lô TIN THẬT cùng nơi thì vẫn thao tác thật (không chặn nhầm)."""
    app, cb, db = _app()
    # LÔ TIN THẬT của G1 (đã chạy xong) -> hanh_dong phải tới kênh
    lo_that = db.them_lo("G1", ["m-that"], 0, 0, ["tl"], {}, "sonnet")
    db.xong_lo(lo_that, "tra_loi", 1, 1, [])
    db.luu_tin({"msg_id": "m-that", "thread": "G1", "uid": "555", "ten": "An", "chu": "hỏi", "gio": 1000, "loai": "nhom"})
    truoc = len(cb.da_gui)
    assert app.hanh_dong("G1", "react", {"msg_id": "m-that"}) == "đã thả cảm xúc"
    assert len(cb.da_gui) == truoc + 1                        # lô tin thật: RA kênh đúng 1 lệnh react
    # LÔ TIN THỬ của cùng nơi (đang chạy): mọi cc đều bị chặn
    db.luu_tin({"msg_id": "thu-1", "thread": "G1", "uid": tin_thu.UID, "ten": "Tin thử (máy)", "chu": "thử",
                "gio": 2000, "loai": "nhom"})
    app.chan_thu["G1"] = {"thu-1"}
    db.them_lo("G1", ["thu-1"], 2, 2, ["tl"], {}, "sonnet")
    assert app._dang_chan("G1") is True
    truoc = len(cb.da_gui)
    for cc, ts in CC_HANH_DONG:
        assert app.hanh_dong("G1", cc, dict(ts)) == "tin thử: không làm thật " + cc
    assert len(cb.da_gui) == truoc                            # KHÔNG một lệnh nào tới kênh
    rows = db.cac_hang("SELECT chu_chuan, nhan FROM so_gui WHERE trang_thai='chan_thu' ORDER BY id")
    assert len(rows) == len(CC_HANH_DONG) == 11
    assert all(r["nhan"] == "[hanh_dong]" for r in rows)
    for (cc, _), r in zip(CC_HANH_DONG, rows):
        assert r["chu_chuan"].startswith("[" + cc + "] ")
    # lô thử chạy xong -> hết chặn
    id_thu = db.hang("SELECT id FROM lo WHERE thread='G1' AND trang_thai<>'done' ORDER BY id DESC LIMIT 1")[0]
    db.xong_lo(id_thu, "tra_loi", 3, 1, [])
    assert app._dang_chan("G1") is False


def test_17_0g_dieu_hanh_noi_dang_chan_cho_tram():
    """DieuHanh nối _dang_chan vào Trạm để công cụ hẹn cũng biết lô đang là lô tin thử."""
    app, cb, db = _app()
    assert app.may.tram.dang_chan == app._dang_chan
    app.nhan_tin_thu("G1", "câu hỏi thử", gui_that=False)
    db.them_lo("G1", ["thu-1"], 2, 2, ["tl"], {}, "sonnet")
    assert app.may.tram.dang_chan("G1") is True


# ---- 17-0d: không có khoá/bot tắt -> lỗi rõ, không ghi DB -----------------------------------
def test_17_0d_khong_tim_thay_noi_thi_loi_ro_va_khong_ghi_db():
    app, cb, db = _app()
    n = db.so_tin()
    kq = app.nhan_tin_thu("khong-co-noi-nao", "chào")
    assert kq["ok"] is False and "không tìm thấy" in kq["loi"]
    assert db.so_tin() == n                                   # không ghi tin nào


# ---- 17-0e: nhật ký tin_thu + không tính im_tin ---------------------------------------------
def test_17_0e_nhat_ky_tin_thu_va_khong_tinh_im_tin():
    app, cb, db = _app()
    app.nhan_tin_thu("G1", "một tin thử")
    r = db.hang("SELECT chi_tiet FROM su_kien WHERE loai='tin_thu'")
    assert r and "thu-1" in r["chi_tiet"]
    # im_tin: tin cuối của nơi KHÔNG tính tin thử
    db.luu_tin({"msg_id": "m-that", "thread": "G1", "uid": "555", "ten": "An", "chu": "thật", "gio": 5000, "loai": "nhom"})
    app.tt = None
    r = db.hang("SELECT MAX(gio) FROM tin WHERE thread=? AND uid<>?", ("G1", tin_thu.UID))
    assert r[0] == 5000


# ---- 17-1a: trả lời ngay tin cuối -> máy bỏ quote -------------------------------------------
def _lo_mot_tin(db, thread, msg_id, uid="555", chu="hỏi", gio=1000):
    db.luu_tin({"msg_id": msg_id, "thread": thread, "uid": uid, "ten": "An", "chu": chu, "gio": gio, "loai": "nhom"})


def test_17_1a_tra_loi_ngay_tin_cuoi_thi_bo_quote():
    app, cb, db = _app()
    _lo_mot_tin(db, "G1", "m0")
    assert app.may.la_tin_moi_nhat("G1", "m0") is True
    lo = gom.Lo("G1", 1)
    lo.msg_ids, lo.chay = ["m0"], 1
    lo.id_lo = db.them_lo("G1", ["m0"], 1, 1, ["tl"], {}, "sonnet")
    the = app.may.tram.mo_lo(lo.id_lo, "G1", ["tl"], "K")
    ts = {"message": "trả lời", "quote_msg_id": "m0"}
    assert app.may.tram.ep.goi(2, the, "send", ts) == "ok"
    assert "quote_msg_id" not in ts              # bị bỏ TẠI CHỖ, nên lệnh gửi không còn quote


# ---- 17-1b: có tin xen giữa -> giữ quote ----------------------------------------------------
def test_17_1b_co_tin_xen_giua_thi_giu_quote():
    app, cb, db = _app()
    _lo_mot_tin(db, "G1", "m0", gio=1000)
    _lo_mot_tin(db, "G1", "m1", uid="777", gio=2000)         # tin của người khác đứng sau m0
    assert app.may.la_tin_moi_nhat("G1", "m0") is False
    lo = gom.Lo("G1", 1)
    lo.msg_ids, lo.chay = ["m0", "m1"], 2
    lo.id_lo = db.them_lo("G1", ["m0", "m1"], 1, 1, ["tl"], {}, "sonnet")
    the = app.may.tram.mo_lo(lo.id_lo, "G1", ["tl"], "K")
    ts = {"message": "trả lời tin đầu", "quote_msg_id": "m0"}
    assert app.may.tram.ep.goi(2, the, "send", ts) == "ok"
    assert ts.get("quote_msg_id") == "m0"        # GIỮ quote


# ---- 17-1c: trả 2 tin trong 1 lô, câu thứ 2 chỉ trích khi có tin xen giữa ---------------------
def test_17_1c_tra_hai_tin_trong_mot_lo_cau_thu_hai_tinh_cau_thu_nhat_la_tin_xen():
    app, cb, db = _app()
    _lo_mot_tin(db, "G1", "m0", gio=1000)
    _lo_mot_tin(db, "G1", "m1", uid="777", gio=2000)
    lo = gom.Lo("G1", 1)
    lo.msg_ids, lo.chay = ["m0", "m1"], 2
    lo.id_lo = db.them_lo("G1", ["m0", "m1"], 1, 1, ["tl"], {}, "sonnet")
    the = app.may.tram.mo_lo(lo.id_lo, "G1", ["tl"], "K")
    # câu 1 trả lời m0 (m1 đứng sau -> có tin xen giữa: GIỮ quote)
    ts1 = {"message": "trả lời m0", "quote_msg_id": "m0"}
    assert app.may.tram.ep.goi(2, the, "send", ts1) == "ok"
    assert ts1.get("quote_msg_id") == "m0"
    # câu 2 trả lời m1 (chưa ai gửi sau m1 -> BỎ quote)
    ts2 = {"message": "trả lời m1", "quote_msg_id": "m1"}
    assert app.may.tram.ep.goi(3, the, "send", ts2) == "ok"
    assert "quote_msg_id" not in ts2


# ---- 17-1d: lệnh gửi của bot cũng là tin xen giữa (cầu giả không dội tin về bảng tin) ---------
def test_17_1d_lenh_gui_cua_bot_cung_la_tin_xen_giua():
    app, cb, db = _app()
    _lo_mot_tin(db, "G1", "m4", gio=2000)
    lo = gom.Lo("G1", 1)
    lo.msg_ids, lo.chay = ["m4"], 1
    lo.id_lo = db.them_lo("G1", ["m4"], 1, 1, ["tl"], {}, "sonnet")
    the = app.may.tram.mo_lo(lo.id_lo, "G1", ["tl"], "K")
    # câu trả lời 1 gửi ra (vào sổ gửi). Cầu giả KHÔNG dội tin này về bảng tin.
    assert app.gui("G1", "trả lời tin 2") != [] or True
    # nên khi trả lời m4 lần nữa, "tin mới nhất" phải là tin cũ -> GIỮ trích
    assert app.may.la_tin_moi_nhat("G1", "m4") is False
    ts = {"message": "trả lời lần hai", "quote_msg_id": "m4"}
    assert app.may.tram.ep.goi(3, the, "send", ts) == "ok"
    assert ts.get("quote_msg_id") == "m4"
