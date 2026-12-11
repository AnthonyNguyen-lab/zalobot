import json

from tests.helpers import tam
from zalobot.loi import he_thong, kenh, mcp, mcp_may, db as kho


def tao(quyen=("tl", "tc")):
    db = kho.DB(tam() / "a.db")
    for i in range(3):
        db.luu_tin({"msg_id": f"m{i}", "thread": "A", "uid": "u", "ten": "An", "chu": f"tin {i}", "gio": 1000 + i, "loai": "nhom"})
    gui = []
    tr = kenh.Tram(db, lambda th, chu, q: gui.append((th, chu)), ["bi.mat@x.invalid"], rate_send=20)
    return tr, tr.mo_lo(1, "A", quyen), gui


def goi(tr, the, cc, **ts):
    return tr.xu_ly({"lo": the, "cong_cu": cc, "tham_so": ts})


def test_d2_tram_send_di_dung_thread_va_ghi_nhan():
    tr, the, gui = tao()
    assert goi(tr, the, "send", message="chào cả nhóm")["ok"]
    assert gui == [("A", "chào cả nhóm")]
    r = tr.dong_lo(1)
    assert r["gui"] == [{"thread": "A", "chu": "chào cả nhóm"}] and r["tu_choi"] == []


def test_d2_tram_loc_chan_bi_mat_khong_gui_va_dem_loc():
    tr, the, gui = tao()
    r = goi(tr, the, "send", message="email là bi.mat@x.invalid nhé")
    assert not r["ok"] and gui == []
    assert tr.dong_lo(1)["loc"] == 1


def test_d2_tram_tu_choi_khoa_cam_va_the_sai_khong_gui():
    tr, the, gui = tao()
    assert not goi(tr, the, "send", message="a", thread_id="B")["ok"]
    assert not goi(tr, "the-gia", "send", message="a")["ok"]
    assert gui == [] and tr.dong_lo(1)["tu_choi"] == ["tham_so_cam"]


def test_d2_tram_ngoai_quyen_khong_co_tc_thi_messages_bi_chan():
    tr, the, _ = tao(("tl",))
    assert goi(tr, the, "messages", limit=5)["loi"] == mcp_loi("ngoai_quyen")


def mcp_loi(ma):
    return kenh.LOI[ma]


def test_d2_tram_messages_chi_thread_cua_lo_va_tin_tay_chan_send():
    tr, the, gui = tao()
    r = json.loads(goi(tr, the, "messages", limit=2)["chu"])
    assert [x["msg_id"] for x in r] == ["m1", "m2"]
    tr.tin_tay("A")
    assert not goi(tr, the, "send", message="muộn rồi")["ok"] and gui == []


def test_d2_tram_rate_send_cau_bao_dung():
    tr, the, _ = tao()
    tr.ep.rate = 1
    assert goi(tr, the, "send", message="một")["ok"]
    assert goi(tr, the, "send", message="hai")["loi"] == "rate limit send: quá 1 lần/phút (đổi bằng env ZALO_RATE_SEND)"


def test_d2_rate_tu_env_sai_kieu_ve_20_khong_tat():
    assert [mcp.rate_tu_env(x) for x in ("abc", "-1", "", "0", "7")] == [20, 20, 20, 0, 7]


def test_d2_mcp_may_schema_khong_co_khoa_cam():
    ten = {c["name"] for c in mcp_may.cong_cu()}
    assert ten == set(mcp.CONG_CU)
    for c in mcp_may.cong_cu():
        khoa = {k.replace("_", "").lower() for k in c["inputSchema"]["properties"]}
        mo = {"send": {"files"}, "friend_send_request": {"uid"}}.get(c["name"], set())  # đợt 3: files chỉ ở send; đợt 6: uid đích chỉ ở kb
        assert not khoa & (mcp.KHOA_CAM - mo)


def test_d2_mcp_may_di_het_duong_kenh_that():
    tr, the, gui = tao()
    duong, dung = kenh.bat_may_chu(tr)
    env = {"ZALOBOT_KENH": duong, "ZALOBOT_KENH_THE": tr.the_kenh, "ZALOBOT_THE_LO": the}
    try:
        goi_ = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "send", "arguments": {"message": "qua kênh"}}}
        r = mcp_may.xu_ly(goi_, env)
        assert r["result"]["isError"] is False and gui == [("A", "qua kênh")]
        env2 = {**env, "ZALOBOT_KENH_THE": "sai"}
        assert mcp_may.xu_ly(goi_, env2)["result"]["isError"] is True and len(gui) == 1
        assert mcp_may.xu_ly({"jsonrpc": "2.0", "method": "notifications/initialized"}, env) is None
        khoi_tao = mcp_may.xu_ly({"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {}}, env)
        assert khoi_tao["result"]["serverInfo"]["name"] == "zalo"
    finally:
        dung.set()


def test_d2_he_thong_khoi_an_toan_dau_va_nhac_cuoi():
    t = he_thong.ghep("Vai: trợ lý lớp")
    assert t.startswith("KHỐI AN TOÀN") and "Vai: trợ lý lớp" in t and t.rstrip().endswith("reply done hoặc skip.")


def test_d2_tram_send_co_trich_tin_co_trong_bang_tin_di_qua_con_tin_khac_thread_bi_chan():
    # đường thật: Tram tra bảng tin (không dựa vào Ep.tin_cua do chay_ca nạp)
    tr, the, gui = tao()
    assert goi(tr, the, "send", message="trả lời", quote_msg_id="m1")["ok"]
    r = goi(tr, the, "send", message="trích lạ", quote_msg_id="m-khong-co")
    assert not r["ok"] and "không trích" in r["loi"]
    tr.db.luu_tin({"msg_id": "mB", "thread": "B", "uid": "u", "ten": "An", "chu": "x", "gio": 5000, "loai": "nhom"})
    assert not goi(tr, the, "send", message="trích nhóm khác", quote_msg_id="mB")["ok"]
    assert gui == [("A", "trả lời")]
