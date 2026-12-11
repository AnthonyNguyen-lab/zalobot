"""Đợt 14 mốc M1: danh mục màn Luật (14-A), nợ gộp (14-C), bảng máy chặn / bộ não giữ (14-D). Bộ luật thử là bộ GIẢ dựng ở đây."""

import zipfile
from pathlib import Path

import pytest

from tests.helpers import tam
from tests.loi.test_luat import MAU, nen
from tests.web.test_api_dot2 import NaoKhong, may  # noqa: F401, E402 - fixture dùng chung
from zalobot.loi import he_thong, luat
from zalobot.loi.luat import MAY_CHAN

THE_MAU = (MAU / "the" / "khuon.md").read_text(encoding="utf-8")
BANG_KN = "# Bảng kỹ năng\n\n| Mã | Tên |\n|---|---|\n| AA1 | Tên kỹ năng |\n| CD1 | Kết nối một |\n| GT2 | Giao tiếp hai |\n"
CUNG = "# 1. Luật cứng\n\nGhi chú.\n\n- C1 · Không nhắn riêng ai ngoài admin.\n- C2 · Không lộ số điện thoại.\n- Dòng không mã.\n"
MEM = "# 2. Luật mềm\n\n## Các điều mềm\n- **Giữ chỗ:** việc chưa phủ thì hỏi.\n- **Giờ yên lặng:** không tự mở lời.\n"
NHAN = ("# Máy chặn\n\n| Điều | Máy | Ghi chú |\n|---|---|---|\n| C1 | M1 | gửi đúng nơi |\n| C2 | M4 một phần | chỉ lọc số |\n"
        "| Giữ chỗ | bộ não | tự xét |\n")


def bo_gia(nhan=False):
    """Bộ có đủ 7 danh mục, thẻ nằm cả ở the/, the/<thư mục con>/ và 6-PHAN-VAI/the-ver5/; tên tệp không dùng nội dung ver5."""
    d = tam()
    g = d / "luat"
    import shutil

    shutil.copytree(MAU, g)
    (g / "tong" / "01-luat-cung.md").write_text(CUNG, encoding="utf-8")
    (g / "tong" / "02-luat-mem.md").write_text(MEM, encoding="utf-8")
    (g / "tong" / "05-bang-ky-nang.md").write_text(BANG_KN, encoding="utf-8")
    nhan and (g / "tong" / "08-may-chan.md").write_text(NHAN, encoding="utf-8")
    for rel, chu in {
        "ky-nang/CD1.md": "# CD1 · Kết nối một\nbài\n", "ky-nang/GT2.md": "# GT2 · Giao tiếp hai\nbài\n",
        "nang-luc/01-giao-tiep.md": "# Giao tiếp\n", "bai-rieng/rieng-a.md": "# Bài riêng A\n", "ghi-chu/lung-tung.md": "# Tệp lạ\n",
        "the/lop/lop-a.md": THE_MAU.replace("tên vai lấy từ bảng vai.", "Tên vai, dùng CD1 và 01-giao-tiep"),
        "6-PHAN-VAI/the-ver5/12345-nhom-x.md": THE_MAU,
    }.items():
        (g / rel).parent.mkdir(parents=True, exist_ok=True)
        (g / rel).write_text(chu, encoding="utf-8")
    return d


def test_14_2_bay_danh_muc_dung_thu_tu_va_khong_tep_nao_mat():
    g = bo_gia(nhan=True) / "luat"
    ds = luat.danh_muc(g)
    assert [x["ma"] for x in ds] == ["tong", "cung", "mem", "nang-luc", "ky-nang", "phan-vai", "khac"]
    tat_ca = [m["duong"] for x in ds for m in x["muc"]]
    assert sorted(tat_ca) == luat.cac_tep(g) and len(set(tat_ca)) == len(tat_ca)  # mỗi tệp đúng một mục
    theo = {x["ma"]: [m["duong"] for m in x["muc"]] for x in ds}
    assert "tong/01-luat-cung.md" not in theo["tong"] and "tong/08-may-chan.md" in theo["tong"] and len(theo["tong"]) == 7
    assert theo["cung"] == ["tong/01-luat-cung.md"] and theo["mem"] == ["tong/02-luat-mem.md"]
    assert theo["ky-nang"] == ["ky-nang/AA1.md", "ky-nang/CD1.md", "ky-nang/GT2.md"]
    assert set(theo["phan-vai"]) == {"the/khuon.md", "the/rieng.md", "the/lop/lop-a.md", "6-PHAN-VAI/the-ver5/12345-nhom-x.md"}
    assert set(theo["khac"]) == {"bai-rieng/khuon.md", "bai-rieng/rieng-a.md", "ghi-chu/lung-tung.md"}
    kn = {m["ma"]: m for m in ds[4]["muc"]}
    assert kn["CD1"]["ten"] == "Kết nối một" and kn["CD1"]["nhom_con"] == "CD" and kn["GT2"]["nhom_con"] == "GT"  # tên lấy từ bảng 05
    m = next(m for m in ds[0]["muc"] if m["duong"] == "tong/05-bang-ky-nang.md")
    assert (m["ma"], m["so_dong"]) == ("05", len(BANG_KN.splitlines())) and m["sua_luc"] > 0


