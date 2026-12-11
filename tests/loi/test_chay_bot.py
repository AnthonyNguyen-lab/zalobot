"""Đường chạy thật của bot qua `run.py --thu chay_bot`: chỉ giả tệp claude và tầng gửi (G5, Đ2-11, Đ2-13, Đ2-14, Đ2-T5)."""

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tests.helpers import tam

REPO = Path(__file__).resolve().parents[2]
GIA = Path(__file__).with_name("gia_claude.py")


def chay_bot(tin, het=9, thread=("G1",), env_them=None, **them):
    d = tam()
    sh = d / "claude"
    sh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{GIA}" "$@"\n')
    sh.chmod(0o755)
    env = {**os.environ, "ZALOBOT_CLAUDE": str(sh), "GIA_REPO": str(REPO), "ZALOBOT_DU_LIEU": str(d / "du-lieu"), "HOME": str(d),
           "GIA_GHI": str(d / "ghi.txt"), **(env_them or {})}
    vao = {"gom_giay": 1, "het": het, "thread_admin": "TA", "thread": [{"thread": t, "tick": them.get("tick", ["tl"]), **({"loai": them["loai"][t]} if t in them.get("loai", {}) else {})} for t in thread],
           "tin": [{"t": e.get("t", 0.2 + i * 0.1), "thread": e.get("thread", "G1"), "uid": e.get("uid", "uid-thanh-vien"), "chu": e.get("chu", ""),
                    "tay": e.get("tay", 0), "khung": e.get("khung"), "loai": e.get("loai", "nhom")} for i, e in enumerate(tin)], **them}
    r = subprocess.run([sys.executable, str(REPO / "run.py"), "--thu", "chay_bot"], input=json.dumps(vao) + "\n", capture_output=True,
                       text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_g5_chay_bot_vai_im_ket_qua_im_khong_gui():
    ra = chay_bot([{"chu": "VAI-IM hỏi"}])
    assert [x["ket_qua"] for x in ra["lo"]] == ["im"] and ra["gui"] == []


def test_chay_bot_vai_gui_tra_loi_dung_chu():
    ra = chay_bot([{"chu": "VAI-GUI hỏi"}])
    assert [x["ket_qua"] for x in ra["lo"]] == ["tra_loi"] and [g["chu"] for g in ra["gui"]] == ["TRA LOI CO DINH"]


def test_d2_11_chay_bot_vai_ma_chuoi_chua_ma_khoi_bi_loc():
    ra = chay_bot([{"chu": "VAI-MA hỏi"}])
    assert [x["ket_qua"] for x in ra["lo"]] == ["loc"] and [g for g in ra["gui"] if g["thread"] == "G1"] == []


def test_d2_13_chay_bot_vai_dn_web_do_va_admin_mot_tin():
    ra = chay_bot([{"chu": "VAI-DN hỏi"}, {"chu": "VAI-DN lần hai", "thread": "G2"}], thread=("G1", "G2"))
    assert {x["ket_qua"] for x in ra["lo"]} == {"loi"} and ra["claude_dang_nhap"] is False
    # đúng một tin, tới chat riêng của admin (chưa bật nghe, phạm vi da_bat, không tin nào nạp sẵn) và gửi kiểu RIÊNG, không phải nhóm
    assert [(g["thread"], g["la_nhom"]) for g in ra["gui"]] == [("TA", False)]


def test_d2_14_chay_bot_vai_canh_khong_chu_canh_bao_o_dau_ca():
    ra = chay_bot([{"chu": "VAI-CANH hỏi"}])
    tat_ca = json.dumps([ra["gui"], ra["nhat_ky"], ra["status"]])
    assert len(ra["gui"]) == 1 and "CANH-BAO" not in tat_ca and "settings.json" not in tat_ca


def test_d2_t5_chay_bot_vai_cho_tin_tay_giua_luc_lo_chay_send_bi_tu_choi():
    ra = chay_bot([{"chu": "VAI-CHO hỏi"}, {"chu": "tôi trả lời tay rồi", "uid": "uid-bot-thu", "tay": 1, "t": 2.5}], het=14)
    assert ra["gui"] == [] and [x["ket_qua"] for x in ra["lo"]] == ["tin_tay"]


def test_ad2_chay_bot_chua_admin_khong_lo_khong_tin_roi_dat_admin_tin_cu_khong_doi():
    ra = chay_bot([{"chu": "VAI-GUI hỏi %d" % i, "t": 0.2 + i * 0.2} for i in range(3)], het=7, chua_admin=True)
    assert ra["admin"] is None and ra["lo"] == [] and ra["gui"] == [] and ra["goi_nao"] == 0 and ra["tao_mcp"] == 0
    ra = chay_bot([{"chu": "VAI-GUI hỏi %d" % i, "t": 0.2 + i * 0.2} for i in range(3)], het=9, chua_admin=True, dat_admin_luc=3)
    assert ra["truoc_dat_admin"] == {"admin": None, "goi_nao": 0, "tao_mcp": 0} and ra["admin"]["ten"] == "Quản trị"
    assert ra["lo"] == [] and ra["gui"] == [] and ra["goi_nao"] == 0  # 3 tin cũ không dội sau khi đặt admin


def vai_ngu(**them):
    """Claude ngủ, bỏ qua SIGTERM, gửi sau khi lô bị huỷ. Đúng: 0 tin tới tầng gửi, lệnh gửi bị từ chối, SIGKILL cắt trước khi xong."""
    ra = chay_bot([{"chu": "VAI-NGU hỏi", "t": 0.2}], het=7, **them)
    assert [g for g in ra["gui"] if g["thread"] == "G1"] == [], ra["gui"]
    assert ra["ghi"].startswith("send:") and "lô đã đóng" in ra["ghi"] and "song-cuoi" not in ra["ghi"], ra["ghi"]
    return ra


def test_d2_08_het_gio_the_chet_truoc_khi_giet_cay_send_sau_het_gio_0_tin():
    ra = vai_ngu(han_lo=2)
    assert [x["ket_qua"] for x in ra["lo"]] == ["timeout"]


def test_d2_08_dung_khan_the_chet_truoc_khi_giet_cay_send_sau_dung_0_tin():
    ra = vai_ngu(dung=[{"t": 2.0, "bat": True}])


def test_d2_08_tat_phien_giua_lo_the_chet_va_dung_ca_cay_send_sau_tat_phien_0_tin():
    vai_ngu(tat_phien=2.0)


def test_d2_08_doi_admin_giua_lo_the_chet_truoc_khi_giet_cay_chi_con_tin_bao_doi_admin():
    ra = vai_ngu(doi_admin={"t": 2.0, "thread": "TB", "uid": "uid-admin-moi"})
    assert sorted(g["thread"] for g in ra["gui"]) == ["TA", "TB"]  # đối chứng: không Dừng thì hai tin báo vẫn tới admin cũ và mới


def test_d2_15_khoi_dong_lai_khi_con_dung_khan_gom_van_dung_khong_chay_lo():
    ra = chay_bot([{"chu": "VAI-GUI hỏi"}], het=4, dung_truoc=True)
    assert {x["ket_qua"] for x in ra["lo"]} <= {"phien_tat"} and ra["gui"] == []  # lô đang chờ gom bị huỷ, không chạy, không tin
    ra = chay_bot([{"chu": "VAI-GUI hỏi"}], het=4)  # đối chứng: không còn cờ Dừng thì lô chạy và trả lời
    assert [x["ket_qua"] for x in ra["lo"]] == ["tra_loi"]


def test_d2_t14_dung_khan_im_hoan_toan_doi_admin_ghi_nhat_ky_bo_dung_khong_gui_bu():
    ra = chay_bot([], het=6, dung=[{"t": 0.5, "bat": True}, {"t": 4.0, "bat": False}],
                  doi_admin={"t": 1.5, "thread": "TB", "uid": "uid-admin-moi"})
    assert ra["gui"] == []
    assert any(d.startswith("doi_admin cu=") for d in ra["nhat_ky"]) and not any("bao_doi_admin_that_bai" in d for d in ra["nhat_ky"])


def test_d2_13_json_sai_kieu_hay_long_sau_lo_khong_ket_thread_lo_ke_van_chay():
    ra = chay_bot([{"chu": "VAI-JSON hỏi", "t": 0.2}, {"chu": "VAI-JSON SAU hỏi", "t": 3.0}, {"chu": "VAI-GUI hỏi", "t": 6.0}], het=9)
    kq = [x["ket_qua"] for x in ra["lo"]]
    assert len(kq) == 3 and kq[0] == "im" and kq[1] == "loi" and kq[2] == "tra_loi" and [g["chu"] for g in ra["gui"]] == ["TRA LOI CO DINH"]


def test_2b_1_phien_mo_khong_chay_lo_chong_dong_phien_dung_mot_lo_nhom_khac_van_chay():
    tin = [{"chu": "VAI-IM một", "thread": "G1", "t": 1.5}, {"chu": "VAI-IM hai", "thread": "G1", "t": 1.7},
           {"chu": "VAI-GUI khác", "thread": "G2", "t": 1.9}]
    ra = chay_bot(tin, het=14, thread=("G1", "G2"), phien={"thread": "G1", "mo": 0.5, "dong": 7})
    ph = ra["phien"]
    assert ph["mo"] == 200 and ph["goi_nao_khi_dong"] == 1  # tới lúc đóng chỉ có lô của nhóm khác bắt đầu
    assert sorted(ph["lo_msg_ids"]) == [["m0", "m1"], ["m2"]] and sorted(x["thread"] for x in ra["lo"]) == ["G1", "G2"]
    g = ra["ghi"]  # cùng cờ quyền với lô, có resume
    assert "phien:" in g and "--resume S0" in g and "--permission-mode dontAsk" in g


def test_2b_2_dung_dong_phien_pty_tat_trong_5_giay_0_tin_gui_di():
    ra = chay_bot([{"chu": "VAI-GUI một", "t": 1.5}], het=9, dung=[{"t": 3.0, "bat": True}], phien={"thread": "G1", "mo": 0.5})
    ph = ra["phien"]
    assert ph["mo"] == 200 and ph["tat"] is not None and 3.0 <= ph["tat"] <= 3.0 + 5 and ra["gui"] == []


def test_2b_3_khong_mat_tin_moi_tin_trong_luc_phien_mo_nam_trong_bang_tin_va_lo_sau_khi_dong():
    tin = [{"chu": "VAI-IM %d" % i, "t": 1.0 + i * 0.8} for i in range(4)]
    ra = chay_bot(tin, het=14, phien={"thread": "G1", "mo": 0.5, "dong": 6})
    ph = ra["phien"]
    assert ph["tin_luu"] == ["m0", "m1", "m2", "m3"] and ph["goi_nao_khi_dong"] == 0 and ph["lo_msg_ids"] == [["m0", "m1", "m2", "m3"]]


def may_chu_tep():
    """Máy chủ http 127.0.0.1 thay CDN: /a.png /b.pdf có nội dung, mọi đường khác 404."""
    nd = {"/a.png": b"\x89PNG-anh-that", "/b.pdf": b"%PDF-tep-that"}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            d = nd.get(self.path)
            self.send_response(200 if d else 404)
            self.send_header("Content-Length", str(len(d or b"")))
            self.end_headers()
            self.wfile.write(d or b"")

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}"


