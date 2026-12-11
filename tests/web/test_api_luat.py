"""Đợt 5 qua HTTP thật: Nhập/Xuất cần cookie và cùng gốc, chưa thẻ không bật Nghe, nâng cấp ô vai, lô nạp bản đọc và ghi mã kiểm."""

import http.client
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

from tests.loi.test_luat import MAU, bo, nen_bo
from tests.web.test_api_dot2 import NaoKhong, goi, may  # noqa: F401 - fixture dùng chung
from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung
from zalobot.loi import dieu_hanh, gom, nhom
from zalobot.loi.may import bam_che, don_tam
from zalobot.nao.giao_dien import KetQua
from zalobot.zalo import cau


def tho(cong, ck, than, origin=True):
    c = http.client.HTTPConnection("127.0.0.1", cong)
    h = {"Cookie": ck} if ck else {}
    origin and h.update(Origin=f"http://127.0.0.1:{cong}")
    c.request("POST", "/api/luat/nhap", than, h)
    r = c.getresponse()
    return r.status, r.read().decode()


def test_nhap_xuat_can_cookie_cung_goc_roi_ap_dung_xem_va_hoan_tac(may):
    cong, ck, app = may
    goi_zip = nen_bo(bo("G1") / "luat")
    assert tho(cong, "", goi_zip)[0] == 401 and tho(cong, ck, goi_zip, origin=False)[0] == 403
    assert goi(cong, "", "GET", "/api/luat/xuat")[0] == 401 and goi(cong, "", "GET", "/api/luat")[0] == 401
    assert goi(cong, ck, "GET", "/api/luat")[1]["dang_dung"] is False
    assert tho(cong, ck, goi_zip)[0] == 200
    r = goi(cong, ck, "GET", "/api/luat")[1]
    assert r["dang_dung"] and r["loi"] == [] and r["co_hoan_tac"] and "the/G1.md" in r["tep"]
    assert [(x["thread"], x["the"]) for x in r["nhom"]] == [("G1", "the/G1.md")] and len(r["nhom"][0]["ma"]) == 8
    assert "# Luật cứng" in goi(cong, ck, "GET", "/api/luat/tep?duong=tong/01-luat-cung.md")[1]["chu"]
    assert goi(cong, ck, "GET", "/api/luat/tep?duong=../a.db")[0] == 404
    assert "# THẺ CỦA NƠI NÀY" in goi(cong, ck, "GET", "/api/luat/ban-doc?thread=G1")[1]["chu"]
    c = http.client.HTTPConnection("127.0.0.1", cong)
    c.request("GET", "/api/luat/xuat", headers={"Cookie": ck})
    x = c.getresponse()
    assert x.status == 200 and "tong/01-luat-cung.md" in zipfile.ZipFile(io.BytesIO(x.read())).namelist()
    assert goi(cong, ck, "POST", "/api/luat/hoan-tac")[0] == 200 and goi(cong, ck, "GET", "/api/luat")[1]["dang_dung"] is False
    assert goi(cong, ck, "POST", "/api/luat/hoan-tac")[0] == 409


def test_chua_the_khong_bat_duoc_nghe_va_lo_nap_ban_doc_ghi_ma_kiem(may):
    cong, ck, app = may
    shutil.copytree(MAU, app.thu_muc / "luat")
    st, r = goi(cong, ck, "POST", "/api/nhom/G2", {"nghe": True})
    assert st == 200 and nhom.lay(app.db, "G2")["nghe"]  # 14-B: thẻ không bắt buộc, không thẻ vẫn nghe
    id_ = app.db.them_lo("G2", ["mG2"], 1, 1, ["tl"], {}, "sonnet")
    _, _, cwd0, ht0 = app.may.tao_mcp("G2", id_, ["tl"])
    app.may.tram.chet_the(id_)
    chung_ = open(ht0, encoding="utf-8").read()
    assert "mã kiểm" in chung_ and "# THẺ CỦA NƠI NÀY" not in chung_ and "# Luật cứng" in chung_ or "Luật cứng" in chung_  # bản đọc chung
    shutil.copy(MAU / "the" / "khuon.md", app.thu_muc / "luat" / "the" / "G2.md")
    id_ = app.db.them_lo("G2", ["mG2b"], 1, 1, ["tl"], {}, "sonnet")
    cfg, the, cwd, he_thong = app.may.tao_mcp("G2", id_, ["tl"])
    app.may.tram.chet_the(id_)
    ban = open(he_thong, encoding="utf-8").read()
    ma = app.db.hang("SELECT luat FROM lo WHERE id=?", (id_,))[0]
    assert ban.startswith("KHỐI AN TOÀN") and f"mã kiểm {ma}" in ban and "# THẺ CỦA NƠI NÀY" in ban
    claude_md = open(cwd + "/CLAUDE.md", encoding="utf-8").read()
    assert f"mã kiểm {ma}" in claude_md and open(cwd + "/luat/ky-nang/AA1.md", encoding="utf-8").read()
    assert not (app.thu_muc / "nhom" / "G2" / "luat" / "the").exists()  # không chép thẻ (kể cả của nhóm khác)


