"""Đợt 17-2: màn Nhóm "Thẻ vai của bot" sửa thẻ ngay trên màn (Chrome headless thật + HTTP thật).

17-2a: từng ý giao diện; 17-2b: sửa mọi ô -> đúng mục, mục khác giữ từng byte, mã kiểm đổi, phiên giữ, Lịch sử, Hoàn tác về như cũ;
17-2c: textContent (không chạy chữ người dùng), uid che, API ghi thẻ cần cookie + Origin, đường lạ 4xx; 17-2d: không còn chữ "não"."""

import json
from pathlib import Path

from tests.loi.test_dot14 import cho_bo
from tests.web.test_api_dot2 import goi, may  # noqa: F401 - fixture dùng chung
from tests.web.test_man_nhom_dot15 import mo_nhom
from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung
from zalobot.loi import luat, nhom, the_vai

GOC_REPO = Path(__file__).resolve().parents[2]
UID_A, UID_B = "9" * 19, "8" * 19   # so gia dung bieu thuc: khong de chuoi 15+ chu so lien (phat_hanh bat)
def _che(u):
    """Chuoi che uid o man: 2 ky tu dau … 3 ky tu cuoi (dung kieu man dang hien)."""
    return u[:2] + "\u2026" + u[-3:]
CHE_A, CHE_B = _che(UID_A), _che(UID_B)
XSS = "<img src=x onerror=alert(1)>"
THE = """# Thẻ · Nhóm G1

## 1. Nhóm nào
- Nhóm thử · thư mục riêng

## 2. Vai
- **Vai:** Tên vai
- **Năng lực · kỹ năng:** 01-giao-tiep, GT Giao tiếp GT2
- **Đối tượng:** D1 (admin)

## 3. Chạy quy trình
- Gửi bản tin tuần 08:00 thứ hai · QL · trước 21/11.

## 4. Ngoại lệ riêng
- Chỉ đáp khi được gọi tên · QL · 21/11.
"""
BANG_VAI = "# Bảng vai\n\n| Vai | Phục vụ ai | Năng lực |\n|---|---|---|\n| Tên vai | Ai | Giao tiếp |\n| Trợ lý | Nhóm | Giao tiếp |\n"
BANG_DT = "# Bảng đối tượng\n\n| Mã | Đối tượng | Được nhờ gì |\n|---|---|---|\n| D1 | Admin | tất cả |\n| D3 | Khách | hỏi đáp |\n"


def chuan_bi(app, co_the=True):
    g = cho_bo(app)
    (g / "tong" / "03-bang-vai.md").write_text(BANG_VAI, encoding="utf-8")
    (g / "tong" / "04-bang-doi-tuong.md").write_text(BANG_DT, encoding="utf-8")
    co_the and (g / "the" / "G1.md").write_bytes(THE.encode("utf-8"))
    nhom.dat(app.db, "G1", nghe=True, ten="Nhóm G1")
    app.ho_so_nhom = lambda th: json.dumps([{"id": UID_A, "displayName": "Chị " + XSS, "zaloName": "", "avatar": ""},
                                            {"id": UID_B, "displayName": "Anh Bình", "zaloName": "", "avatar": ""}])
    app.db.kv_dat("session_G1", "PHIEN-G1")
    return g


def muc(chu, ten):
    L = chu.splitlines(keepends=True)
    m = the_vai._muc(L, ten)
    return "".join(L[m[0]:m[2]])