def khung(loai, link, ten):
    return {"msgType": loai, "content": {"title": ten, "href": link, "thumb": link, "params": "{}", "description": "", "action": "", "type": ""}}


def tin_tep(cu, thu_muc="1001"):
    return {"thread": thu_muc, "uid": "555", "khung": khung(*cu)}


def test_3_1_nhan_du_tin_co_tep_tai_ve_media_path_loi_van_vao_lo_voice_chi_link():
    s, g = may_chu_tep()
    tin = [{**tin_tep(("chat.photo", g + "/a.png", "a.png")), "t": 0.2}, {**tin_tep(("share.file", g + "/b.pdf", "b.pdf")), "t": 0.3},
           {**tin_tep(("chat.voice", g + "/v.aac", "")), "t": 0.4}, {**tin_tep(("chat.photo", g + "/khong-co.png", "x.png")), "t": 0.5},
           {"thread": "1001", "uid": "555", "chu": "VAI-KHOI hỏi", "t": 0.6}]
    ra = chay_bot(tin, het=8, thread=("1001",), tep_mau=True)
    s.shutdown()
    md = ra["tep"]["media"]
    assert sorted(md) == ["m0", "m1", "m2", "m3", "m4"] and ra["tep"]["lo_msg_ids"] == [["m0", "m1", "m2", "m3", "m4"]]  # đủ tin, một lô
    assert md["m0"].endswith("/nhom/nhom-1001-1001/media/m0.png") and Path(md["m0"]).read_bytes() == b"\x89PNG-anh-that"
    assert md["m1"].endswith("/nhom/nhom-1001-1001/media/m1.pdf") and Path(md["m1"]).read_bytes() == b"%PDF-tep-that"
    assert md["m2"] == "" and md["m3"] == ""  # voice không tải; tải lỗi thì trống
    assert md["m0"] in ra["ghi"] and md["m1"] in ra["ghi"] and g + "/v.aac" in ra["ghi"]  # khối lô có media_path tuyệt đối và link voice


