"""Đợt 6a: bảng hen, giờ/lặp, khoá chạy lặp, quyền nh, fm."""
import time
from datetime import datetime

from tests.helpers import tam
from zalobot.loi import db as kho, hen, kenh, quyen
from zalobot.nao import claude

T0 = datetime(2026, 12, 7, 10, 0).timestamp()  # thứ Hai


def test_gio_va_lap_doc_dung_va_sai_bi_tu_choi():
    assert hen.doc_hen("+3", "mot_lan", T0)[2] == T0 + 180
    assert hen.doc_hen("09:30", "mot_lan", T0)[1] == "2026-12-08 09:30"  # giờ đã qua hôm nay: sang mai
    lap, gio, ke = hen.doc_hen("11:00", ["T4", "T2"], T0)
    assert (lap, gio) == ("T2,T4", "11:00") and ke == datetime(2026, 12, 7, 11, 0).timestamp()
    assert hen.ke_tiep("T2", "09:00", T0) == datetime(2026, 12, 14, 9, 0).timestamp()
    for gio, lap in (("25:00", "hang_ngay"), ("+3", "hang_ngay"), ("2020-01-01 10:00", "mot_lan"), ("", "mot_lan"), ("10:00", "T9"), ("10:00", [])):
        assert not hen.kiem({"gio": gio, "lap": lap, "noi_dung": "a"}, T0)
    assert not hen.kiem({"gio": "+3", "lap": "mot_lan", "noi_dung": " "}, T0)


def test_khoa_chay_lap_mot_gio_hen_chi_mot_nguoi_chot_lap_doi_sang_lan_ke():
    db = kho.DB(tam() / "a.db")
    h = hen.Hen(db, lambda: T0)
    ma, _, _, _ = h.tao("G", "u", "10:30", "hang_ngay", "diem danh")
    r = h.den_han(T0 + 3600)[0]
    assert h.nhan(r) and not h.nhan(r)  # vòng thứ hai cùng giờ hẹn: 0 lần chạy lại
    h.doi(r, T0 + 3600, True)
    r2 = h.xem("G")[0]
    assert r2["ke"] == datetime(2026, 12, 8, 10, 30).timestamp() and r2["truoc"] == r["ke"] and ma == "h1"
    assert h.xoa("G", "h1") and h.xem() == [] and not h.xoa("G", "h1")


def test_ep_hen_chi_admin_nh_va_thread_cua_lo():
    db = kho.DB(tam() / "a.db")
    tr = kenh.Tram(db, lambda *a: None, [], rate_send=20)
    tin = {"gio": "+5", "lap": "mot_lan", "noi_dung": "nhac"}
    the_a = tr.mo_lo(1, "A", ["tl", "nh"], "", "admin")
    the_n = tr.mo_lo(2, "A", ["tl", "nh"], "")  # lô không có tin admin
    the_t = tr.mo_lo(3, "A", ["tl"], "", "admin")  # nh tắt
    g = lambda the, cc, **ts: tr.xu_ly({"lo": the, "cong_cu": cc, "tham_so": ts})  # noqa: E731
    assert "id=h1" in g(the_a, "hen_tao", **tin)["chu"]
    assert not g(the_n, "hen_tao", **tin)["ok"] and not g(the_t, "hen_tao", **tin)["ok"] and not g(the_n, "hen_xoa", id="h1")["ok"]
    assert g(the_n, "hen_xem")["ok"] and not g(the_t, "hen_xem")["ok"]
    the_b = tr.mo_lo(4, "B", ["tl", "nh"], "", "admin")
    assert not g(the_b, "hen_xoa", id="h1")["ok"] and len(tr.hen.xem()) == 1  # hẹn của nhóm khác
    assert tr.dong_lo(2)["tu_choi"] == ["ngoai_quyen", "ngoai_quyen"]