def test_nang_cap_o_vai_thanh_the_khong_tat_nghe(may):
    _, _, app = may
    nhom.dat(app.db, "G1", nghe=True, vai="Trả lời thật ngắn")
    app.db.kv_dat("luat_nang_cap", "")
    moi = dieu_hanh.DieuHanh(app.db, cau.FakeBridge("100"), NaoKhong(), app.thu_muc, gom_giay=0)
    assert nhom.lay(moi.db, "G1")["nghe"] and "Trả lời thật ngắn" in (app.thu_muc / "luat" / "the" / "G1.md").read_text(encoding="utf-8")
    moi.may.dong()


def test_man_luat_nhap_xem_chu_thuong_va_hoan_tac(may, trinh_duyet, tmp_path):
    cong, ck, app = may
    goc = bo("G1") / "luat"
    doc = '<img src=x onerror="window.dinh=1">'
    (goc / "bai-rieng" / "thu.md").write_text("# Bài thử\n" + doc + "\n", encoding="utf-8")
    (tmp_path / "bo.zip").write_bytes(nen_bo(goc))
    (tmp_path / "hong.zip").write_bytes(b"khong phai zip")
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ngu_canh = trinh_duyet.new_context()
    ngu_canh.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ngu_canh.new_page()
    p.goto(f"http://127.0.0.1:{cong}/#luat")
    p.wait_for_selector("#lu-chon")
    assert p.locator("#luat textarea").count() == 0 and p.locator("#luat input:not([type=file]):not(#lu-tao input)").count() == 0  # chỉ xem (hộp Tạo thẻ ẩn, đóng)
    p.set_input_files("#lu-tep", str(tmp_path / "hong.zip"))
    p.wait_for_selector("#lu-kq:has-text('Chưa áp dụng')")
    p.set_input_files("#lu-tep", str(tmp_path / "bo.zip"))
    p.click(".lu-dmt:has-text('Khác')")
    p.click(".lu-tep[title='bai-rieng/thu.md']")
    p.wait_for_selector("#lu-nd:has-text('onerror')")
    assert p.locator("#lu-nd img").count() == 0 and p.evaluate("() => window.dinh") is None
    p.click("#lu-nhom summary")
    p.click("#lu-nhom button:has-text('Xem bản đọc')")
    p.wait_for_selector("#lu-nhom :has-text('THẺ CỦA NƠI NÀY')")
    p.screenshot(path=str(tmp_path / "luat.png"), full_page=True)
    p.click("#lu-hoan")
    p.click("#lu-hoan")
    p.wait_for_selector("#lu-kq:has-text('Đã về bộ luật trước')")
    assert not (app.thu_muc / "luat" / "tong").exists()
    ngu_canh.close()


def mot_lo(app, so):
    id_ = app.db.them_lo("G1", [f"m{so}"], 1, 1, ["tl"], {}, "sonnet")
    _, _, cwd, he_thong = app.may.tao_mcp("G1", id_, ["tl"])
    app.may.tram.chet_the(id_)
    return Path(cwd), Path(he_thong).read_text(encoding="utf-8")


def test_hoan_tac_thi_lo_ke_tiep_khong_con_claude_md_lan_bai_luat(may):
    cong, ck, app = may
    assert tho(cong, ck, nen_bo(bo("G1") / "luat"))[0] == 200
    cwd, ban = mot_lo(app, 1)
    cache = app.thu_muc / "luat-ban-doc" / "G1.md"
    assert (cwd / "CLAUDE.md").is_file() and (cwd / "luat").is_dir() and cache.is_file() and "mã kiểm" in ban
    assert goi(cong, ck, "POST", "/api/luat/hoan-tac")[0] == 200 and not cache.exists()
    cwd, ban = mot_lo(app, 2)
    assert not (cwd / "CLAUDE.md").exists() and not (cwd / "luat").exists() and "mã kiểm" not in ban