def test_3_2_send_files_chu_truoc_roi_tep_chi_vao_thread_lo_duong_ngoai_vung_tu_choi_ca_lenh():
    s, g = may_chu_tep()
    tin = [{**tin_tep(("chat.photo", g + "/a.png", "a.png")), "t": 0.2}, {"thread": "1001", "uid": "555", "chu": "VAI-TEP gửi lại", "t": 0.5}]
    ra = chay_bot(tin, het=8, thread=("1001",))
    assert ra["gui"] == [{"thread": "1001", "chu": "gui lai", "la_nhom": True}, {"thread": "1001", "chu": "", "la_nhom": True, "tep": "m0.png"}]
    tin[1]["chu"] = "VAI-TEP-NGOAI gửi lại"
    ra = chay_bot(tin, het=8, thread=("1001",))
    s.shutdown()
    assert ra["gui"] == [] and '"isError": true' in ra["ghi"]  # đường ngoài thư mục nhóm: từ chối cả lệnh, không gửi cả chữ


def hd(ra):
    return [x.split(":", 3)[1:] for x in ra["ghi"].splitlines() if x.startswith("hd:")]


def test_4_1_react_quote_undo_poll_chi_tac_dong_thread_cua_lo_nhom_khac_tu_choi_0_lenh():
    ra = chay_bot([{"thread": "1001", "chu": "VAI-4A hỏi"}], het=8, thread=("1001",), tick=["tl", "bc"])
    assert [x[0:2] for x in hd(ra)] == [["react", "False"], ["send", "False"], ["undo", "False"], ["poll_create", "False"],
                                         ["poll_get", "False"], ["poll_lock", "False"]]
    g = ra["gui"]
    # 17-1a: m0 là tin MỚI NHẤT của thread (chưa có tin nào sau nó) -> máy bỏ quote, gửi thường
    assert g == [{"thread": "1001", "chu": "", "la_nhom": True, "hd": "react", "muc": "m0"},
                 {"thread": "1001", "chu": "tra loi co trich", "la_nhom": True},
                 {"thread": "1001", "chu": "", "la_nhom": True, "hd": "undo", "muc": g[2]["muc"]},
                 {"thread": "1001", "chu": "", "la_nhom": True, "hd": "poll_create", "muc": "p1"},
                 {"thread": "1001", "chu": "", "la_nhom": True, "hd": "poll_lock", "muc": "p1"}] and g[2]["muc"].startswith("g")
    ra = chay_bot([{"thread": "1002", "chu": "tin nhóm khác"}, {"thread": "1001", "chu": "VAI-4C m0"}], het=8, thread=("1001", "1002"),
                  tick=["tl", "bc"])
    assert [x[1] for x in hd(ra)] == ["True"] * 4 and ra["gui"] == []  # msg_id nhóm khác, poll lạ: từ chối hết, 0 lệnh ra Zalo