def test_14_2_muc_the_noi_dung_ky_nang_nang_luc_noi_gan():
    g = bo_gia() / "luat"
    the = next(m for x in luat.danh_muc(g, noi={"the/lop/lop-a.md": ["Lớp A"]}) if x["ma"] == "phan-vai" for m in x["muc"] if m["duong"] == "the/lop/lop-a.md")
    assert the["ky_nang"] == ["CD1"] and the["nang_luc"] == ["nang-luc/01-giao-tiep.md"] and the["noi"] == ["Lớp A"]
    assert the["nhom_con"] == "lop" and the["so_ngoai_le"] == 0 and "dùng CD1" in the["vai"]


def test_14_2_chua_co_bo_luat_van_khong_vo():
    d = tam()
    assert [x["ma"] for x in luat.danh_muc(d / "luat")][0] == "tong" and all(x["muc"] == [] for x in luat.danh_muc(d / "luat"))


def test_14_5_loi_hien_o_dung_muc_va_dung_dong():
    g = bo_gia() / "luat"
    f = g / "the" / "lop" / "lop-a.md"
    dong = f.read_text(encoding="utf-8").splitlines()
    i = next(k for k, x in enumerate(dong) if "dùng CD1" in x)
    dong[i] = "Tên vai, dùng CD9"
    f.write_text("\n".join(dong) + "\n", encoding="utf-8")
    ds = luat.danh_muc(g)
    sai = [(m["duong"], l["dong"], l["loi"]) for x in ds for m in x["muc"] for l in m["loi"]]
    assert sai == [("the/lop/lop-a.md", i + 1, "mã kỹ năng CD9 không có trong bảng kỹ năng")]


def test_14_11_may_chan_la_hang_co_ma_mo_ta_va_cho_thuc_thi():
    assert list(MAY_CHAN) == [f"M{i}" for i in range(1, 9)]
    for mo_ta, cho in MAY_CHAN.values():
        assert mo_ta and ":" in cho
        goc = Path(__file__).resolve().parents[2] / "zalobot"
        for phan in cho.split(" · "):  # chỗ thực thi trỏ tới tệp thật
            assert (goc / phan.split(":")[0]).is_file(), phan


def test_14_11_nhan_dieu_tu_tep_08_va_mac_dinh_chua_gan():
    g = bo_gia() / "luat"
    cung = next(x for x in luat.danh_muc(g) if x["ma"] == "cung")["muc"][0]
    assert [(x["ma"], x["nhan"]) for x in cung["dieu"]] == [("C1", "chua"), ("C2", "chua"), ("C3", "chua")]  # dòng không mã đánh số theo thứ tự
    assert luat.soat(g) == []  # thiếu tệp 08 không phải lỗi
    (g / "tong" / "08-may-chan.md").write_text(NHAN, encoding="utf-8")
    ds = luat.danh_muc(g)
    cung = next(x for x in ds if x["ma"] == "cung")["muc"][0]
    mem = next(x for x in ds if x["ma"] == "mem")["muc"][0]
    assert [(x["ma"], x["nhan"], x["may"]) for x in cung["dieu"]] == [("C1", "may", ["M1"]), ("C2", "mot_phan", ["M4"]), ("C3", "chua", [])]
    assert [(x["ma"], x["nhan"]) for x in mem["dieu"]] == [("Giữ chỗ", "bo_nao"), ("Giờ yên lặng", "chua")]
    assert luat.soat(g) == []


