"""Đợt 5: máy ghép luật (soát 5 lỗi, giữ bản cũ), thẻ và Nghe, Nhập/Xuất/Hoàn tác. Bộ luật thử dựng từ khuôn mau-luat/."""

import io
import shutil
import stat
import sys
import zipfile
from pathlib import Path

import pytest

from tests.helpers import tam
from zalobot.loi import luat

MAU = Path(__file__).resolve().parents[2] / "mau-luat"


def bo(thread="1001"):
    d = tam()
    shutil.copytree(MAU, d / "luat")
    shutil.copy(d / "luat" / "the" / "khuon.md", d / "luat" / "the" / f"{thread}.md")
    return d


def nen(tep):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for ten, noi in tep:
            z.writestr(ten, noi)
    return b.getvalue()


def nen_bo(goc, boc=""):
    return nen([(boc + f, (goc / f).read_bytes()) for f in luat.cac_tep(goc)])


def test_khuon_0_loi_va_ban_doc_du_thanh_phan_dung_thu_tu():
    d = bo()
    goc = d / "luat"
    assert luat.soat(goc) == []
    chu, ma, loi = luat.ban_doc_cho(d, "1001")
    assert not loi and chu.splitlines()[0] == f"<!-- mã kiểm {ma} -->" and len(ma) == 8
    moc = ["Thứ tự khi hai điều", "# Sơ đồ bộ luật", "# Luật cứng", "# Luật mềm", "# Vai", "# Bảng đối tượng", "# Kỹ năng", "- AA1 · Tên kỹ năng",
           "# Năng lực", "# Bài riêng", "# Cách viết tin", "# THẺ CỦA NƠI NÀY"]
    vi_tri = [chu.index(m) for m in moc]
    assert vi_tri == sorted(vi_tri)
    assert "mục đích, lúc dùng" not in chu and "{GOC}" not in chu and "viết chi tiết hơn" not in chu  # chỉ mã + tên, bản rút


def sua(goc, rel, cu, moi):
    f = goc / rel
    s = f.read_text(encoding="utf-8")
    assert cu in s
    f.write_text(s.replace(cu, moi), encoding="utf-8")


@pytest.mark.parametrize("rel,cu,moi,loi", [
    ("tong/02-luat-mem.md", "linh hoạt.", "x" * 15000, "bản đọc"),
    ("tong/01-luat-cung.md", "được làm.", "x" * 1200, "luật cứng"),
    ("the/1001.md", "## 3. Chạy quy trình", "## 3. Khác", 'thiếu mục "Chạy quy trình"'),
    ("the/1001.md", "tên vai lấy từ bảng vai.", "dùng AA9", "mã kỹ năng AA9"),
    ("tong/03-bang-vai.md", "Tên năng lực |", "AA7 |", "mã kỹ năng AA7"),
    ("the/1001.md", "- (không có)", "- im sau 22 giờ", "ngoại lệ thiếu"),
])
def test_nam_loi_thi_giu_ban_cu_va_chi_dung_tep(rel, cu, moi, loi):
    d = bo()
    cu_chu, cu_ma, _ = luat.ban_doc_cho(d, "1001")
    sua(d / "luat", rel, cu, moi)
    chu, ma, ds = luat.ban_doc_cho(d, "1001")
    assert (chu, ma) == (cu_chu, cu_ma) and any(loi in x for x in ds), ds
    assert any(x.startswith(("the/1001.md:", rel + ":")) for x in ds), ds


def test_ngoai_le_du_nguon_ngay_thi_nhan_va_lo_ke_dung_ban_moi():
    d = bo()
    ma_cu = luat.ban_doc_cho(d, "1001")[1]
    sua(d / "luat", "the/1001.md", "- (không có)", "- im sau 22 giờ · admin · 08/12.")
    chu, ma, loi = luat.ban_doc_cho(d, "1001")
    assert not loi and ma != ma_cu and "im sau 22 giờ" in chu


def test_the_rieng_dung_chung_va_nang_cap_o_vai_khong_de_the_co_san():
    d = bo()
    assert luat.tim_the(d / "luat", "9999", "rieng") == "the/rieng.md" and luat.tim_the(d / "luat", "9999") is None
    assert luat.tao_the_tu_vai(d, "2002", "nhom", "Nhóm thử", "## không phải tiêu đề\nTrả lời ngắn") is True
    assert luat.soat(d / "luat") == [] and "Trả lời ngắn" in luat.ban_doc_cho(d, "2002")[0]
    assert luat.tao_the_tu_vai(d, "1001", "nhom", "x", "khác") is False