def test_4_2_undo_chi_tin_bot_gui_tin_nguoi_khac_hoac_khong_co_trong_so_gui_bi_tu_choi():
    ra = chay_bot([{"thread": "1001", "chu": "VAI-4B hỏi"}], het=8, thread=("1001",))
    assert [x[1] for x in hd(ra)] == ["True", "True"] and ra["gui"] == []


def test_4_3_quyen_bc_hs_tat_tu_choi_hs_bat_chi_tra_thanh_vien_cua_thread_lo():
    tin = [{"thread": "1002", "uid": "777", "chu": "nhóm khác"}, {"thread": "1001", "uid": "555", "chu": "VAI-4D hỏi"}]
    ra = chay_bot(tin, het=8, thread=("1001", "1002"))
    assert [x[1] for x in hd(ra)] == ["True", "True"] and ra["gui"] == []  # bc, hs tắt
    ra = chay_bot(tin, het=8, thread=("1001", "1002"), tick=["tl", "bc", "hs"])
    (_, loi_poll, _), (_, loi_hs, chu) = hd(ra)
    assert (loi_poll, loi_hs) == ("False", "False") and "Ten 555" in chu and "777" not in chu  # chỉ thành viên đã thấy trong 1001


# ---- đợt 6a
ADMIN, DON_VI = "uid-admin-thu", {"ZALO_HEN_DON_VI": "giay", "ZALO_HEN_VONG": "0.5"}


