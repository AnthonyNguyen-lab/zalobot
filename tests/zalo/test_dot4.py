"""Đợt 4: payload gọi API web như zca-js 2.3.0 (react, quote, undo, poll, hồ sơ), bản gốc tin_tho, hồ sơ theo uid, messages text."""
import json
import time

from tests.helpers import tam
from tests.zalo.test_trinh_duyet import tab
from zalobot.loi import kenh, mcp
from zalobot.loi.db import DB
from zalobot.zalo import cam_xuc, luong

OK = {"ok": True, "ma": 0}


def goi_cuoi(t):
    return t.page.ham.goi[-1][1]


def test_react_nhom_dung_host_reaction_duong_va_message_json():
    t = tab([OK])
    t._hosts["reaction"] = ["https://r.chat.zalo.me"]
    t.react("42", "111", "222", True, "LIKE")
    a = goi_cuoi(t)
    m = json.loads(a["tham"]["react_list"][0]["message"])
    assert a["host"] == "https://r.chat.zalo.me" and a["duong"] == "/api/group/reaction" and a["tham"]["grid"] == "42"
    assert m == {"rMsg": [{"gMsgID": 111, "cMsgID": 222, "msgType": 1}], "rIcon": "/-strong", "rType": 3, "source": 6}


def test_cam_xuc_nhan_ten_hoac_ky_hieu_la_thi_loi():
    assert cam_xuc.tim("heart") == cam_xuc.tim("/-heart") == ("/-heart", 5) and len(cam_xuc.CAM_XUC) >= 50
    try:
        cam_xuc.tim("khong-co")
    except ValueError as e:
        assert str(e) == "icon_la"


def test_quote_dung_duong_quote_va_truong_qmsg():
    t = tab([OK])
    t.send("42", "tra loi", True, 7, quote={"uid": "555", "msg_id": "9", "cli": "8", "gio": 1700, "chu": "goc"})
    a = goi_cuoi(t)
    assert a["duong"] == "/api/group/quote" and a["tham"]["qmsgId"] == "9" and a["tham"]["qmsgCliId"] == "8" and a["tham"]["qmsg"] == "goc"
    assert a["tham"]["qmsgOwner"] == "555" and a["tham"]["qmsgTs"] == 1700 and a["tham"]["qmsgType"] == 1


def test_undo_nhom_va_rieng():
    t = tab([OK])
    t.undo("42", "9", "8", True)
    a = goi_cuoi(t)
    assert a["duong"] == "/api/group/undomsg" and a["tham"]["msgId"] == "9" and a["tham"]["cliMsgIdUndo"] == "8" and a["tham"]["grid"] == "42"
    t.undo("42", "9", "8", False)
    assert goi_cuoi(t)["duong"] == "/api/message/undo" and goi_cuoi(t)["tham"]["toid"] == "42"


def test_poll_create_lay_poll_id_trong_phan_hoi_va_get_lock():
    t = tab([{**OK, "du_lieu": {"error_code": 0, "data": {"poll_id": 12345}}}])
    assert t.poll_create("42", "Q?", ["a", "b"]) == "12345"
    a = goi_cuoi(t)
    assert a["duong"] == "/api/poll/create" and a["tham"]["group_id"] == "42" and a["tham"]["options"] == ["a", "b"]
    t = tab([{**OK, "du_lieu": {"data": {"question": "Q?", "closed": False, "options": [{"content": "a", "votes": 2}]}}}])
    assert t.poll_get("12345") == {"question": "Q?", "closed": False, "options": [{"content": "a", "votes": 2}]}
    t.poll_lock("12345")
    assert goi_cuoi(t)["duong"] == "/api/poll/end"


def test_members_get_tren_url_va_doc_profiles():
    t = tab([{**OK, "du_lieu": {"data": {"profiles": {"555": {"id": "555_0", "displayName": "Max", "zaloName": "M", "avatar": "http://a"}}}}}])
    t._hosts["profile"] = ["https://p.chat.zalo.me"]
    r = t.members(["555"])
    a = goi_cuoi(t)
    assert r == [{"id": "555", "displayName": "Max", "zaloName": "M", "avatar": "http://a"}]
    assert a["duong"] == "/api/social/group/members" and a["lay"] is True and a["tham"]["friend_pversion_map"] == ["555_0"]