def test_17_2b_sua_moi_o_dung_muc_ma_doi_phien_giu_lich_su_hoan_tac_tung_byte(may):  # noqa: F811
    cong, ck, app = may
    g = chuan_bi(app)
    goc = (g / "the" / "G1.md").read_bytes()
    ma0 = app.luat_ban_doc("G1")[1]["ma"]
    st, x = goi(cong, ck, "GET", "/api/the-vai?thread=G1")
    assert st == 200 and x["duong"] == "the/G1.md" and x["the"]["vai"] == "Tên vai"
    assert x["the"]["ky_nang"] == ["GT2"] and x["the"]["nang_luc"] == ["nang-luc/01-giao-tiep.md"]
    assert UID_A not in json.dumps(x, ensure_ascii=False) and [t["che"] for t in x["thanh_vien"]] == [CHE_A, CHE_B]
    ka, kb = (t["k"] for t in x["thanh_vien"])
    # chỉ đổi vai: mục khác giữ nguyên từng byte, chỉ dòng Vai đổi
    st, r = goi(cong, ck, "POST", "/api/the-vai", {"thread": "G1", "ma_cu": x["ma"], "vai": "Trợ lý", "nang_luc": x["the"]["nang_luc"],
                                                   "ky_nang": ["GT2"], "doi_tuong": {}, "ngoai_le": x["the"]["ngoai_le"],
                                                   "chay_quy_trinh": x["the"]["chay_quy_trinh"], "model": ""})
    assert st == 200 and r["doi_the"], r
    moi = (g / "the" / "G1.md").read_text(encoding="utf-8")
    assert moi == THE.replace("- **Vai:** Tên vai", "- **Vai:** Trợ lý")
    # đổi mọi ô một lượt
    x = goi(cong, ck, "GET", "/api/the-vai?thread=G1")[1]
    st, r = goi(cong, ck, "POST", "/api/the-vai", {"thread": "G1", "ma_cu": x["ma"], "vai": "Tên vai", "nang_luc": [], "ky_nang": ["CD1", "GT2"],
                                                   "doi_tuong": {ka: "D3", kb: "D1"}, "ngoai_le": x["the"]["ngoai_le"] + ["Thêm tay " + XSS],
                                                   "chay_quy_trinh": "- Quy trình mới · QL · 10/12.", "model": "haiku"})
    assert st == 200, r
    chu = (g / "the" / "G1.md").read_text(encoding="utf-8")
    assert muc(chu, "Nhóm nào") == muc(THE, "Nhóm nào") and chu.startswith(THE.split("## 2.")[0])
    assert "- **Kỹ năng:** CD1 · " in chu and "GT2 · " in chu and "Năng lực · kỹ năng" not in chu
    assert f"D3 · Khách · Chị {XSS} (uid {UID_A})" in chu and f"D1 · Admin · Anh Bình (uid {UID_B})" in chu
    assert "- Quy trình mới · QL · 10/12." in muc(chu, "Chạy quy trình")
    dong_tay = [d for d in muc(chu, "Ngoại lệ riêng").splitlines() if "Thêm tay" in d][0]
    assert luat.DUOI_NGOAI_LE.search(dong_tay) and "· admin ·" in dong_tay  # admin thêm tay: máy tự thêm · admin · dd/mm
    assert nhom.lay(app.db, "G1")["model"] == "haiku"
    ma1 = app.luat_ban_doc("G1")[1]["ma"]
    assert ma1 != ma0 and app.db.kv_lay("session_G1") == "PHIEN-G1"  # mã kiểm đổi, phiên GIỮ
    ls = [t for t in app.agent.lich_su() if t["mo_ta"].endswith("the/G1.md")]
    assert len(ls) == 2 and all(t["nguon"] == "tay" for t in ls)
    for t in ls:  # Hoàn tác từ mới tới cũ: về đúng từng byte
        assert app.agent.hoan_tac(t["id"])[0] == 200
    assert (g / "the" / "G1.md").read_bytes() == goc
    assert app.db.kv_lay("session_G1") == "PHIEN-G1"
    # 409 khi tệp đổi từ lúc mở; không có bộ luật thì 409
    st, _ = goi(cong, ck, "POST", "/api/the-vai", {"thread": "G1", "ma_cu": "sai", "vai": "Trợ lý", "nang_luc": [], "ky_nang": [], "doi_tuong": {},
                                                   "ngoai_le": [], "model": ""})
    assert st == 409


def test_17_2b_noi_chua_co_the_luu_tao_tu_khuon_va_don_o_vai_cu(may):  # noqa: F811
    cong, ck, app = may
    g = chuan_bi(app, co_the=False)
    nhom.dat(app.db, "G1", vai="Vai cũ: trả lời ngắn")
    x = goi(cong, ck, "GET", "/api/the-vai?thread=G1")[1]
    assert x["co_tep"] is False and x["ma"] == "" and x["vai_cu"] is True
    st, r = goi(cong, ck, "POST", "/api/the-vai", {"thread": "G1", "ma_cu": "", "vai": "Trợ lý", "nang_luc": [], "ky_nang": [], "doi_tuong": {},
                                                   "ngoai_le": [], "model": ""})
    assert st == 200, r
    chu = (g / "the" / "G1.md").read_text(encoding="utf-8")
    assert "Vai cũ: trả lời ngắn" in muc(chu, "Vai") and "- **Vai:** Trợ lý" in chu and all(f"## {i}." in chu for i in range(1, 5))
    assert nhom.lay(app.db, "G1")["vai"] == "Vai cũ: trả lời ngắn"  # khoá cũ vẫn đọc được, không vỡ dữ liệu
    assert not luat.soat_the(g, "the/G1.md", luat.cau_hinh(app.thu_muc))