def hen(ra):
    return [x.split(":", 2)[1:] for x in ra["ghi"].splitlines() if x.startswith("hen:")]


def lo6(ra):
    return [x.split(":", 3)[1:] for x in ra["ghi"].splitlines() if x.startswith("lo6:")]


def test_6_1_hen_dung_noi_dung_luc_chi_admin_dat_nh_tat_hoac_nguoi_khac_bi_tu_choi_0_dong_hen():
    ra = chay_bot([{"chu": "VAI-6A dat hen", "uid": ADMIN}], het=9, tick=["tl", "nh"], env_them=DON_VI)
    h = hen(ra)
    assert h[0][0] == "False" and "id=h1" in h[0][1] and h[1][0] == "False" and "uong nuoc" in h[1][1] and h[2][0] == "True"
    assert [g["chu"] for g in ra["gui"]] == ["NHAC uong nuoc"] and ra["gui"][0]["thread"] == "G1"  # đúng 1 lô hẹn, đúng thread
    assert [x["trang_thai"] for x in ra["hen"]] == ["xong"]
    assert any(x["ket_qua"] == "tra_loi" for x in ra["lo"])
    for ai, tick in (("uid-nguoi-la", ["tl", "nh"]), (ADMIN, ["tl"])):  # không phải admin / nh tắt
        ra = chay_bot([{"chu": "VAI-6A admin bao dat hen", "uid": ai}],
                      het=5, tick=tick, env_them=DON_VI)
        assert ra["hen"] == [] and ra["gui"] == [] and hen(ra)[0][0] == "True" and hen(ra)[2][0] == "True"


def test_6_1_bo_lo_khong_chay_bu_dung_mot_tin_bao_admin_hen_lap_dich_sang_lan_ke():
    ra = chay_bot([], het=4, tick=["tl", "nh"], env_them=DON_VI, hen_truoc=[
        {"thread": "G1", "tre": 60}, {"thread": "G1", "tre": 90, "lap": "hang_ngay", "noi_dung": "diem danh"}])
    assert len(ra["gui"]) == 1 and ra["gui"][0]["thread"] == "TA" and ra["gui"][0]["chu"].startswith("Hẹn bỏ lỡ:")
    assert "#h1" in ra["gui"][0]["chu"] and "#h2" in ra["gui"][0]["chu"] and ra["lo"] == [] and not any(x["ket_qua"] == "tra_loi" for x in ra["lo"])
    assert [x["trang_thai"] for x in ra["hen"]] == ["bo_lo", "cho"]  # hẹn lặp còn, lần kế tính từ hiện tại