class NaoGhi(NaoKhong):
    """Ghi lại session mỗi lô được resume, mỗi lô trả một session mới."""

    def __init__(self):
        self.resume = []

    def chay_lo(self, lo):
        self.resume.append(lo.session)
        return KetQua("ok", session=f"S{len(self.resume)}")


@pytest.mark.parametrize("loai,the", [("nhom", "G1.md"), ("rieng", "rieng.md")])
def test_ma_luat_doi_hoac_mat_thi_lo_sau_mo_phien_moi(may, loai, the):
    _, _, app = may
    nhom.dat(app.db, "G1", loai=loai, nghe=True)
    nao = app.may.cl.nao = NaoGhi()
    app.may.cl.mo(0, None, "100", nhom.bang_gom(app.db))

    def mot(so):
        lo = gom.Lo("G1", 1)
        lo.msg_ids, lo.chay = ["mG1"], 1
        app.may.cl._chay(lo)
        assert len(nao.resume) == so
        return nao.resume[-1]

    def so_lan_luat_doi():
        return [r[0] for r in app.db.cac_hang("SELECT chi_tiet FROM su_kien WHERE loai='lam_moi'")].count(
            json.dumps({"thread": bam_che("G1"), "ly_do": "luật đổi"}, ensure_ascii=False))

    assert mot(1) is None and mot(2) == "S1" and so_lan_luat_doi() == 0  # chưa có luật: giữ phiên
    shutil.copytree(MAU, app.thu_muc / "luat")
    tep = app.thu_muc / "luat" / "the" / the
    shutil.copy(MAU / "the" / "khuon.md", tep)
    assert mot(3) is None and so_lan_luat_doi() == 1  # vừa có luật
    assert mot(4) == "S3" and so_lan_luat_doi() == 1  # cùng mã: resume
    app.db.kv_dat("session_fm_G1", "FM-cu")
    cung = app.thu_muc / "luat" / "tong" / "01-luat-cung.md"
    cung.write_text(cung.read_text(encoding="utf-8") + "Thêm một điều.\n", encoding="utf-8")
    assert mot(5) == "S4" and so_lan_luat_doi() == 1 and app.db.kv_lay("session_fm_G1") == "FM-cu"  # mã đổi A -> B: GIỮ phiên (đợt 16)
    assert mot(6) == "S5"
    shutil.rmtree(app.thu_muc / "luat")
    assert mot(7) is None and so_lan_luat_doi() == 2 and mot(8) == "S7"  # mất luật: vẫn cắt
    assert (app.thu_muc / "luu-tru" / "G1").is_dir()
    shutil.copytree(MAU, app.thu_muc / "luat")
    shutil.copy(MAU / "the" / "khuon.md", tep)
    assert app.may.mo_phien("G1")[0] == 409 and not app.db.kv_lay("session_G1")  # phiên web cũng không resume phiên cũ


def chay_mot_lo(app):
    app.may.cl.mo(0, None, "100", nhom.bang_gom(app.db))
    lo = gom.Lo("G1", 1)
    lo.msg_ids, lo.chay = ["mG1"], 1
    app.may.cl._chay(lo)


@pytest.mark.parametrize("ket", ["ok", "timeout", "loi", "nem"])
def test_nk57_lo_xong_kieu_nao_cung_xoa_tep_tam(may, ket):
    _, _, app = may
    thay = []

    class Nao(NaoKhong):
        def chay_lo(self, lo):
            thay.append((Path(lo.he_thong).is_file(), Path(lo.mcp_config).is_file()))
            if ket == "nem":
                raise RuntimeError("bộ não hỏng")
            return KetQua(ket)

    app.may.cl.nao = Nao()
    chay_mot_lo(app)
    assert thay == [(True, True)] and list((app.thu_muc / "tam").iterdir()) == []


@pytest.mark.parametrize("hong", [False, True])
def test_nk57_phien_web_dong_hoac_khong_mo_duoc_thi_xoa_tep_tam(may, hong):
    _, _, app = may
    dong = []

    class Nao(NaoKhong):
        def mo_phien(self, lo, khi_thoat=None, cot=120, hang=32):
            if hong:
                raise OSError("không mở được")
            dong.append(khi_thoat)
            return object()

    app.may.nao = Nao()
    app.may.cl.mo(0, None, "100", nhom.bang_gom(app.db))
    app.db.kv_dat("session_G1", "S1")
    if hong:
        with pytest.raises(OSError):
            app.may.mo_phien("G1")
    else:
        assert app.may.mo_phien("G1")[0] == 200 and len(list((app.thu_muc / "tam").iterdir())) == 2
        dong[0]()
    assert list((app.thu_muc / "tam").iterdir()) == []


