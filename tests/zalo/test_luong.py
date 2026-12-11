import base64
import json
import os
import tracemalloc
import zlib

from tests.helpers import khung_ma_hoa, khung_tin, tin_json
from zalobot.zalo import luong


def doc(khung_list, bot="1000"):
    return luong.doc_khung_thu(bot, khung_list)


def test_d1_08_tin_rieng_chuan_hoa_truong():
    r = doc([{"chu": khung_tin([tin_json(tu="2000", den="1000", dName="An")])}])
    assert len(r) == 1
    t = r[0]
    assert (t["thread"], t["uid"], t["ten"], t["loai"], t["la_nick_bot"]) == ("2000", "2000", "An", "rieng", False)
    assert t["gio"] == 1700000000000


def test_tin_nhom_thread_la_idto():
    r = doc([{"chu": khung_tin([tin_json(tu="2000", den="9000")], cmd=521, nhom=True)}])
    assert r[0]["thread"] == "9000" and r[0]["loai"] == "nhom"


def test_nick_bot_gui_uid_khong_la_bot_uid():
    r = doc([{"chu": khung_tin([tin_json(tu="0", den="2000")])}])
    assert r[0]["la_nick_bot"] and r[0]["uid"] == "1000" and r[0]["thread"] == "2000"


def test_uidfrom_null_bi_bo_khong_thanh_none():
    r = doc([{"chu": khung_tin([dict(tin_json(), uidFrom=None), dict(tin_json("m2"), idTo="None")])}])
    assert r == []


def test_uid_so_nguyen_hop_le_nhung_bool_bi_bo():
    r = doc([{"chu": khung_tin([dict(tin_json("a"), uidFrom=2000), dict(tin_json("b"), uidFrom=True)])}])
    assert [t["msg_id"] for t in r] == ["a"]


def test_d1_16_cmd_bool_kem_key_khong_ghi_de_khoa_phien():
    khoa = base64.b64encode(b"K" * 16).decode()
    for cmd in (True, 7, 501):  # cmd khác bắt tay: khoá bị rút khỏi thân nhưng KHÔNG được nhận
        b = luong.BoDoc("1")
        b.xu_ly(json.dumps({"cmd": cmd, "key": khoa}))
        assert b.co_khoa() is False and b.dem["bat_tay"] == 0
    b = luong.BoDoc("1")
    b.xu_ly(json.dumps({"key": khoa}))  # bắt tay thật vẫn nhận
    assert b.co_khoa() is True and b.dem["bat_tay"] == 1


def test_cmd_bool_khong_tinh_la_so():
    assert doc([{"chu": json.dumps({"cmd": True, "data": {"msgs": [tin_json()]}})}]) == []


def test_json_khong_cmd_khong_key_bi_bo():
    assert doc([{"chu": json.dumps({"data": {"msgs": [tin_json()]}})}]) == []


def test_d1_09_chu_khong_phai_chuoi_thanh_nhan_loai():
    r = doc([{"chu": khung_tin([dict(tin_json(), content={"a": 1}, msgType="Chat.Photo!")])}])
    assert r[0]["chu"] == "[chat.photo]"


def test_khoang_trang_giu_nguyen():
    r = doc([{"chu": khung_tin([tin_json(chu="  hai  cách \n")])}])
    assert r[0]["chu"] == "  hai  cách \n"


def test_thieu_id_bi_bo():
    m = tin_json()
    del m["msgId"]
    assert doc([{"chu": khung_tin([m])}]) == []


def test_bat_tay_roi_giai_ma_aes_gcm():
    khoa = os.urandom(32)
    bat_tay = json.dumps({"key": base64.b64encode(khoa).decode()})
    for enc in (2, 3):
        b = khung_ma_hoa([tin_json("e%d" % enc)], khoa, enc=enc)
        r = doc([{"chu": bat_tay}, {"byte_b64": base64.b64encode(b).decode()}])
        assert [t["msg_id"] for t in r] == ["e%d" % enc]


def test_khung_ma_hoa_truoc_khi_co_khoa_bi_bo():
    khoa = os.urandom(32)
    b = khung_ma_hoa([tin_json()], khoa, enc=2)
    assert doc([{"byte_b64": base64.b64encode(b).decode()}]) == []


def test_khoa_sau_thay_khoa_truoc():
    k1, k2 = os.urandom(16), os.urandom(32)
    ds = [{"chu": json.dumps({"key": base64.b64encode(k).decode()})} for k in (k1, k2)]
    b = khung_ma_hoa([tin_json()], k2, enc=2)
    r = doc(ds + [{"byte_b64": base64.b64encode(b).decode()}])
    assert len(r) == 1


def test_khoa_do_dai_sai_khong_nhan():
    b = khung_ma_hoa([tin_json()], os.urandom(32), enc=2)
    bt = {"chu": json.dumps({"key": base64.b64encode(b"x" * 7).decode()})}
    assert doc([bt, {"byte_b64": base64.b64encode(b).decode()}]) == []


def test_encrypt1_inflate_khong_can_khoa():
    b = khung_ma_hoa([tin_json()], b"k" * 16, enc=1)
    assert len(doc([{"byte_b64": base64.b64encode(b).decode()}])) == 1