def test_hen_lo_tin_thu_khong_tao_khong_xoa():
    """Lô có tin thử không --gui: hen_tao/hen_xoa không đụng bảng hẹn (hẹn chạy về sau ở lô MỚI nên sẽ GỬI THẬT)."""
    db = kho.DB(tam() / "a.db")
    tr = kenh.Tram(db, lambda *a: None, [], rate_send=20)
    tin = {"gio": "+5", "lap": "mot_lan", "noi_dung": "nhac"}
    tr.dang_chan = lambda th: th == "A"      # nơi A đang có lô tin thử
    the_a = tr.mo_lo(1, "A", ["tl", "nh"], "", "admin")
    g = lambda the, cc, **ts: tr.xu_ly({"lo": the, "cong_cu": cc, "tham_so": ts})  # noqa: E731
    r = g(the_a, "hen_tao", **tin)
    assert r["ok"] is True and "tin thử" in r["chu"]
    assert tr.hen.xem("A") == []                                    # KHÔNG có hẹn nào được tạo
    ma = tr.hen.tao("A", "admin", "+5", "mot_lan", "hẹn có sẵn")[0]
    r = g(the_a, "hen_xoa", id=ma)
    assert r["ok"] is True and "tin thử" in r["chu"] and len(tr.hen.xem("A")) == 1  # hẹn CÒN
    r = g(the_a, "hen_xem")                                         # đọc thì vẫn chạy bình thường
    assert r["ok"] and ma in r["chu"]
    the_b = tr.mo_lo(2, "B", ["tl", "nh"], "", "admin")              # nơi không bị chặn: hẹn thật
    assert "id=h" in g(the_b, "hen_tao", **tin)["chu"] and len(tr.hen.xem("B")) == 1


def test_fm_argv_bypass_chi_khi_may_cho_con_lai_dontask_khong_bash():
    a = claude.lenh_claude(["tl", "fm"], "S", "haiku", "/c", "/m", "/h", fm=True)
    assert a[a.index("--permission-mode") + 1] == "bypassPermissions" and "--tools" not in a and "--restricted" not in a
    b = claude.lenh_claude(["tl", "fm"], "S", "haiku", "/c", "/m", "/h")
    assert b[b.index("--permission-mode") + 1] == "dontAsk" and "Bash" not in " ".join(b)
    assert quyen.bo_quyen_lo(["tl", "nh", "fm"])[0] == ["tl", "nh", "fm"]


def test_dat_nhom_fm_chi_chat_rieng_admin_va_can_xac_nhan_web_xoa_hen():
    from tests.loi.test_dieu_hanh import ADMIN, NHOM, RIENG, tao as tao_dh

    dh = tao_dh()[0]
    dh.dam_bao_nhom(NHOM, "nhom", "N")
    dh.dam_bao_nhom(RIENG, "rieng", "A")
    dh.db.kv_dat("chat_rieng_" + ADMIN, RIENG)
    dh.admin.admin = ADMIN
    assert dh.dat_nhom(NHOM, {"quyen": ["tl", "fm"], "xac_nhan_fm": True})[0] == 400  # nhóm
    assert dh.dat_nhom(RIENG, {"quyen": ["tl", "fm"]})[0] == 400  # thiếu xác nhận
    assert dh.dat_nhom(RIENG, {"quyen": ["tl", "fm"], "xac_nhan_fm": True})[0] == 200
    dh.hen.tao(NHOM, ADMIN, "+5", "mot_lan", "x")
    assert len(dh.ds_hen()["hen"]) == 1 and dh.xoa_hen("h1")[0] == 200 and dh.ds_hen()["hen"] == [] and dh.xoa_hen("h1")[0] == 404


# ---- đợt 6b: qt, ts, kb
def tram_6b(quyen=("tl", "qt", "ts", "kb")):
    db = kho.DB(tam() / "b.db")
    tr = kenh.Tram(db, lambda *a: None, [], rate_send=20)
    tr.hanh_dong = lambda thread, cc, ts: "ok " + cc
    return tr, db, tr.mo_lo(1, "A", list(quyen), "", "admin"), tr.mo_lo(2, "A", list(quyen), "")


def g6(tr, the, cc, **ts):
    return tr.xu_ly({"lo": the, "cong_cu": cc, "tham_so": ts})


def test_6b_qt_ts_kb_tu_choi_khong_admin_chua_tick_qua_20_uid_vuot_tran_0_lenh():
    tr, db, the_a, the_n = tram_6b()
    ra = []
    tr.hanh_dong = lambda thread, cc, ts: ra.append(cc) or "ok"
    assert g6(tr, the_a, "group_add_members", uids=["1", "2"])["ok"] and g6(tr, the_a, "find_user", phone="0912345678")["ok"]
    assert g6(tr, the_a, "friend_send_request", uid="5", msg="chao")["ok"] and ra == ["group_add_members", "find_user", "friend_send_request"]
    ra.clear()
    assert not g6(tr, the_n, "group_add_members", uids=["1"])["ok"]  # lô không có tin admin
    assert not g6(tr, the_a, "group_add_members", uids=[str(i) for i in range(21)])["ok"]  # quá 20 uid
    assert not g6(tr, the_a, "friend_send_request", uid="6", msg="x" * 151)["ok"] and not g6(tr, the_a, "find_user", phone="abc")["ok"]
    t2 = tram_6b(("tl",))
    assert not g6(t2[0], t2[2], "change_group_name", name="X")["ok"]  # chưa tick qt
    assert ra == []