def test_17_2c_api_the_vai_can_cookie_origin_va_chan_chu_la(may):  # noqa: F811
    cong, ck, app = may
    chuan_bi(app)
    than = {"thread": "G1", "ma_cu": "", "vai": "Trợ lý", "nang_luc": [], "ky_nang": [], "doi_tuong": {}, "ngoai_le": [], "model": ""}
    assert goi(cong, "", "POST", "/api/the-vai", than)[0] == 401
    assert goi(cong, ck, "POST", "/api/the-vai", than, origin=False)[0] == 403
    assert goi(cong, "", "GET", "/api/the-vai?thread=G1")[0] == 401
    for sai in ({"thread": "../../a"}, {"thread": "G1/../../x"}, {"vai": "Vai không có trong bảng"}, {"nang_luc": ["../../a.db"]},
                {"ky_nang": ["ZZ9"]}, {"doi_tuong": {"khoa-la": "D1"}}, {"ngoai_le": ["dòng\nhai"]}, {"model": "gpt"}):
        assert 400 <= goi(cong, ck, "POST", "/api/the-vai", {**than, **sai})[0] < 500, sai
    assert goi(cong, ck, "GET", "/api/the-vai?thread=..%2F..%2Fa")[0] == 404
    assert not (app.thu_muc / "a").exists() and not (app.thu_muc / "luat" / "a").exists()


def test_17_2a_man_the_vai_tung_y_va_xss_uid_che(may, trinh_duyet):  # noqa: F811
    cong, ck, app = may
    g = chuan_bi(app)
    (g / "the" / "G1.md").write_text(THE.replace("Chỉ đáp khi", XSS + " Chỉ đáp khi"), encoding="utf-8")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm G1')")
    p.wait_for_function("() => document.querySelector('#tv-vai-ds').innerText.includes('Tên vai')")
    html = p.content()
    assert "Thẻ vai của bot" in p.inner_text("#f-vai h3") and "Vai của bot" != p.inner_text("#f-vai h3")  # ý 10
    assert "Nhóm nào" not in p.inner_text("#f-vai")  # ý 9
    assert p.locator("#n8-the, #th-tom, #n8-hang").count() == 0  # ý 3: bỏ ô chọn Thẻ + dòng tóm tắt
    assert p.locator("#n4-vai, #r-vaicu").count() == 0  # câu 3a: bỏ ô vai cũ
    assert p.locator("#n11-bao").count() == 0  # ý 13
    assert p.eval_on_selector_all("#tv-vai option", "o => o.map(x => x.textContent)") == ["+ Thêm vai…", "Tên vai", "Trợ lý"]  # ý 8: chỉ tên
    assert p.locator("#tv-nl .tv-chip").all_inner_texts()[0].startswith("Giao tiếp") and "01-giao-tiep" not in p.inner_text("#tv-nl")  # 18: chỉ tên
    assert p.locator("#tv-kn .tv-chip a").all_inner_texts() == ["GT2 · Giao tiếp hai"] or p.locator("#tv-kn .tv-chip a").count() == 1
    assert p.locator("#tv-kn .tv-chip a").first.get_attribute("href").startswith("#luat/ky-nang")  # kỹ năng vẫn là link sang màn Luật
    assert p.eval_on_selector_all("#n6-model option", "o => o.map(x => x.value)") == ["", "sonnet", "opus", "haiku"]  # ý 4
    assert p.inner_text("#n6-model option[value='']") == "Mặc định (theo cài đặt)"
    assert p.eval_on_selector("#n10-ten .duong-tm", "e => getComputedStyle(e).fontWeight") in ("700", "bold")  # ý 12
    assert p.locator("#tv-dt .tv-tv").count() == 2 and CHE_A in p.inner_text("#tv-dt")  # ý 6: mỗi thành viên một dòng, uid che
    assert UID_A not in html and UID_B not in html
    assert p.locator("#f-vai img, #tv-dt img").count() == 0 and XSS in p.locator(".tv-ng-o").first.input_value()  # ý 5 + XSS
    assert p.locator("#tv-dt-ai").is_visible() and p.locator("#tv-ng-ai").is_visible()
    # sửa trên màn: chọn vai, thêm kỹ năng, đối tượng, xoá + thêm ngoại lệ, model; Lưu
    p.select_option("#tv-vai", "Trợ lý")
    p.select_option("#tv-kn-them", "CD1")
    p.locator("#tv-dt .tv-tv select").nth(0).select_option("D3")
    p.fill("#tv-ng-moi", "Thêm trên màn " + XSS)
    p.click("#tv-ng-them")
    p.select_option("#n6-model", "opus")
    assert "Chưa lưu" in p.inner_text("#f-vai .luu .tt-luu")
    p.click("#f-vai button[type=submit]")
    p.wait_for_function("() => document.querySelector('#vai-tt').textContent.includes('Đã lưu')")
    chu = (g / "the" / "G1.md").read_text(encoding="utf-8")
    assert "- **Vai:** Tên vai, Trợ lý" in chu and "CD1 · " in chu and f"D3 · Khách · Chị {XSS} (uid {UID_A})" in chu
    assert [d for d in chu.splitlines() if "Thêm trên màn" in d][0].count("· admin ·") == 1
    assert nhom.lay(app.db, "G1")["model"] == "opus" and app.db.kv_lay("session_G1") == "PHIEN-G1"
    p.wait_for_timeout(300)
    assert p.evaluate("() => window.alert.called") is None and not loi, loi
    ctx.close()


