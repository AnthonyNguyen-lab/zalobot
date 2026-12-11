"""API web đợt 2 qua HTTP thật (127.0.0.1, cầu giả, không bộ não thật)."""

import http.client
import json
import threading
import time

import pytest

from tests.helpers import tam
from zalobot.loi import db as kho, dieu_hanh, nhom
from zalobot.nao.giao_dien import BoNao
from zalobot.nen import trang_thai
from zalobot.web import may_chu
from zalobot.zalo import cau


class NaoKhong(BoNao):
    ten = "khong"

    def dung(self, cwd=None):
        pass


@pytest.fixture()
def may():
    d = tam()
    db = kho.DB(d / "a.db")
    db.kv_dat("bot_uid", "100")
    app = dieu_hanh.DieuHanh(db, cau.FakeBridge("100"), NaoKhong(), d, gom_giay=0)
    for th, loai in (("G1", "nhom"), ("G2", "nhom")):
        db.luu_tin({"msg_id": "m" + th, "thread": th, "uid": "u", "ten": "An", "chu": "BÍ-MẬT-" + th, "gio": 1000, "loai": loai})
        nhom.dat(db, th, loai=loai, ten="Nhóm " + th)
    srv, kd = may_chu.tao_may_chu(0, d, db, trang_thai.TrangThai(d / "S"), app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cong = srv.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", cong)
    c.request("GET", "/?t=" + kd.them_token())
    r = c.getresponse()
    r.read()
    ck = r.getheader("Set-Cookie").split(";")[0]
    yield cong, ck, app
    srv.shutdown()


def goi(cong, ck, ptc, duong, than=None, origin=True):
    c = http.client.HTTPConnection("127.0.0.1", cong)
    h = {"Cookie": ck} if ck else {}
    if ptc == "POST":
        h["Content-Type"] = "application/json"
        origin and h.update(Origin=f"http://127.0.0.1:{cong}")
    c.request(ptc, duong, json.dumps(than or {}) if ptc == "POST" else None, h)
    r = c.getresponse()
    b = r.read().decode()
    return r.status, (json.loads(b) if b.startswith(("{", "[")) else b)


def test_d2_g4_khong_cookie_bi_tu_choi_ca_get_post_sse(may):
    cong, _, _ = may
    assert goi(cong, "", "GET", "/api/nhom")[0] == 401
    assert goi(cong, "", "POST", "/api/dung", {"dung": True})[0] == 401
    assert goi(cong, "", "GET", "/api/su-kien")[0] == 401


def test_d2_g4_post_thieu_origin_403(may):
    cong, ck, _ = may
    assert goi(cong, ck, "POST", "/api/dung", {"dung": True}, origin=False)[0] == 403


def test_d2_g1_nhom_liet_ke_khong_co_chu_tin(may):
    cong, ck, _ = may
    st, r = goi(cong, ck, "GET", "/api/nhom")
    assert st == 200 and {x["thread"] for x in r["nhom"]} == {"G1", "G2"} and "BÍ-MẬT" not in json.dumps(r, ensure_ascii=False)
    assert goi(cong, ck, "GET", "/api/nhom?q=nhom%20g2")[1]["nhom"][0]["thread"] == "G2"
    assert goi(cong, ck, "GET", "/api/nhom?loc=dang_nghe")[1]["nhom"] == []


def test_d2_g4_quyen_chua_co_400_khong_luu_thread_la_404(may):
    cong, ck, _ = may
    assert goi(cong, ck, "POST", "/api/nhom/G1", {"quyen": ["tl", "fm"]})[0] == 400
    assert goi(cong, ck, "POST", "/api/nhom/G1", {"quyen": ["tl", "so"], "nghe": True})[0] == 200
    assert goi(cong, ck, "GET", "/api/nhom?loc=dang_nghe")[1]["nhom"][0]["quyen"] == ["tl", "so"]
    assert goi(cong, ck, "POST", "/api/nhom/khong-co", {"nghe": True})[0] == 404


def test_d2_g2_tat_phien_dem_tin_chua_xu_ly(may):
    cong, ck, _ = may
    goi(cong, ck, "POST", "/api/nhom/G1", {"nghe": True, "phien": "tat"})
    x = goi(cong, ck, "GET", "/api/nhom?loc=dang_nghe")[1]["nhom"][0]
    assert x["trang_thai"] == "tat" and x["chua_xu_ly"] == 1


def test_d2_t4_vai_luu_duoc_va_qua_dai_bi_400(may):
    cong, ck, _ = may
    assert goi(cong, ck, "POST", "/api/nhom/G1", {"vai": "Trợ lý lớp"})[0] == 200
    assert goi(cong, ck, "GET", "/api/nhom")[1]["nhom"][0]["vai"] == "Trợ lý lớp"
    assert goi(cong, ck, "POST", "/api/nhom/G1", {"vai": "x" * 2001})[0] == 400


def test_d2_t13_dung_va_chay_lai_doi_state(may):
    cong, ck, _ = may
    assert goi(cong, ck, "POST", "/api/dung", {"dung": True})[0] == 200
    assert goi(cong, ck, "GET", "/api/state")[1]["dung"] is True
    assert goi(cong, ck, "POST", "/api/dung", {"dung": "x"})[0] == 400
    goi(cong, ck, "POST", "/api/dung", {"dung": False})
    assert goi(cong, ck, "GET", "/api/state")[1]["dung"] is False


def test_d2_t3_model_mac_dinh_doi_va_chan_chuoi_la(may):
    cong, ck, _ = may
    assert goi(cong, ck, "POST", "/api/model", {"model": "haiku"})[0] == 200
    assert goi(cong, ck, "GET", "/api/state")[1]["model_mac_dinh"] == "haiku"
    assert goi(cong, ck, "POST", "/api/model", {"model": "a b;rm"})[0] == 400


def test_d2_ad1_ma_admin_khong_lo_ra_get_va_xac_nhan_sai_409(may):
    cong, ck, _ = may
    st, r = goi(cong, ck, "POST", "/api/admin/ma")
    assert st == 200 and len(r["ma"]) == 6
    g = goi(cong, ck, "GET", "/api/admin")[1]
    assert g["co_ma"] is True and g["ung_vien"] is None and r["ma"] not in json.dumps(g)
    assert goi(cong, ck, "POST", "/api/admin/xac-nhan", {"id_ung_vien": "sai", "ten_admin": "A"})[0] == 409
    assert goi(cong, ck, "POST", "/api/admin/tu-choi", {"id_ung_vien": "x"})[0] == 200


def test_d2_g5_nhat_ky_khong_chu_tin_va_da_xem(may):
    cong, ck, app = may
    t = time.time() - 5
    i = app.db.them_lo("G1", ["mG1"], t, t, ["tl"], {}, "sonnet")
    app.db.xong_lo(i, "loi", t + 1, 1.0, [])
    r = goi(cong, ck, "GET", "/api/nhat-ky")[1]
    assert [x["id"] for x in r["lo"]] == [i] and r["lo"][0]["can_xem"] and "BÍ-MẬT" not in json.dumps(r, ensure_ascii=False)
    assert goi(cong, ck, "POST", f"/api/nhat-ky/{i}/da-xem")[0] == 200
    assert goi(cong, ck, "GET", "/api/nhat-ky")[1]["lo"] == []
    assert len(goi(cong, ck, "GET", "/api/nhat-ky?loc=tat_ca")[1]["lo"]) == 1


def test_d2_g5_sse_toi_da_4_ket_noi_moi_cookie_ket_noi_5_la_429(may):
    cong, ck, _ = may
    mo = []
    for _ in range(4):
        c = http.client.HTTPConnection("127.0.0.1", cong, timeout=5)
        c.request("GET", "/api/su-kien", headers={"Cookie": ck})
        r = c.getresponse()
        assert r.status == 200
        mo.append((c, r))
    time.sleep(0.2)
    assert goi(cong, ck, "GET", "/api/su-kien")[0] == 429
    dong = mo[0][1].fp.readline() + mo[0][1].fp.readline()
    assert b"state" in dong and b"BI-MAT" not in dong
    for c, _ in mo:
        c.close()


def test_d2_t2_state_co_admin_che_uid_va_claude(may):
    cong, ck, app = may
    app.db.kv_dat("admin_uid", "123456789")
    app.admin.admin = "123456789"
    s = goi(cong, ck, "GET", "/api/state")[1]
    assert s["admin"]["uid_che"] != "123456789" and "123456789" not in json.dumps(s) and s["claude"]["dang_nhap"] is True


def test_d2_t12_trang_chu_co_du_khoi_va_khong_chu_cam(may):
    cong, ck, _ = may
    st, html = goi(cong, ck, "GET", "/")
    assert st == 200
    for k in ("K1", "K2", "K3", "K4", "N1", "N2", "N3", "N4", "N5", "N6", "L1", "L2", "C1", "C2", "C3"):
        assert f'data-khoi="{k}"' in html
    assert 'data-phan="mot-noi"' in html and "<canvas" not in html and "<img" not in html
