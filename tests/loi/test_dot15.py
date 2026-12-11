"""Đợt 15."""

import json
from pathlib import PureWindowsPath

from tests.helpers import tam
from tests.loi.test_dot14 import cho_bo
from tests.web.test_api_dot2 import may  # noqa: F401 - fixture dùng chung
from zalobot.nao import claude


def test_15_7_ghi_tin_cay_them_khoa_gach_xuoi_cho_windows_giu_khoa_khac_va_tep_hong_khong_de():
    home = tam()
    f = home / ".claude.json"
    cu = {"projects": {"D:/khac": {"hasTrustDialogAccepted": False, "x": 1}}, "tai_khoan": "giu"}
    f.write_text(json.dumps(cu), encoding="utf-8")
    cwd = PureWindowsPath(r"D:\ZaloBot\nhom\12345678")
    assert claude.ghi_tin_cay(cwd, {"HOME": str(home)})
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d["projects"]["D:/ZaloBot/nhom/12345678"]["hasTrustDialogAccepted"] is True  # khoá claude Windows tra
    assert d["projects"][str(cwd)]["hasTrustDialogAccepted"] is True  # khoá cũ vẫn giữ
    assert d["projects"]["D:/khac"] == {"hasTrustDialogAccepted": False, "x": 1} and d["tai_khoan"] == "giu"  # khoá khác không đụng
    f.write_text("{hong", encoding="utf-8")
    assert not claude.ghi_tin_cay(cwd, {"HOME": str(home)}) and f.read_text(encoding="utf-8") == "{hong"  # tệp hỏng: không đè


def test_15_7_tren_mac_van_mot_khoa_nhu_cu():
    home, cwd = tam(), tam() / "nhom" / "123"
    cwd.mkdir(parents=True)
    assert claude.ghi_tin_cay(cwd, {"HOME": str(home)})
    ks = set(json.loads((home / ".claude.json").read_text(encoding="utf-8"))["projects"])
    assert {k for k in ks if k.endswith("/nhom/123")} and all("\\" not in k for k in ks)


THE_V5 = """# Thẻ 11111 · Mẫu

## 1. Nhóm nào
- Nhóm lớp học thử · thread [ID]
- Thư mục riêng: X/mau/

## 2. Vai
- **Vai:** Điều phối lớp thử (khách quen trong phạm vi D3.7)
- **Năng lực · kỹ năng:** Điều phối: bản tin, GT Giao tiếp GT2 · mọi vai: CD1
- **Đối tượng:** D1 và D3.7 (khách quen)

## 3. Chạy quy trình
- Gửi bản tin tuần 08:00 thứ hai · QL · trước 21/11.
- Dòng hai.

## 4. Ngoại lệ riêng của nhóm
- Chỉ đáp khi được gọi tên · QL · trước 21/11.
- Bạn <b>NV</b> được giao việc nhỏ · admin · 23/11.
"""


def _bo_voi_the_v5():
    import shutil

    from tests.loi.test_dot14 import bo_gia

    g = bo_gia(nhan=True) / "luat"
    (g / "tong" / "04-bang-doi-tuong.md").write_text("# Bảng đối tượng\n\n| Mã | Đối tượng | Được nhờ gì |\n|---|---|---|\n| D1 | Admin | tất cả |\n| D3 | Người nhà | việc nhà |\n", encoding="utf-8")
    (g / "the" / "mau-v5.md").write_text(THE_V5, encoding="utf-8")
    del shutil
    return g


def test_15_3_chia_the_du_6_o_chu_day_du_va_khong_the_la_none():
    from zalobot.loi import luat

    g = _bo_voi_the_v5()
    r = luat.chia_the(g, "the/mau-v5.md")
    assert r["nhom_nao"].count("\n") == 1 and "Thư mục riêng" in r["nhom_nao"]
    assert r["vai"] == "Điều phối lớp thử (khách quen trong phạm vi D3.7)"
    assert [x["ma"] for x in r["nang_luc_ky_nang"]["ky_nang"]] == ["CD1", "GT2"] and r["nang_luc_ky_nang"]["ky_nang"][0]["duong"] == "ky-nang/CD1.md"
    assert "bản tin, GT Giao tiếp GT2" in r["nang_luc_ky_nang"]["chu"]
    assert r["doi_tuong"]["ds"] == [{"ma": "D1", "ten": "Admin"}, {"ma": "D3.7", "ten": "Người nhà"}]  # D3.7 không có dòng riêng: lấy tên của D3
    assert r["chay_quy_trinh"].count("\n") == 1 and len(r["ngoai_le"]) == 2 and "<b>NV</b>" in r["ngoai_le"][1]  # chữ HTML còn nguyên là chữ
    khuon = luat.chia_the(g, "the/khuon.md")
    assert khuon["vai"].startswith("Khuôn:") and khuon["ngoai_le"] == [] and khuon["doi_tuong"]["ds"] == []
    assert luat.chia_the(g, "the/khong-co.md") is None