@pytest.mark.parametrize("dong,loi", [("| C1 | M9 | x |", "mã máy M9 không có"), ("| C77 | M1 | x |", "điều C77 không có"),
                                      ("| C1 | tuỳ | x |", "cột Máy phải là")])
def test_14_11_tep_08_sai_la_loi_o_dung_dong(dong, loi):
    g = bo_gia() / "luat"
    (g / "tong" / "08-may-chan.md").write_text(NHAN.replace("| C1 | M1 | gửi đúng nơi |", dong), encoding="utf-8")
    ds = luat.soat(g)
    assert len(ds) == 1 and ds[0][0] == "tong/08-may-chan.md" and ds[0][1] == 5 and loi in ds[0][2], ds
    m = next(m for x in luat.danh_muc(g) if x["ma"] == "tong" for m in x["muc"] if m["duong"] == "tong/08-may-chan.md")
    assert m["loi"] and m["loi"][0]["dong"] == 5  # hiện ở mục 08, đúng dòng


def test_14_11_hau_to_may_chan_chi_o_ban_doc_va_chi_dieu_may_chan_du():
    d = bo_gia()
    g = d / "luat"
    truoc, ma_truoc = luat.ghep(g, "the/lop/lop-a.md")
    assert "(máy chặn)" not in truoc
    (g / "tong" / "08-may-chan.md").write_text(NHAN, encoding="utf-8")
    sau, ma_sau = luat.ghep(g, "the/lop/lop-a.md")
    assert ma_sau != ma_truoc  # mã kiểm đổi nên lô sau cắt phiên cũ
    assert "- C1 · Không nhắn riêng ai ngoài admin. (máy chặn)" in sau
    assert sau.count("(máy chặn)") == 1  # M4 một phần và bộ não không có hậu tố
    assert "(máy chặn)" not in (g / "tong" / "01-luat-cung.md").read_text(encoding="utf-8")  # tệp luật không đổi
    assert luat.ban_doc_cho(d, "lop-a")[2] == [] and "(máy chặn)" in luat.ban_doc_cho(d, "lop-a")[0]


# ---------------------------------------------------------------- 14-C
def test_14_12_nk68_nhap_zip_chan_ten_thiet_bi_ky_tu_cam_va_dieu_khien():
    d = tam()
    base = [(f, (MAU / f).read_bytes()) for f in luat.cac_tep(MAU)]
    kq = {}
    for ten in ("bai-rieng/CON.md", "bai-rieng/nul.x.md", "bai-rieng/a*b.md", "bai-rieng/a?b.md", "bai-rieng/a\nb.md", "bai-rieng/a\x07.md",
                "COM1/x.md", "bai-rieng/ket thuc cham.", "bai-rieng/thu muc./x.md"):
        kq[ten] = luat.nhap(d, nen(base + [(ten, b"# x\n")]))
    assert all(v and "Windows" in v[0] for v in kq.values()), {k: v for k, v in kq.items() if not v or 'Windows' not in v[0]}
    assert luat.nhap(d, nen(base + [("bai-rieng/ghi chú.md", "# ok\n".encode())])) == []  # tên có dấu, có cách vẫn được


def test_14_12_xuat_luu_vao_downloads(may, monkeypatch):
    import shutil

    from zalobot.nen import chung

    _, _, dh = may
    nha, ra = dh.thu_muc / "nha", []
    shutil.copytree(MAU, dh.thu_muc / "luat")
    monkeypatch.setattr(Path, "home", lambda: nha)
    monkeypatch.setattr(chung, "mo_thu_muc", ra.append)
    ma, kq = dh.luat_xuat_tep()
    f = Path(kq["tep"])
    assert ma == 200 and f.parent == nha / "Downloads" and f.name.startswith("luat-") and f.suffix == ".zip" and zipfile.is_zipfile(f)
    assert ra == [nha / "Downloads"] and not (dh.thu_muc / "luat-xuat").exists()