def test_17_2a_nho_agent_chi_dien_san_chua_ghi_tep(may, trinh_duyet):  # noqa: F811
    cong, ck, app = may
    g = chuan_bi(app)
    goc = (g / "the" / "G1.md").read_bytes()
    gui = []

    def gui_gia(b):
        gui.append(b["chu"])
        app.agent._them_tin("admin", b["chu"])
        app.agent._them_tin("agent", 'Đây ạ:\n```json\n{"1": "D1", "2": "D3"}\n```' if "đối tượng" in b["chu"] else
                            '```json\n["Nhắc lịch thứ hai · agent · 10/12"]\n```')
        return 200, {"ok": True}

    app.agent.gui = gui_gia
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm G1')")
    p.wait_for_selector("#tv-dt .tv-tv")
    p.click("#tv-dt-ai")
    p.wait_for_function("() => document.querySelector('#tv-ai-tt').textContent.includes('điền sẵn')")
    assert p.eval_on_selector_all("#tv-dt select", "s => s.map(x => x.value)") == ["D1", "D3"]
    p.click("#tv-ng-ai")
    p.wait_for_function("() => [...document.querySelectorAll('.tv-ng-o')].some(o => o.value.includes('Nhắc lịch'))")
    assert UID_A not in gui[0] and "D3 · Khách" in gui[0]  # lời nhờ agent không mang uid
    assert (g / "the" / "G1.md").read_bytes() == goc  # chưa bấm Lưu: tệp chưa đổi
    assert not loi, loi
    ctx.close()


def test_17_2d_khong_con_chu_nao():
    for f in ("zalobot/web/index.html", "zalobot/web/app.js", "README.md", "CAI-DAT.md"):
        assert "não" not in (GOC_REPO / f).read_text(encoding="utf-8").lower(), f


def test_17_2_y14_lo_tin_thu_may_co_nhan_thu_o_nhat_ky(may, trinh_duyet):  # noqa: F811
    cong, ck, app = may
    nhom.dat(app.db, "G1", nghe=True, ten="Nhóm G1")
    gio = app.dong_ho()
    thu = app.db.them_lo("G1", ["thu-3"], gio, gio, [], {}, "")
    that = app.db.them_lo("G1", ["mG1"], gio, gio, [], {}, "")
    for i in (thu, that):
        app.db.xong_lo(i, "tra_loi", gio, 1.0, [])
    st, d = goi(cong, ck, "GET", "/api/nhat-ky?loc=tat_ca&ngay=1")
    assert st == 200 and {l["id"]: l["thu"] for l in d["lo"]} == {thu: True, that: False}
    assert the_vai.la_tin_thu("x", "thu-may") and not the_vai.la_tin_thu("thu-x")
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ctx = trinh_duyet.new_context()
    ctx.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ctx.new_page()
    p.goto(f"http://127.0.0.1:{cong}/#nhatky")
    p.select_option("#l2-loc", "tat_ca")
    p.wait_for_function("() => document.querySelectorAll('#l2-ds .dong').length === 2")
    assert p.locator("#l2-ds .nhan-thu").all_inner_texts() == ["thử"]
    ctx.close()