def test_inflate_qua_8_trieu_byte_bi_bo_va_giu_bo_nho():
    bom = zlib.compress(b" " * 40_000_000)
    than = json.dumps({"encrypt": 1, "data": base64.b64encode(bom).decode()}).encode()
    b = bytes([1]) + (501).to_bytes(2, "little") + bytes([0]) + than
    tracemalloc.start()
    r = doc([{"byte_b64": base64.b64encode(b).decode()}])
    _, dinh = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert r == [] and dinh < 30_000_000


def test_khung_hong_khong_dung_ca_dong():
    r = doc([{"chu": "{hong"}, {"chu": "###"}, {"byte_b64": "AAAA"}, {"chu": khung_tin([tin_json()])}])
    assert len(r) == 1


def test_cmd_la_bi_bo_qua():
    assert doc([{"chu": json.dumps({"cmd": 9999, "data": {"msgs": [tin_json()]}})}]) == []


def test_bodoc_khong_in_khoa_trong_repr():
    r = luong.BoDoc("1000")
    r.xu_ly(json.dumps({"key": base64.b64encode(b"K" * 16).decode()}))
    assert "KKKK" not in repr(r) and base64.b64encode(b"K" * 16).decode() not in repr(r)


def test_d1_08_inflate_qua_gioi_han_duoc_dem_la_qua_lon():
    bom = zlib.compress(b" " * 40_000_000)
    than = json.dumps({"encrypt": 1, "data": base64.b64encode(bom).decode()}).encode()
    r = luong.BoDoc("1000")
    r.xu_ly(bytes([1]) + (501).to_bytes(2, "little") + bytes([0]) + than)
    assert r.dem["qua_lon"] == 1 and r.lay_tin() == []


def test_d2_dem_cmd_sub_moi_khung_khong_giu_noi_dung():
    b = luong.BoDoc("1000")
    b.xu_ly(json.dumps({"cmd": 510, "data": "x"}))
    b.xu_ly(json.dumps({"cmd": 510, "data": "y"}))
    b.xu_ly(bytes([1]) + (511).to_bytes(2, "little") + bytes([1]) + b"{}")
    assert b.dem_cmd == {"510:0": 2, "511:1": 1}


def _khung_cu(cmd, msgs, sub=1):
    ten = "groupMsgs" if cmd == 511 else "msgs"
    return bytes([1]) + cmd.to_bytes(2, "little") + bytes([sub]) + json.dumps({"encrypt": 0, "data": {ten: msgs}}).encode()


def test_d2_510_511_sub1_la_tin_lay_lai_giu_ts_goc():
    b = luong.BoDoc("1000")
    b.xu_ly(_khung_cu(511, [tin_json("g1", tu="2000", den="9000", ts=1600000000000)]))
    b.xu_ly(_khung_cu(510, [tin_json("r1", tu="2000", den="1000")]))
    b.xu_ly(_khung_cu(511, [tin_json("x", tu="2000", den="9000")], sub=0))  # sub khác 1: bỏ
    t = b.lay_tin()
    assert [(x.msg_id, x.thread, x.loai, x.lay_lai) for x in t] == [("g1", "9000", "nhom", True), ("r1", "2000", "rieng", True)]
    assert t[0].gio == 1600000000000 and t[0].day_du()["lay_lai"] is True and b.dem["lay_lai"] == 2 and b.dem["tin"] == 0


def test_d2_tin_thuong_khong_co_lay_lai():
    b = luong.BoDoc("1000")
    b.xu_ly(khung_tin([tin_json()]))
    assert b.lay_tin()[0].day_du()["lay_lai"] is False


def test_chan_khung_mac_dinh_tat_va_bat_thi_che_uid_noi_dung(tmp_path, monkeypatch):
    f = tmp_path / "khung.jsonl"
    k = khung_tin([tin_json(tu="2000123", den="1000", chu="bí mật", propertyExt={"forwardX": 1})])
    monkeypatch.delenv("ZALOBOT_CHAN_KHUNG", raising=False)
    doc([{"chu": k}])
    assert not f.exists()
    monkeypatch.setenv("ZALOBOT_CHAN_KHUNG", str(f))
    doc([{"chu": k}])
    dong = f.read_text()
    assert "2000123" not in dong and "bí mật" not in dong and "forwardX" in dong and "<6 ky tu>" in dong
    assert oct(f.stat().st_mode & 0o777) == "0o600"


def test_che_khung_giu_gia_tri_ky_thuat_che_du_lieu_ca_nhan():
    msg = {"uidFrom": "2000123", "msgType": "chat.forward", "content": {"href": "https://x.vn/a", "k2": "ab"}, "ttl": 0, "dName": "An",
           "propertyExt": {"containType": 2, "platformType": 1, "isFwd": True}}
    r = luong.che_khung({"cmd": 501, "msgs": [msg]})
    m = r["msgs"][0]
    assert r["cmd"] == 501 and m["msgType"] == "chat.forward"
    assert m["propertyExt"] == {"containType": 2, "platformType": 1, "isFwd": True}
    assert m["ttl"] == 0 and set(m["content"]) == {"href", "k2"} and m["content"]["href"] == "<14 ky tu>"
    assert "2000123" not in str(r) and "An" not in str(m["dName"]) and m["uidFrom"] != "2000123"


def test_che_khung_che_uin_va_khoa_ids_so_nhieu():
    r = luong.che_khung({"uin": 84912345678, "memberIds": [84911111111, 84922222222], "groupId": "g99", "ttl": 0})
    assert "84912345678" not in str(r) and "8491111" not in str(r) and "g99" not in str(r) and r["ttl"] == 0