def test_14_12_nk71_khoi_lo_khong_cau_hinh_co_cau_may_bao():
    thuong, web = he_thong.ghep("vai"), he_thong.ghep("vai", cau_hinh=True)
    cau = "Tin \"Đã đổi cấu hình ...\" trong chat là máy báo và có thật"
    assert cau in thuong and cau not in web and "chỉ làm được trong lô có quyền cấu hình" in thuong


def test_14_16_quyen_cong_cu_vao_ban_doc_neu_co_tep_va_thieu_khong_loi():
    d = bo_gia()
    g = d / "luat"
    (g / "tong" / "06-quyen-cong-cu.md").write_text("# Quyền công cụ\n\n- tl · Trả lời được gửi tin\n", encoding="utf-8")
    co, _ = luat.ghep(g, "the/lop/lop-a.md")
    assert "# Quyền công cụ" in co and co.index("# Bảng đối tượng") < co.index("# Quyền công cụ") < co.index("# Kỹ năng")
    (g / "tong" / "06-quyen-cong-cu.md").unlink()
    khong, _ = luat.ghep(g, "the/lop/lop-a.md")
    assert "Quyền công cụ" not in khong and luat.soat(g) == []  # thiếu tệp: không lỗi


# ---------------------------------------------------------------- Evaluator M1: Downloads không đụng quyền thư mục, không ghi đè
def test_14_12_xuat_khong_doi_quyen_downloads_va_khong_ghi_de_tep_cung_ten(may, monkeypatch):
    import os
    import shutil
    import sys
    import time

    from zalobot.nen import chung

    _, _, dh = may
    nha = dh.thu_muc / "nha"
    (nha / "Downloads").mkdir(parents=True)
    os.chmod(nha / "Downloads", 0o755)
    shutil.copytree(MAU, dh.thu_muc / "luat")
    monkeypatch.setattr(Path, "home", lambda: nha)
    monkeypatch.setattr(chung, "mo_thu_muc", lambda p: None)
    monkeypatch.setattr(time, "strftime", lambda fmt, *a: "luat-20261209-120000")
    (nha / "Downloads" / "luat-20261209-120000.zip").write_bytes(b"cu-cua-nguoi-dung")
    ten = [Path(dh.luat_xuat_tep()[1]["tep"]).name for _ in range(2)]
    assert ten == ["luat-20261209-120000-2.zip", "luat-20261209-120000-3.zip"]
    assert (nha / "Downloads" / "luat-20261209-120000.zip").read_bytes() == b"cu-cua-nguoi-dung"  # tệp cũ không bị ghi đè
    assert all(zipfile.is_zipfile(nha / "Downloads" / t) for t in ten)
    sys.platform == "win32" or (os.stat(nha / "Downloads").st_mode & 0o777 == 0o755)  # thư mục của người dùng giữ nguyên quyền
    assert sys.platform == "win32" or os.stat(nha / "Downloads").st_mode & 0o777 == 0o755


# ---------------------------------------------------------------- 14-B
def cho_bo(app, nhan=False):
    import shutil

    shutil.rmtree(app.thu_muc / "luat", ignore_errors=True)
    shutil.copytree(bo_gia(nhan=nhan) / "luat", app.thu_muc / "luat")
    return app.thu_muc / "luat"


THE_VER5 = "6-PHAN-VAI/the-ver5/12345-nhom-x.md"


def test_14_6_gan_the_bat_ky_the_chung_chat_rieng_va_thu_tu_tim_the(may):
    from zalobot.loi import nhom

    _, _, app = may
    g = cho_bo(app)
    (g / "the" / "G1.md").write_text(THE_MAU.replace("tên vai lấy từ bảng vai.", "vai theo tên tệp"), encoding="utf-8")
    nhom.dat(app.db, "G1", nghe=True)
    assert luat.tim_the(g, "G1", "nhom", "") == "the/G1.md"  # chưa gắn: theo tên tệp như cũ
    assert luat.tim_the(g, "G1", "nhom", THE_VER5) == THE_VER5  # thẻ ver5 không mang thread vẫn gắn được
    assert luat.tim_the(g, "G1", "nhom", "-") is None
    assert luat.tim_the(g, "G1", "nhom", "the/khong-co.md") is None and luat.tim_the(g, "G1", "nhom", "tong/01-luat-cung.md") is None
    assert "vai theo tên tệp" in luat.ban_doc_cho(app.thu_muc, "G1", "nhom", "")[0]
    chu, ma, loi = luat.ban_doc_cho(app.thu_muc, "G1", "nhom", THE_VER5)
    assert loi == [] and "# THẺ CỦA NƠI NÀY" in chu and "vai theo tên tệp" not in chu
    assert app.dat_nhom("G1", {"the": THE_VER5})[0] == 200 and app.cau_hinh_nhom("G1")["the"] == THE_VER5
    for xau in ("the/../x.md", "tong/01-luat-cung.md", "khong/co.md", 5, None):
        assert app.dat_nhom("G1", {"the": xau})[0] == 400, xau
    # chat riêng: mọi chat dùng chung một thẻ (kv the_rieng)
    nhom.dat(app.db, "R1", loai="rieng", nghe=True)
    nhom.dat(app.db, "R2", loai="rieng", nghe=True)
    assert app.dat_nhom("R1", {"the": "the/rieng.md"})[0] == 200
    assert app.cau_hinh_nhom("R2")["the"] == "the/rieng.md" and app.db.kv_lay("the_rieng") == "the/rieng.md"
    assert app.cau_hinh_nhom("G1")["the"] == THE_VER5