def test_18f_nhieu_vai_mot_the(may):  # noqa: F811
    cong, ck, app = may
    g = chuan_bi(app)
    x = goi(cong, ck, "GET", "/api/the-vai?thread=G1")[1]
    base = {"thread": "G1", "ma_cu": x["ma"], "nang_luc": x["the"]["nang_luc"], "ky_nang": x["the"]["ky_nang"], "doi_tuong": {}, "ngoai_le": [], "model": ""}
    st, r = goi(cong, ck, "POST", "/api/the-vai", {**base, "vai": ["Tên vai", "Trợ lý"]})
    assert st == 200, r
    y = goi(cong, ck, "GET", "/api/the-vai?thread=G1")[1]
    assert y["the"]["vai"] == "Tên vai, Trợ lý"
    # ghep: bản đọc phải lấy ĐỦ dòng bảng vai của cả 2 vai, và không kéo vai không khai
    (g / "tong" / "03-bang-vai.md").write_text(BANG_VAI + "| Kế toán | Sổ sách | Giao tiếp |\n", encoding="utf-8")
    chu = luat.ghep(g, "the/G1.md")[0]
    muc = chu.split("# Vai")[1].split("\n\n")[0]
    assert "| Tên vai |" in muc and "| Trợ lý |" in muc, muc      # đủ cả 2 dòng vai
    assert "| Kế toán |" not in muc, muc                          # vai không khai thì không lấy
    # từ chối: MỘT vai lạ trong danh sách là cả yêu cầu 400, không ghi được gì
    truoc = (g / "the" / "G1.md").read_bytes()
    st, _ = goi(cong, ck, "POST", "/api/the-vai", {**base, "ma_cu": y["ma"], "vai": ["Tên vai", "Vai bịa"]})
    assert st == 400 and (g / "the" / "G1.md").read_bytes() == truoc
    # ô vai chưa chọn (chuỗi rỗng) thì bỏ đi, không ghi ra "Tên vai, " (phẩy thừa)
    st, r = goi(cong, ck, "POST", "/api/the-vai", {**base, "ma_cu": y["ma"], "vai": ["Tên vai", "", "Trợ lý"]})
    assert st == 200, r
    dong = [d for d in (g / "the" / "G1.md").read_text(encoding="utf-8").splitlines() if d.startswith("- **Vai:**")][0]
    assert dong == "- **Vai:** Tên vai, Trợ lý", dong


def test_nk83_ten_vai_co_dau_phay_khong_chon_duoc_va_ghi_bi_tra_400(may):  # noqa: F811
    """NK-83: thẻ ghi nhiều vai trên MỘT dòng "- **Vai:** A, B" tách theo ", "; tên vai trong bảng có dấu phẩy thì bị tách sai."""
    cong, ck, app = may
    g = chuan_bi(app)
    (g / "tong" / "03-bang-vai.md").write_text(BANG_VAI + "| Bàn, hàng | Khách | Giao tiếp |\n", encoding="utf-8")
    # (a) chọn(): bỏ tên có dấu phẩy, các tên khác còn nguyên
    ds = the_vai.chon(g)["vai"]
    assert "Bàn, hàng" not in ds and [x for x in ds if "," not in x] == ds
    assert "Tên vai" in ds and "Trợ lý" in ds and "Bàn, hàng" not in ds
    # (b) ghi vai có dấu phẩy: 400, tệp thẻ không đổi một byte
    x = goi(cong, ck, "GET", "/api/the-vai?thread=G1")[1]
    truoc = (g / "the" / "G1.md").read_bytes()
    st, r = goi(cong, ck, "POST", "/api/the-vai", {"thread": "G1", "ma_cu": x["ma"], "vai": ["Bàn, hàng"], "nang_luc": [],
                                                   "ky_nang": [], "doi_tuong": {}, "ngoai_le": [], "model": ""})
    assert st == 400 and r["loi"] == "tên vai không được có dấu phẩy", (st, r)
    assert (g / "the" / "G1.md").read_bytes() == truoc


def test_0103_thanh_vien_bo_nick_bot_giu_tin_thu():  # (không cần fixture may)
    """NK-0103: thanh_vien bỏ uid nick bot khỏi danh sách chọn vai, GIỮ uid "thu-may" (tin thử máy); bot_uid rỗng/None thì không lọc."""
    import types
    BOT = "7" * 19
    ds = [{"id": BOT, "displayName": "Nick bot"}, {"id": "thu-may", "displayName": "Tin thử"}, {"id": UID_A, "displayName": "Chị A"}]

    app = types.SimpleNamespace(bot_uid=BOT, ho_so_nhom=lambda th: json.dumps(ds))
    ra, map_ = the_vai.thanh_vien(app, "G1")
    assert BOT not in map_.values() and "Nick bot" not in [t["ten"] for t in ra]
    assert "thu-may" in map_.values() and UID_A in map_.values() and len(ra) == 2

    for trong in (None, ""):  # chưa đăng nhập: không lọc gì
        app = types.SimpleNamespace(bot_uid=trong, ho_so_nhom=lambda th: json.dumps(ds))
        ra, map_ = the_vai.thanh_vien(app, "G1")
        assert len(ra) == 3 and set(map_.values()) == {BOT, "thu-may", UID_A}