def test_15_2_ban_doc_tra_the_dung_ma_gio_ghep_va_muc_the(may):
    from zalobot.loi import nhom

    _, _, app = may
    g = cho_bo(app, nhan=True)
    (g / "the" / "mau-v5.md").write_text(THE_V5, encoding="utf-8")
    nhom.dat(app.db, "G1", nghe=True, ten="Lớp A")
    ma, r = app.luat_ban_doc("G1")  # chưa gắn thẻ, tên không khớp: luật chung
    assert ma == 200 and r["chu"] and r["the_dung"] == "" and r["muc_the"] is None and r["ma"] and r["ghep_luc"] > 0
    ma_chung = r["ma"]
    assert app.dat_nhom("G1", {"the": "the/mau-v5.md"})[0] == 200
    ma, r = app.luat_ban_doc("G1")
    assert r["ma"] != ma_chung  # có thẻ thì mã kiểm đổi
    assert r["the_dung"] == "the/mau-v5.md" and r["ten_the"].startswith("Thẻ 11111") and r["muc_the"]["vai"].startswith("Điều phối")
    assert app.luat_ban_doc("khong-co")[0] == 404


# ---------------------------------------------------------------- 15-B: thư mục nhóm có tên
def _noi(app, thread, ten, loai="nhom"):
    from zalobot.loi import nhom

    app.db.luu_tin({"msg_id": "m" + thread, "thread": thread, "uid": "u", "ten": ten, "chu": "x", "gio": 1000, "loai": loai})
    nhom.dat(app.db, thread, loai=loai, ten=ten)


def test_15_4_ten_thu_muc_bo_dau_6_so_cuoi_chot_mot_lan_trung_them_2(may):
    from zalobot.loi import luat, nhom

    _, _, app = may
    m = app.may
    _noi(app, "1234567000111", "Nhom A")
    _noi(app, "7654321000111", "Học nhóm B đặc biệt")
    _noi(app, "9222222333444", "Trần Văn Bê", "rieng")
    _noi(app, "8333333777888", "")
    ten = lambda t: m.duong_nhom(t).name  # noqa: E731
    assert ten("1234567000111") == "nhom-a-000111" and ten("7654321000111") == "hoc-nhom-b-dac-biet-000111"
    assert ten("9222222333444") == "rieng-tran-van-be-333444" and ten("8333333777888") == "nhom-777888"
    _noi(app, "5555555000111", "Nhom A")  # cùng tên + cùng 6 số cuối: thêm -2
    assert ten("5555555000111") == "nhom-a-000111-2"
    _noi(app, "9555555000001", "x" * 200)
    dai = ten("9555555000001")
    assert len(dai) <= 48 and dai.endswith("-000001") and luat.ten_hop_le(dai) and set(dai) <= set("abcdefghijklmnopqrstuvwxyz0123456789-")
    _noi(app, "9666666000002", "!!!")  # tên toàn ký hiệu: như chưa có tên
    assert ten("9666666000002") == "nhom-000002"
    # chốt một lần: đổi tên nhóm không đổi thư mục
    nhom.dat(app.db, "1234567000111", loai="nhom", ten="Tên hoàn toàn khác")
    assert ten("1234567000111") == "nhom-a-000111" and app.db.kv_lay("thu_muc_1234567000111") == "nhom-a-000111"
    assert m.cwd("1234567000111").is_dir() and m.cwd("1234567000111").name == "nhom-a-000111"


def _cu(app, thread, ten="Lớp cũ"):
    from zalobot.loi import nhom

    _noi(app, thread, ten)
    nhom.dat(app.db, thread, loai="nhom", ten=ten, nghe=True)
    cu = app.thu_muc / "nhom" / thread
    (cu / "so").mkdir(parents=True)
    (cu / "so" / "viec-do.md").write_text("sổ của nhóm", encoding="utf-8")
    return cu