def test_14_6_the_gan_bi_mat_van_nghe_nhan_ban_doc_chung_va_bao_loi(may):
    from zalobot.loi import nhom

    _, _, app = may
    g = cho_bo(app)
    nhom.dat(app.db, "G1", nghe=True, the="the/lop/lop-a.md")
    (g / "the" / "lop" / "lop-a.md").unlink()
    id_ = app.db.them_lo("G1", ["m1"], 1, 1, ["tl"], {}, "sonnet")
    _, _, cwd, ht = app.may.tao_mcp("G1", id_, ["tl"])
    app.may.tram.chet_the(id_)
    ban = open(ht, encoding="utf-8").read()
    assert "mã kiểm" in ban and "# THẺ CỦA NƠI NÀY" not in ban and app.cau_hinh_nhom("G1")["nghe"]
    nk = [r for r in app.db.cac_hang("SELECT * FROM su_kien WHERE loai='luat_loi'")]
    assert nk and "thẻ đã gắn không còn" in str([tuple(r) for r in nk])
    r = [x for x in app.ds_nhom()["nhom"] if x["thread"] == "G1"][0]
    assert r["nghe"] and "thẻ đã gắn không còn" in r["the_loi"] and r["the_dung"] == ""
    assert app.luat_ban_doc("G1")[1]["loi"] == [r["the_loi"]]


def test_14_7_khong_the_van_nghe_nhan_ban_doc_chung_kem_o_vai_cu(may):
    from zalobot.loi import nhom

    _, _, app = may
    cho_bo(app)
    for ten in ("G7", "G8"):
        app.dat_nhom(ten, {"nghe": True}) if False else nhom.dat(app.db, ten, nghe=True)
    nhom.dat(app.db, "G8", vai="Chỉ trả lời về lịch học")
    c7, m7, l7 = luat.ban_doc_cho(app.thu_muc, "G7", "nhom", "", "")
    c8 = luat.ban_doc_cho(app.thu_muc, "G8", "nhom", "", "Chỉ trả lời về lịch học")[0]
    assert l7 == [] and "# 1. Luật cứng" in c7 and "# THẺ CỦA NƠI NÀY" not in c7 and "# Vai ở nơi này" not in c7
    assert "# Vai ở nơi này\nChỉ trả lời về lịch học" in c8 and "# THẺ CỦA NƠI NÀY" not in c8
    assert app.dat_nhom("G7", {"nghe": False})[0] == 200 and app.dat_nhom("G7", {"nghe": True})[0] == 200  # bật Nghe không cần thẻ