def test_tin_tho_luu_khung_goc_va_don_sau_30_ngay():
    db = DB(str(tam() / "t.db"))
    bd = luong.BoDoc("1000")
    bd.xu_ly(json.dumps({"cmd": 521, "encrypt": 0, "data": {"groupMsgs": [{"msgId": "m1", "cliMsgId": "c1", "uidFrom": "555", "idTo": "42",
                                                                          "dName": "An", "ts": str(int(time.time() * 1000)), "msgType": "webchat", "content": "xin chào"}]}}))
    t = bd.lay_tin()[0].day_du()
    db.luu_tin(t)
    assert json.loads(db.hang("SELECT khung FROM tin_tho WHERE msg_id='m1'")[0])["content"] == "xin chào"
    db.don_tin_tho(int(time.time() * 1000) + 31 * 86400 * 1000)
    assert db.hang("SELECT 1 FROM tin_tho") is None


def test_ho_so_theo_uid_chi_ghi_de_truong_co_gia_tri():
    db = DB(str(tam() / "t.db"))
    db.dat_ho_so("555", 1, "An", "Z", "http://a")
    db.dat_ho_so("555", 2, "An moi")
    r = db.hang("SELECT ten_hien_thi, ten_zalo, avatar, cap_nhat FROM ho_so WHERE uid='555'")
    assert tuple(r) == ("An moi", "Z", "http://a", 2)


def test_messages_loc_text_khong_phan_biet_hoa_thuong_va_khong_tran_doc():
    db = DB(str(tam() / "t.db"))
    for i, c in enumerate(["Họp lúc 9h", "xin chào", "HỌP khẩn", "ok"]):
        db.luu_tin({"msg_id": f"m{i}", "thread": "1", "uid": "u", "ten": "A", "chu": c, "gio": 1000 + i, "loai": "nhom"})
    tr = kenh.Tram(db, lambda *a: None)
    assert [x["msg_id"] for x in tr._doc("1", {"limit": 10, "text": "họp"})] == ["m0", "m2"]
    assert [x["msg_id"] for x in tr._doc("1", {"limit": 1, "text": "họp"})] == ["m2"]
    assert mcp.RATE_DOC_MAC_DINH == 0 and tr.ep.rate_doc == 0


def test_6b_payload_qt_ts_kb_dung_host_va_duong_nhu_zca_js():
    t = tab([OK] * 7)
    t._hosts.update(group_board=["https://gb.zalo.me"], friend=["https://fr.zalo.me"], conversation=["https://cv.zalo.me"])
    t.group_add("42", ["1", "2"])
    a = goi_cuoi(t)
    assert a["duong"] == "/api/group/invite/v2" and a["tham"]["members"] == ["1", "2"] and a["tham"]["memberTypes"] == [-1, -1]
    t.group_remove("42", ["1"])
    assert goi_cuoi(t)["duong"] == "/api/group/kickout"
    t.group_rename("42", "Ten moi")
    assert goi_cuoi(t)["tham"]["gname"] == "Ten moi" and goi_cuoi(t)["duong"] == "/api/group/updateinfo"
    t.note_create("42", "Hop", True)
    a = goi_cuoi(t)
    assert a["host"] == "https://gb.zalo.me" and a["duong"] == "/api/board/topic/createv2" and a["tham"]["pinAct"] == 1
    t.pin_conversation("42", True, False)
    a = goi_cuoi(t)
    assert a["host"] == "https://cv.zalo.me" and a["tham"] == {"actionType": 2, "conversations": ["g42"]}
    t.friend_request("77", "chao")
    a = goi_cuoi(t)
    assert a["host"] == "https://fr.zalo.me" and a["duong"] == "/api/friend/sendreq" and a["tham"]["toid"] == "77"


def test_6_hosts_giu_lai_group_board_friend_conversation_tu_ban_do_dich_vu():
    t = tab([OK])
    t._hosts = None
    goc = t.lenh
    t.lenh = lambda ten, *a, **k: goc(ten, *a, **k) if ten != "hosts" else {"chat": ["https://chat.zalo.me"], "group": ["https://g.chat.zalo.me"], "group_board": ["https://gb.chat.zalo.me"],
                              "friend": ["https://fr.chat.zalo.me"], "conversation": ["https://cv.chat.zalo.me"]}
    t.note_create("42", "Hop", True)
    assert goi_cuoi(t)["host"] == "https://gb.chat.zalo.me"
    assert t.hosts()["friend"] == ["https://fr.chat.zalo.me"] and t.hosts()["conversation"] == ["https://cv.chat.zalo.me"]