def test_15_5_doi_thu_muc_mot_lan_cat_phien_nhat_ky_chay_lai_khong_doi(may):
    import json

    _, _, app = may
    m = app.may
    cu = _cu(app, "1234567000111", "Nhom A")
    app.db.kv_dat("session_1234567000111", "S-CU")
    lac = app.thu_muc / "nhom" / "thu-muc-la"  # thư mục không phải của nơi nào bot biết: không đụng
    lac.mkdir()
    assert m.doi_thu_muc_cu() == 1
    moi = app.thu_muc / "nhom" / "nhom-a-000111"
    assert not cu.exists() and (moi / "so" / "viec-do.md").read_text(encoding="utf-8") == "sổ của nhóm" and lac.is_dir()
    assert m.cwd("1234567000111") == moi and app.db.kv_lay("thu_muc_1234567000111") == "nhom-a-000111"
    assert app.db.kv_lay("session_1234567000111") == "" and list((app.thu_muc / "luu-tru" / "1234567000111").glob("session-*.txt"))  # id cũ cất vào luu-tru/
    ev = [json.loads(r["chi_tiet"]) for r in app.db.cac_hang("SELECT * FROM su_kien WHERE loai='lam_moi'")]
    assert [e["ly_do"] for e in ev] == ["đổi thư mục"]
    # lần hai: không đổi nữa, không cắt phiên lần nữa
    app.db.kv_dat("session_1234567000111", "S-MOI")
    assert m.doi_thu_muc_cu() == 0 and app.db.kv_lay("session_1234567000111") == "S-MOI" and moi.is_dir()
    # 15-C: khoá tin cậy ghi theo thư mục MỚI
    import json as _j

    from zalobot.nao import claude

    home = app.thu_muc / "home"
    home.mkdir()
    assert claude.ghi_tin_cay(m.cwd("1234567000111"), {"HOME": str(home)})
    assert str(moi) in _j.loads((home / ".claude.json").read_text(encoding="utf-8"))["projects"]


def test_15_5_loi_doi_thu_muc_giu_ten_cu_bot_van_chay_lan_sau_thu_lai(may, monkeypatch):
    import os

    _, _, app = may
    m = app.may
    cu = _cu(app, "1234567000111", "Nhom A")
    that = os.replace

    def hong(a, b):
        if os.path.isdir(a):  # chỉ chặn việc dời thư mục (Windows đang mở); ghi tệp nguyên tử vẫn chạy
            raise PermissionError("đang mở")
        return that(a, b)

    monkeypatch.setattr(os, "replace", hong)
    assert m.doi_thu_muc_cu() == 0
    assert cu.is_dir() and not app.db.kv_lay("thu_muc_1234567000111") and m.cwd("1234567000111") == cu  # bot vẫn dùng thư mục cũ
    assert [r["loai"] for r in app.db.cac_hang("SELECT * FROM su_kien WHERE loai='doi_thu_muc_loi'")] == ["doi_thu_muc_loi"]
    cfg, _, cwd, _ = m.tao_mcp("1234567000111", "lo1", ["tl"])  # lô vẫn dựng được trên thư mục cũ
    assert cwd == str(cu)
    monkeypatch.setattr(os, "replace", that)
    assert m.doi_thu_muc_cu() == 1 and (app.thu_muc / "nhom" / "nhom-a-000111" / "so" / "viec-do.md").is_file()  # khởi động sau: thử lại được


def test_15_6_tai_lieu_tao_san_nut_mo_thu_muc_va_dong_ban_doc_chi_khi_co_tep(may, monkeypatch):
    from tests.loi.test_dot14 import cho_bo
    from zalobot.loi import luat
    from zalobot.nen import chung

    _, _, app = may
    m = app.may
    cho_bo(app)
    _noi(app, "1234567000111", "Nhom A")
    from zalobot.loi import nhom

    nhom.dat(app.db, "1234567000111", loai="nhom", ten="Nhom A", nghe=True)
    app.thu_muc_nhom_luc_khoi_dong()  # nơi đang Nghe: tai-lieu/ có sẵn
    d = m.duong_nhom("1234567000111")
    assert (d / "tai-lieu").is_dir() and not (m.duong_nhom("G2") / "tai-lieu").exists()  # nơi không Nghe: chưa tạo
    chu1, ma1, _ = luat.ban_doc_cho(app.thu_muc, "1234567000111", "nhom", "", "", d)
    assert "tai-lieu/" not in chu1.split("\n", 2)[2]  # thư mục rỗng: bản đọc không có dòng thêm
    (d / "tai-lieu" / "bang-gia.md").write_text("giá", encoding="utf-8")
    chu2, ma2, _ = luat.ban_doc_cho(app.thu_muc, "1234567000111", "nhom", "", "", d)
    assert chu2.endswith("Tài liệu của nhóm ở tai-lieu/: mở khi cần.\n") and ma1 == ma2  # có tệp: thêm dòng, mã kiểm không đổi (không cắt phiên vô cớ)
    assert chu2.replace(luat.DONG_TAI_LIEU, "") == chu1
    # nút Mở thư mục nhóm
    mo = []
    monkeypatch.setattr(chung, "mo_thu_muc", lambda p: mo.append(p))
    ma, r = app.nhom_mo_thu_muc("1234567000111")
    assert ma == 200 and r["ten"] == "nhom-a-000111" and mo == [d] and app.nhom_mo_thu_muc("khong-co")[0] == 404
    ds = app.ds_nhom("", "tat_ca")["nhom"] if hasattr(app, "ds_nhom") else []
    assert any(x.get("thu_muc") == "nhom-a-000111" for x in ds)