def test_nk57_khoi_dong_chi_xoa_tep_tam_cua_lo(tmp_path):
    (tmp_path / "tam").mkdir()
    for ten in ("he-thong-7.md", "mcp-ab12.json", "khac.txt"):
        (tmp_path / "tam" / ten).write_text("x")
    (tmp_path / "he-thong-ngoai.md").write_text("x")
    don_tam(tmp_path)
    don_tam(tmp_path / "chua-co")
    assert [p.name for p in (tmp_path / "tam").iterdir()] == ["khac.txt"] and (tmp_path / "he-thong-ngoai.md").is_file()


def test_nk58_nhap_bao_tep_an_va_rac_bi_bo(may):
    cong, ck, app = may
    ra = io.BytesIO(nen_bo(bo("G1") / "luat"))
    with zipfile.ZipFile(ra, "a") as z:
        for ten in (".agents/a/SKILL.md", ".agents/b.md", ".cursor/c.md", "tong/.DS_Store", "__MACOSX/x.md"):
            z.writestr(ten, "rác")
    st, chu = tho(cong, ck, ra.getvalue())
    r = json.loads(chu)
    assert st == 200 and r["so_bo_qua"] == 5 and r["bo_qua"] == [".DS_Store", ".agents/", ".cursor/", "__MACOSX/"]
    assert not (app.thu_muc / "luat" / ".agents").exists()
    assert json.loads(tho(cong, ck, nen_bo(bo("G1") / "luat"))[1])["so_bo_qua"] == 0


def test_nk59_nhat_ky_tra_su_kien_luat_kem_ten_noi(may):
    cong, ck, app = may
    app.db.ghi_su_kien(app.dong_ho(), "lam_moi", thread=bam_che("G1"))  # nút Làm mới: không vẽ
    app.db.ghi_su_kien(app.dong_ho(), "lam_moi", thread=bam_che("G1"), ly_do="luật đổi")
    app.db.ghi_su_kien(app.dong_ho(), "luat_loi", thread=bam_che("G2"), loi=["the/G2.md:3: thiếu mục"], dung_ban_cu=True)
    for i in range(150):
        app.db.ghi_su_kien(app.dong_ho(), "im_tin", thread="…")
    r = goi(cong, ck, "GET", "/api/nhat-ky?loc=can_xem&ngay=1")[1]["su_kien_luat"]
    assert [(x["loai"], x["ten_nhom"]) for x in r] == [("luat_loi", "Nhóm G2"), ("lam_moi", "Nhóm G1")]
    assert r[0]["loi"] == ["the/G2.md:3: thiếu mục"] and r[0]["dung_ban_cu"]
    assert [x["loai"] for x in app.nhat_ky(thread="G1")["su_kien_luat"]] == ["lam_moi"]


def test_nk59_man_nhat_ky_ve_su_kien_xen_theo_gio_bang_chu_thuong(may, trinh_duyet):
    cong, ck, app = may
    t = app.dong_ho()
    id_ = app.db.them_lo("G1", ["mG1"], t - 20, t - 20, ["tl"], {}, "sonnet")
    app.db.xong_lo(id_, "tra_loi", t - 19, 1, [])
    app.db.ghi_su_kien(t - 30, "lam_moi", thread=bam_che("G1"), ly_do="luật đổi")
    app.db.ghi_su_kien(t - 10, "luat_loi", thread=bam_che("G1"), loi=['<img src=x onerror="window.dinh=1">:1: lỗi'], dung_ban_cu=False)
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ngu_canh = trinh_duyet.new_context()
    ngu_canh.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ngu_canh.new_page()
    p.goto(f"http://127.0.0.1:{cong}/#nhatky")
    p.select_option("#l2-loc", "tat_ca")
    p.wait_for_function("() => document.querySelectorAll('#l2-ds .dong').length === 3")
    chu = p.locator("#l2-ds .dong .kq").all_inner_texts()
    assert "Bộ luật có lỗi, bot dùng ô Vai" == chu[0] and chu[2] == "Bắt đầu phiên mới: luật đổi"
    assert "onerror" in p.inner_text("#l2-ds") and p.locator("#l2-ds img").count() == 0 and p.evaluate("() => window.dinh") is None
    ngu_canh.close()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cần quyền riêng mới tạo được symlink")