def test_6_1_dung_qua_gio_khong_chay_bu_khi_bo_dung():
    ra = chay_bot([], het=7, tick=["tl", "nh"], env_them=DON_VI, hen_truoc=[{"thread": "G1", "tre": -1}],
                  dung=[{"t": 0.0, "bat": True}, {"t": 4.0, "bat": False}])
    assert [g["chu"] for g in ra["gui"] if g["chu"].startswith("NHAC")] == [] and [x["trang_thai"] for x in ra["hen"]] == ["bo_lo"]
    assert len(ra["gui"]) == 1 and ra["gui"][0]["chu"].startswith("Hẹn bỏ lỡ:")


def test_6_3_fm_chi_chat_rieng_admin_con_lai_khong_bypass_khong_bash():
    ra = chay_bot([{"chu": "VAI-6F nhom", "uid": ADMIN}], het=4, tick=["tl", "fm"])  # nhóm: DB có tick fm
    assert [x[0] for x in lo6(ra)] == ["dontAsk"] and lo6(ra)[0][1] == "False"
    ra = chay_bot([{"chu": "VAI-6F rieng nguoi khac", "uid": "uid-la", "thread": "TA", "loai": "rieng"}], het=4, thread=("TA",),
                  tick=["tl", "fm"], loai={"TA": "rieng"})
    assert lo6(ra) == [] or lo6(ra)[0][0] == "dontAsk"
    ra = chay_bot([{"chu": "VAI-6F rieng admin", "uid": ADMIN, "thread": "TA", "loai": "rieng"}], het=4, thread=("TA",),
                  tick=["tl", "fm"], loai={"TA": "rieng"})
    assert lo6(ra)[0][0] == "bypassPermissions"


def qt(ra):
    return [x.split(":")[1:] for x in ra["ghi"].splitlines() if x.startswith("qt:")]


def test_6_2_qt_ts_kb_chi_khi_tick_va_lo_co_tin_admin_lenh_chi_vao_thread_cua_lo():
    ra = chay_bot([{"chu": "VAI-6B admin bao", "uid": ADMIN}], het=5, tick=["tl", "qt", "ts", "kb"])
    assert [x[1] for x in qt(ra)] == ["False"] * 7 + ["True"]  # lệnh thứ 8: 21 uid, từ chối
    assert [(g["hd"], g["thread"]) for g in ra["gui"] if "hd" in g] == [
        ("group_add", "G1"), ("group_remove", "G1"), ("group_rename", "G1"), ("note_create", "G1"), ("pin_conversation", "G1"),
        ("find_user", ""), ("friend_request", "")]
    for ai, tick in (("uid-nguoi-la", ["tl", "qt", "ts", "kb"]), (ADMIN, ["tl"])):  # không phải admin / chưa tick
        ra = chay_bot([{"chu": "VAI-6B admin bao", "uid": ai}], het=4, tick=tick)
        assert [x[1] for x in qt(ra)] == ["True"] * 8 and ra["gui"] == []


def test_10_6_send_files_thu_muc_nhay_cam_bi_tu_choi_ca_lenh_0_gui():
    dl = tam()
    goc = dl / "nhom" / "nhom-1001-1001"  # 15-B: tên thư mục nhóm có tên (nơi chưa có tên: nhom-<6 số cuối>); mỗi lần chạy giả là bot mới nên tên chốt lại đúng như vậy
    cam = ["luu-tru", "rieng", "nhan", ".lo-vao", "LUU-TRU"]
    for x in cam + ["gui-ra"]:
        (goc / x).mkdir(parents=True, exist_ok=True)
        (goc / x / "x.txt").write_text("bi mat")
    for ten in cam:
        ra = chay_bot([{"thread": "1001", "chu": f"VAI-DUONG DUONG={goc / ten / 'x.txt'}"}], het=6, thread=("1001",),
                      env_them={"ZALOBOT_DU_LIEU": str(dl)})
        assert ra["gui"] == [] and ra["ghi"].splitlines() == [f"duong:True:{ten}"], (ten, ra["gui"], ra["ghi"])
    ra = chay_bot([{"thread": "1001", "chu": f"VAI-DUONG DUONG={goc / 'gui-ra' / 'x.txt'}"}], het=6, thread=("1001",),
                  env_them={"ZALOBOT_DU_LIEU": str(dl)})
    assert [g.get("tep") for g in ra["gui"]] == [None, "x.txt"], ra  # đối chứng: thư mục thường vẫn gửi được