def test_6b_tran_qt_5_gio_ts_10_ngay_kb_1_phut():
    tr, db, the, _ = tram_6b()
    n = [g6(tr, the, "pin_conversation_set", pin=True)["ok"] for _ in range(7)]
    assert n == [True] * 5 + [False] * 2 and db.hang("SELECT COUNT(*) FROM lenh_ngoai WHERE loai='qt'")[0] == 5
    assert [g6(tr, the, "friend_send_request", uid="7")["ok"] for _ in range(3)] == [True, False, False]  # 1/phút
    assert [g6(tr, the, "find_user", phone="0912345678")["ok"] for _ in range(11)] == [True] * 10 + [False]


def test_tram_ghi_gio_hanh_dong_mcp_cua_thread_cho_vong_nhan_ra_tin_he_thong_doi_ve():
    tr, db, the, _ = tram_6b()
    assert db.kv_lay("hd_A") == "" and g6(tr, the, "create_note", text="Hop", pin=True)["ok"] and int(db.kv_lay("hd_A")) > 0


def test_edit_note_bo_ghim_cung_rao_create_note_tran_qt_khoi_ghi_bo_ghim():
    from zalobot.loi import khoi

    tr, db, the, the_n = tram_6b()
    ra = []
    tr.hanh_dong = lambda thread, cc, ts: ra.append((cc, ts.get("pin"))) or "ok"
    assert g6(tr, the, "edit_note", topic_id="123", title="Hop", pin=False)["ok"] and ra == [("edit_note", False)]
    assert not g6(tr, the_n, "edit_note", topic_id="123", title="Hop", pin=False)["ok"]  # lô không có tin admin
    assert not g6(tr, the, "edit_note", topic_id="1 2", title="Hop", pin=False)["ok"] and not g6(tr, the, "edit_note", topic_id="1", title="Hop")["ok"]
    assert db.hang("SELECT COUNT(*) FROM lenh_ngoai WHERE cong_cu='edit_note'")[0] == 1  # tính vào trần qt
    kh, _ = khoi.khoi_tin("ABCD1234", "N", "nhom", "u0", ["u1"], [], ["tl", "qt"])
    assert "bỏ ghim" in kh


def test_note_edit_payload_pinact_2_khi_bo_ghim_va_create_tra_topic_id():
    from tests.zalo.test_trinh_duyet import tab

    t = tab([{"ok": True, "ma": 0, "du_lieu": {"data": {"id": "987"}}}, {"ok": True, "ma": 0}])
    t._hosts["group_board"] = ["https://gb.zalo.me"]
    assert t.note_create("42", "Hop", True) == "987"
    t.note_edit("42", "987", "Hop 2", False)
    a = t.page.ham.goi[-1][1]
    assert a["duong"] == "/api/board/topic/updatev2" and a["tham"]["pinAct"] == 2 and a["tham"]["topicId"] == "987"


def test_note_list_chi_doc_khong_tinh_tran_can_admin_khoi_ghi_xem_danh_sach_va_payload():
    from zalobot.loi import khoi
    from tests.zalo.test_trinh_duyet import tab

    tr, db, the, the_n = tram_6b()
    ra = []
    tr.hanh_dong = lambda thread, cc, ts: ra.append(cc) or "[]"
    assert g6(tr, the, "note_list")["ok"] and ra == ["note_list"]
    assert not g6(tr, the_n, "note_list")["ok"]  # lô không có tin admin
    assert db.hang("SELECT COUNT(*) FROM lenh_ngoai WHERE cong_cu='note_list'")[0] == 0  # đọc: không tính trần
    kh, _ = khoi.khoi_tin("ABCD1234", "N", "nhom", "u0", ["u1"], [], ["tl", "qt"])
    assert "xem danh sách ghi chú" in kh
    items = [{"boardType": 1, "data": {"id": "7", "params": "{\"title\": \"Hop thu Hai\"}", "pinned": 1}},
             {"boardType": 3, "data": {"poll_id": 1}}, {"boardType": 1, "data": {"id": "8", "params": {"title": "B"}}}]
    t = tab([{"ok": True, "ma": 0, "du_lieu": {"data": {"items": items, "count": 3}}}])
    t._hosts["group_board"] = ["https://gb.zalo.me"]
    assert t.note_list("42") == [{"topic_id": "7", "title": "Hop thu Hai", "da_ghim": True}, {"topic_id": "8", "title": "B", "da_ghim": None}]
    assert t.page.ham.goi[-1][1]["duong"] == "/api/board/list"