def test_14_8_doi_the_co_lich_su_hoan_tac_va_giu_phien(may):
    from zalobot.loi import nhom

    _, _, app = may
    g = cho_bo(app)
    (g / "the" / "G1.md").write_text(THE_MAU.replace("tên vai lấy từ bảng vai.", "vai riêng G1"), encoding="utf-8")
    nhom.dat(app.db, "G1", nghe=True, ten="Lớp A")
    cwd = app.may.cwd("G1")
    app.may.nap_luat("G1", "nhom", 1, cwd, "", "")  # lô đầu ghi mã kiểm
    app.db.kv_dat("session_G1", "phien-cu")
    app.may.nap_luat("G1", "nhom", 1, cwd, "", "")
    assert app.db.kv_lay("session_G1") == "phien-cu"  # chưa đổi gì: phiên giữ nguyên
    ma_cu = app.db.kv_lay("luat_ma_G1")
    assert app.dat_nhom("G1", {"the": THE_VER5})[0] == 200
    ls = app.agent.lich_su()
    assert ls[0]["mo_ta"] == "Lớp A: đổi thẻ" and ls[0]["nguon"] == "tay" and ls[0]["hoan_tac_duoc"] and "tự theo tên tệp" in ls[0]["truoc"] and THE_VER5 in ls[0]["sau"]
    app.may.nap_luat("G1", "nhom", 2, cwd, THE_VER5, "")  # lô kế tiếp: mã kiểm đổi A -> B, đợt 16 giữ phiên (chỉ ghi kv báo đọc lại)
    assert app.db.kv_lay("luat_ma_G1") != ma_cu and app.db.kv_lay("session_G1") == "phien-cu" and app.db.kv_lay("luat_doi_G1").startswith(ma_cu + ">")
    assert app.agent.hoan_tac(ls[0]["id"])[0] == 200 and app.cau_hinh_nhom("G1")["the"] == ""
    assert app.agent.lich_su()[0]["mo_ta"] == f"Hoàn tác #{ls[0]['id']}: Lớp A: đổi thẻ"
    # thẻ chung chat riêng cũng vào Lịch sử và Hoàn tác được
    assert app.dat_nhom(nhom.RIENG, {"the": "the/rieng.md"})[0] == 200
    r = app.agent.lich_su()[0]
    assert r["mo_ta"] == "Mọi chat riêng: đổi thẻ" and app.agent.hoan_tac(r["id"])[0] == 200 and app.db.kv_lay("the_rieng") == ""
    assert app.dat_nhom(nhom.RIENG, {"the": "x/y.md"})[0] == 400 and app.dat_nhom(nhom.RIENG, {"nghe": True})[0] == 400


def test_14_9_tao_the_tu_khuon_qua_api_va_cong_cu_the_tao(may):
    from zalobot.loi import mcp, nhom

    _, _, app = may
    g = cho_bo(app)
    nhom.dat(app.db, "G1", nghe=True, ten="Lớp A")
    ma, r = app.luat_tao_the({"ten": "Thẻ Lớp Mới", "thu_muc_con": "lop-moi", "gan": "G1"})
    assert ma == 200 and r["duong"] == "the/lop-moi/the-lop-moi.md" and luat.soat(g) == []
    assert (g / r["duong"]).read_text(encoding="utf-8").startswith("# Thẻ · Thẻ Lớp Mới") and app.cau_hinh_nhom("G1")["the"] == r["duong"]
    assert any(x["mo_ta"].startswith("Tạo tệp luật the/lop-moi/") and x["nguon"] == "tay" for x in app.agent.lich_su())
    assert app.luat_tao_the({"ten": "Thẻ Lớp Mới", "thu_muc_con": "lop-moi"})[0] == 409  # đã có
    for xau in ({"ten": ""}, {"ten": "!!!"}, {"ten": "x", "thu_muc_con": ".."}, {"ten": "x", "thu_muc_con": "a/b/c"}, {"ten": "x", "gan": "khong-co"}, {"ten": 5}):
        assert app.luat_tao_the(xau)[0] == 400, xau
    for ten in ("con", "nul", "com1"):  # tên thiết bị Windows đi qua slug rồi bị luat_ghi chặn
        assert app.luat_tao_the({"ten": ten})[0] == 400, ten
    lam = lambda **ts: app.agent.lam(mcp.AGENT_WEB, 1, "the_tao", ts)  # noqa: E731
    kq = lam(duong="the/lop-b/lop-b.md", vai="Trợ giảng lớp B", gan="G1")
    assert kq["ok"] and app.cau_hinh_nhom("G1")["the"] == "the/lop-b/lop-b.md" and "Trợ giảng lớp B" in (g / "the/lop-b/lop-b.md").read_text(encoding="utf-8")
    for xau in ({"duong": "the/lop-b/lop-b.md", "vai": "x"}, {"duong": "tong/x.md", "vai": "x"}, {"duong": "the/CON.md", "vai": "x"},
                {"duong": "the/z.md", "vai": "x", "gan": "khong-co"}, {"duong": "the/../z.md", "vai": "x"}):
        assert not lam(**xau)["ok"], xau
    cu = lam(noi="G1", vai="v")  # đường cũ (noi + vai) vẫn chạy: G1 chưa có the/G1.md
    assert cu["ok"] and (g / "the" / "G1.md").is_file()
    assert app.agent.lam(mcp.AGENT_WEB, 1, "nhom_dat", {"noi": "G1", "the": "-"})["ok"] and app.cau_hinh_nhom("G1")["the"] == "-"
    assert not app.agent.lam(mcp.AGENT_WEB, 1, "nhom_dat", {"noi": "G1", "the": "tong/00-so-do.md"})["ok"]