def test_nhap_xuat_hoan_tac_dung_noi_dung():
    d = tam()
    nguon = bo() / "luat"
    assert luat.nhap(d, nen_bo(nguon, "goi-trong-thu-muc/")) == []
    goc = d / "luat"
    assert luat.cac_tep(goc) == luat.cac_tep(nguon)
    with zipfile.ZipFile(io.BytesIO(luat.xuat(d))) as z:
        assert {n: z.read(n) for n in z.namelist()} == {f: (nguon / f).read_bytes() for f in luat.cac_tep(nguon)}
    sua(nguon, "tong/02-luat-mem.md", "linh hoạt.", "bản hai.")
    assert luat.nhap(d, nen_bo(nguon)) == [] and "bản hai." in (goc / "tong/02-luat-mem.md").read_text(encoding="utf-8")
    assert luat.hoan_tac(d) and "linh hoạt." in (goc / "tong/02-luat-mem.md").read_text(encoding="utf-8")
    assert luat.hoan_tac(d) and luat.cac_tep(goc) == []  # trước lần nhập đầu chưa có gì
    assert not luat.hoan_tac(d)


def _lien_ket():
    i = zipfile.ZipInfo("the/lk.md")
    i.external_attr = (stat.S_IFLNK | 0o777) << 16
    return i


@pytest.mark.parametrize("them", [
    [("../ngoai.md", "x")], [("a/../../ngoai.md", "x")], [("/etc/ngoai.md", "x")], [("C:/ngoai.md", "x")], [("a\\..\\ngoai.md", "x")],
    [(_lien_ket(), "/etc/hosts")], [("chay.py", "x")], [("to.md", "x" * ((1 << 20) + 1))],
    [(f"n/{i}.md", "x" * (1 << 20)) for i in range(21)], [(f"n/{i}.md", "x") for i in range(2001)], [("luu-tru/a.md", "x")],
], ids=["cham_cham", "cham_cham_giua", "tuyet_doi", "o_dia", "gach_nguoc", "symlink", "py", "qua_1mb", "tong_20mb", "qua_2000_tep", "luu_tru"])
def test_nhap_zip_xau_khong_doi_gi_khong_ghi_ra_ngoai(them):
    d = bo()
    truoc = {p: p.read_bytes() for p in d.rglob("*") if p.is_file()}
    tep = [(f, (d / "luat" / f).read_bytes()) for f in luat.cac_tep(d / "luat")]
    assert luat.nhap(d, nen(tep + them))
    assert {p: p.read_bytes() for p in d.rglob("*") if p.is_file()} == truoc and not (d.parent / "ngoai.md").exists()


def test_nhap_bo_co_loi_hoac_khong_phai_zip_thi_khong_ap_dung():
    d = bo()
    nguon = bo() / "luat"
    sua(nguon, "the/1001.md", "- (không có)", "- thiếu nguồn")
    assert any("ngoại lệ thiếu" in x for x in luat.nhap(d, nen_bo(nguon)))
    assert luat.nhap(d, b"khong phai zip") and luat.nhap(d, nen([("a.md", "x")]))
    assert not luat.co_hoan_tac(d) and luat.soat(d / "luat") == []


@pytest.mark.skipif(sys.platform == "win32", reason="tạo symlink cần quyền riêng")
def test_tep_an_va_symlink_trong_bo_khong_duoc_doc_hay_xuat():
    d = bo()
    goc = d / "luat"
    (d / "bi-mat.md").write_text("BI-MAT")
    (goc / "the" / "lk.md").symlink_to(d / "bi-mat.md")
    assert "the/lk.md" not in luat.cac_tep(goc) and luat.doc_tep(goc, "the/lk.md") is None and luat.doc_tep(goc, "../bi-mat.md") is None
    assert b"BI-MAT" not in zipfile.ZipFile(io.BytesIO(luat.xuat(d))).read(luat.cac_tep(goc)[0])
    assert "the/lk.md" not in zipfile.ZipFile(io.BytesIO(luat.xuat(d))).namelist()