def test_nk57_tam_la_lien_ket_ra_ngoai_thi_khong_xoa_gi(may, tmp_path):
    _, _, app = may
    ngoai = tmp_path / "ngoai"
    ngoai.mkdir()
    (ngoai / "he-thong-x.md").write_text("giữ nguyên")
    shutil.rmtree(app.thu_muc / "tam", ignore_errors=True)
    (app.thu_muc / "tam").symlink_to(ngoai, target_is_directory=True)
    don_tam(app.thu_muc)
    assert (ngoai / "he-thong-x.md").is_file()
    app.may.tep_tam["x"] = [str(app.thu_muc / "tam" / "he-thong-x.md")]
    app.may.xoa_tam("x")
    assert (ngoai / "he-thong-x.md").read_text() == "giữ nguyên"


def test_12_xuat_luat_luu_tep_tren_may_vi_chrome_bot_khong_tai_xuong_duoc(may, monkeypatch):
    from zalobot.nen import chung

    cong, ck, app = may
    mo, nha = [], app.thu_muc / "nha"
    monkeypatch.setattr(chung, "mo_thu_muc", mo.append)  # không mở Finder thật
    monkeypatch.setattr(Path, "home", lambda: nha)  # không ghi vào Downloads thật
    assert goi(cong, "", "POST", "/api/luat/xuat-tep")[0] == 401 and not mo
    assert tho(cong, ck, nen_bo(bo("G1") / "luat"))[0] == 200
    st, r = goi(cong, ck, "POST", "/api/luat/xuat-tep")
    f = Path(r["tep"])
    assert st == 200 and f.parent == nha / "Downloads" and mo == [f.parent]
    assert "tong/01-luat-cung.md" in zipfile.ZipFile(f).namelist()
    assert sys.platform == "win32" or f.stat().st_mode & 0o077 == 0


def test_hoan_tac_lan_nhap_bi_tu_choi_409_sau_khi_sua_tep(may):
    """Lỗi đo bot thật: Hoàn tác ở màn Luật lùi cả bộ về bản lưu cũ, xoá sạch sửa tay sau lần Nhập. Nay phải 409."""
    cong, ck, app = may
    nguon = bo("G1") / "luat"
    assert tho(cong, ck, nen_bo(nguon))[0] == 200
    r = goi(cong, ck, "GET", "/api/luat")[1]
    assert r["co_hoan_tac"] is True                       # vừa nhập, chưa sửa: nút bật
    # sửa một tệp luật bằng đường Lưu của màn (luat_ghi) — như admin sửa tay sau khi nhập
    goc = app.thu_muc / "luat"
    tep = "tong/02-luat-mem.md"
    cu = (goc / tep).read_text(encoding="utf-8")
    import hashlib
    st, _ = goi(cong, ck, "POST", "/api/luat/ghi", {"duong": tep, "noi_dung": cu + "\n- Sửa tay sau khi nhập.\n",
                                                    "ma_cu": hashlib.sha256(cu.encode()).hexdigest()})
    assert st == 200
    truoc = {p: p.read_bytes() for p in goc.rglob("*") if p.is_file()}
    assert goi(cong, ck, "GET", "/api/luat")[1]["co_hoan_tac"] is False  # nút xám
    st, r = goi(cong, ck, "POST", "/api/luat/hoan-tac")
    assert st == 409 and r["loi"].startswith("Bộ luật đã sửa sau lần Nhập"), r
    assert {p: p.read_bytes() for p in goc.rglob("*") if p.is_file()} == truoc  # không đổi 1 byte
    assert "Sửa tay sau khi nhập." in (goc / tep).read_text(encoding="utf-8")


def test_man_luat_nut_hoan_tac_lan_nhap_va_cau_xac_nhan(may, trinh_duyet):
    cong, ck, app = may
    assert tho(cong, ck, nen_bo(bo("G1") / "luat"))[0] == 200
    from tests.web.test_man_luat_dm import mo_man
    ctx, p = mo_man(may, trinh_duyet, "/")
    p.wait_for_selector("#lu-hoan")
    assert p.inner_text("#lu-hoan") == "Hoàn tác lần Nhập"
    assert p.eval_on_selector("#lu-hoan", "e => e.disabled") is False
    p.click("#lu-hoan")  # lần 1: chỉ đổi câu, chưa gọi
    assert p.inner_text("#lu-hoan") == "Bấm lần nữa: lùi cả bộ luật về trước lần Nhập zip"
    assert goi(cong, ck, "GET", "/api/luat")[1]["dang_dung"] is True  # chưa hoàn tác gì
    ctx.close()