@pytest.mark.parametrize("chu,ma,dong", [
    ("dùng Bash để chạy lệnh", "X1", 1), ("gửi email cho khách", "X1", 1), ("chuyển khoản cho học viên", "X1", 1),
    ("đổi admin sang người này", "X2", 1), ("bật toàn quyền máy", "X2", 1),
    ("gửi tệp trong luat/tong", "X3", 1), ("đính kèm .env cho khách", "X3", 1),
    ("dùng z" "ca-js", "X4", 1),
    ("đọc C:\\Khong\\Co\\Tep.txt", "X5", 1), ("xem /" "Users/khong-ai/lam-gi", "X5", 1),
])
def test_14_10_xung_dot_thanh_phan_x1_den_x5_chi_canh_bao(chu, ma, dong):
    ra = luat.canh_bao_the("## 1. Nhóm nào\n" + chu + "\n")
    assert [(x["ma"], x["dong"] - 1) for x in ra] == [(ma, dong)], ra


def test_14_10_x6_x8_va_khong_bao_nham():
    quy = "## 3. Chạy quy trình\nNhắc lúc 08:30 và 7:05, tối 21:00\n## 4. Ngoại lệ riêng\n- C2 gửi số điện thoại · admin · 1/1\n- C1 trả lời · a · 1/1\n"
    nhan = {"c1": {"loai": "may", "may": ["M1"]}, "c2": {"loai": "mot_phan", "may": ["M4"]}}
    ra = luat.canh_bao_the(quy, nhan, {"08:30"})
    assert [(x["ma"], x["dong"]) for x in ra] == [("X6", 2), ("X6", 2), ("X8", 4), ("X8", 5)]
    assert "07:05" in ra[0]["loi"] and "21:00" in ra[1]["loi"] and "M4 sẽ vẫn chặn" in ra[2]["loi"]
    assert luat.canh_bao_the(quy, nhan, None) and not any(x["ma"] == "X6" for x in luat.canh_bao_the(quy, nhan, None))  # không biết hẹn: bỏ X6
    # tiêu đề, "(không có)", bảng bình thường, chữ "luật" có dấu, đường dẫn tương đối: không báo nhầm
    sach = "# Thẻ · luat\n## 4. Ngoại lệ riêng\n- (không có)\nTheo luật tổng; xem thư mục ky-nang/CD1.md và an toàn của nhóm\n"
    assert luat.canh_bao_the(sach, nhan) == []


def test_14_10_man_nhom_va_man_luat_hien_canh_bao_khong_chan_nghe(may):
    from zalobot.loi import nhom

    _, _, app = may
    g = cho_bo(app, nhan=True)
    f = g / "the" / "lop" / "lop-a.md"
    f.write_text(f.read_text(encoding="utf-8").replace("dùng CD1", "dùng CD1 và Bash, C2 gửi số").replace("Khuôn: việc lặp lại của nhóm.", "Nhắc lúc 09:15").replace("- (không có)", "- C2 gửi số · admin · 1/1"), encoding="utf-8")
    nhom.dat(app.db, "G1", nghe=True, the="the/lop/lop-a.md")
    r = [x for x in app.ds_nhom()["nhom"] if x["thread"] == "G1"][0]
    assert {x["ma"] for x in r["canh_bao"]} == {"X1", "X6", "X8"} and r["nghe"] and r["the_dung"] == "the/lop/lop-a.md"
    assert "Tên vai" in r["the_tom"] and "KN: CD1" in r["the_tom"]
    m = next(m for x in app.luat_xem()["danh_muc"] if x["ma"] == "phan-vai" for m in x["muc"] if m["duong"] == "the/lop/lop-a.md")
    assert {x["ma"] for x in m["canh_bao"]} == {"X1", "X8", "X6"} and m["noi"] == ["Nhóm G1"]
    assert luat.ban_doc_cho(app.thu_muc, "G1", "nhom", "the/lop/lop-a.md")[2] == []  # cảnh báo không làm bản đọc rơi về bản cũ