@pytest.mark.parametrize("cach", ["het_bo", "mat_the"])
def test_het_ban_doc_thi_go_claude_md_va_ban_da_cat(tmp_path, cach):
    d = bo("G1")
    cwd = tmp_path / "nhom"
    cwd.mkdir()
    chu = luat.ban_doc_cho(d, "G1")[0]
    luat.chep_vao_nhom(d, cwd, chu)
    assert (cwd / "CLAUDE.md").read_text(encoding="utf-8") == chu
    (d / "luat" / ("tong/01-luat-cung.md" if cach == "het_bo" else "the/G1.md")).unlink()
    sau = luat.ban_doc_cho(d, "G1")[0]
    if cach == "het_bo":
        assert sau == "" and not (d / "luat-ban-doc" / "G1.md").exists()
    else:  # 14-B: mất thẻ thì nơi đó nhận bản đọc chung (thẻ không bắt buộc), không còn mục THẺ
        assert sau and "# THẺ CỦA NƠI NÀY" not in sau and (d / "luat-ban-doc" / "G1.md").is_file()
        luat.chep_vao_nhom(d, cwd, sau)
        assert "# THẺ CỦA NƠI NÀY" not in (cwd / "CLAUDE.md").read_text(encoding="utf-8")
    luat.chep_vao_nhom(d, cwd, "")
    assert list(cwd.iterdir()) == []


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cần quyền riêng mới tạo được symlink")
def test_claude_md_la_symlink_thi_go_lien_ket_khong_dung_vao_dich(tmp_path):
    ngoai = tmp_path / "ngoai.md"
    ngoai.write_text("giữ nguyên", encoding="utf-8")
    cwd = tmp_path / "nhom"
    cwd.mkdir()
    (cwd / "CLAUDE.md").symlink_to(ngoai)
    luat.chep_vao_nhom(tmp_path, cwd, "")
    assert not (cwd / "CLAUDE.md").is_symlink() and ngoai.read_text(encoding="utf-8") == "giữ nguyên"


# ---- Hoàn tác lần Nhập: chỉ lùi khi bộ luật CHƯA bị sửa từng tệp sau lần Nhập (lỗi đo bot thật) ----

def test_hoan_tac_ngay_sau_nhap_thi_ve_bo_cu():
    d = tam()
    nguon = bo() / "luat"
    assert luat.nhap(d, nen_bo(nguon)) == [] and luat.co_hoan_tac(d)
    sua(nguon, "tong/02-luat-mem.md", "linh hoạt.", "bản hai.")
    assert luat.nhap(d, nen_bo(nguon)) == [] and luat.co_hoan_tac(d)  # nhập xong, chưa sửa gì
    assert luat.hoan_tac(d) and "linh hoạt." in (d / "luat/tong/02-luat-mem.md").read_text(encoding="utf-8")


def test_hoan_tac_sau_khi_sua_tep_thi_tu_choi_va_bo_luat_khong_doi():
    d = tam()
    nguon = bo() / "luat"
    assert luat.nhap(d, nen_bo(nguon)) == []
    sua(nguon, "tong/02-luat-mem.md", "linh hoạt.", "bản hai.")
    assert luat.nhap(d, nen_bo(nguon)) == []
    goc = d / "luat"
    (goc / "tong/02-luat-mem.md").write_text("admin sửa tay sau khi nhập", encoding="utf-8")  # luat_ghi / Lưu thẻ
    truoc = {p: p.read_bytes() for p in goc.rglob("*") if p.is_file()}
    assert luat.co_hoan_tac(d) is False                      # nút phải xám
    assert luat.hoan_tac(d) is False                          # không lùi, không xoá sửa tay
    assert {p: p.read_bytes() for p in goc.rglob("*") if p.is_file()} == truoc
    assert luat._duoc_hoan_tac(goc)[1].startswith("Bộ luật đã sửa sau lần Nhập")


def test_ban_luu_cu_khong_co_dau_van_tay_thi_khong_hoan_tac_duoc():
    """Bộ đã nhập từ bản cũ (chưa có tệp dấu): coi như không hoàn tác được, cho an toàn."""
    d = tam()
    nguon = bo() / "luat"
    assert luat.nhap(d, nen_bo(nguon)) == []
    (d / "luat" / luat.DAU_VAN_TAY).unlink()  # giả lập bộ nhập bằng bản chưa có dấu vân tay
    assert luat.co_hoan_tac(d) is False and luat.hoan_tac(d) is False


def test_hoan_tac_hai_lan_lien_tiep_van_dung_va_tep_dau_khong_lot_vao_bo():
    d = tam()
    nguon = bo() / "luat"
    assert luat.nhap(d, nen_bo(nguon)) == []
    sua(nguon, "tong/02-luat-mem.md", "linh hoạt.", "bản hai.")
    assert luat.nhap(d, nen_bo(nguon)) == []
    goc = d / "luat"
    assert luat.hoan_tac(d) and "linh hoạt." in (goc / "tong/02-luat-mem.md").read_text(encoding="utf-8")
    assert luat.co_hoan_tac(d) and luat.hoan_tac(d)  # lùi tiếp về trước lần Nhập đầu (thư mục rỗng)
    assert luat.cac_tep(goc) == []
    # tệp dấu vân tay là tệp ẩn: không vào bộ (.md), không vào soát, không vào Xuất
    assert not any(luat.DAU_VAN_TAY in f for f in luat.cac_tep(d))