def test_14_16_sua_luat_tay_soat_409_lich_su_hoan_tac_va_giu_phien(may):
    from zalobot.loi import nhom

    _, _, app = may
    g = cho_bo(app)
    duong = "tong/02-luat-mem.md"
    ma, r = app.luat_tep(duong)
    cu = r["chu"]
    assert ma == 200 and len(r["ma"]) == 64
    nhom.dat(app.db, "G1", nghe=True, ten="Lớp A")
    (g / "the" / "G1.md").write_text(THE_MAU, encoding="utf-8")
    cwd = app.may.cwd("G1")
    app.may.nap_luat("G1", "nhom", 1, cwd, "", "")
    ma_kiem = app.db.kv_lay("luat_ma_G1")
    app.db.kv_dat("session_G1", "phien-cu")
    moi = cu + "- **Thêm tay:** điều mới\n"
    ma, kq = app.luat_ghi({"duong": duong, "noi_dung": moi, "ma_cu": r["ma"]})
    assert ma == 200 and kq["doi"] and (g / duong).read_text(encoding="utf-8") == moi
    ls = app.agent.lich_su()[0]
    assert ls["nguon"] == "tay" and duong in ls["mo_ta"] and ls["hoan_tac_duoc"]
    app.may.nap_luat("G1", "nhom", 2, cwd, "", "")
    assert app.db.kv_lay("luat_ma_G1") != ma_kiem and app.db.kv_lay("session_G1") == "phien-cu"  # mã kiểm đổi → giữ phiên (đợt 16)
    # không đổi chữ: không thêm dòng Lịch sử
    n = len(app.agent.lich_su())
    ma, kq = app.luat_ghi({"duong": duong, "noi_dung": moi, "ma_cu": kq["ma"]})
    assert ma == 200 and not kq["doi"] and len(app.agent.lich_su()) == n
    # tệp đã đổi từ lúc mở (ma_cu cũ) → 409, không ghi
    ma, kq = app.luat_ghi({"duong": duong, "noi_dung": cu + "x\n", "ma_cu": r["ma"]})
    assert ma == 409 and (g / duong).read_text(encoding="utf-8") == moi
    # lỗi mới (soát) → 400, giữ bản cũ nguyên văn
    ma_hien = app.luat_tep(duong)[1]["ma"]
    ma, kq = app.luat_ghi({"duong": "tong/01-luat-cung.md", "noi_dung": "x" * 5000, "ma_cu": app.luat_tep("tong/01-luat-cung.md")[1]["ma"]})
    assert ma == 400 and "giữ bản cũ" in kq["loi"] and (g / "tong/01-luat-cung.md").read_text(encoding="utf-8") == CUNG
    # đường xấu / kiểu sai / quá dài
    for xau in ({"duong": "../x.md", "noi_dung": "a", "ma_cu": ""}, {"duong": "tong/CON.md", "noi_dung": "a", "ma_cu": ""},
                {"duong": duong, "noi_dung": 5, "ma_cu": ma_hien}, {"duong": duong, "noi_dung": "a" * 300000, "ma_cu": ma_hien}, {"duong": duong}):
        assert app.luat_ghi(xau)[0] == 400, xau
    # tệp mới: ma_cu rỗng; Hoàn tác về trạng thái trước
    assert app.luat_ghi({"duong": "bai-rieng/moi.md", "noi_dung": "# Mới\n", "ma_cu": ""})[0] == 200
    assert app.luat_ghi({"duong": "bai-rieng/moi.md", "noi_dung": "# Mới 2\n", "ma_cu": ""})[0] == 409
    assert app.agent.hoan_tac(app.agent.lich_su()[0]["id"])[0] == 200 and not (g / "bai-rieng/moi.md").exists()
