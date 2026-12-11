"""Đợt 15 trên Chrome THẬT: màn Nhóm cho người đọc (15-A) và khung xem trực tiếp theo nhóm (15-D1)."""

import threading

from tests.loi.test_dot14 import cho_bo
from tests.loi.test_dot15 import THE_V5
from tests.web.test_api_dot2 import NaoKhong, may  # noqa: F401 - fixture dùng chung
from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung
from zalobot.loi import nhom


def mo_nhom(may, trinh_duyet):  # noqa: F811
    cong, ck, app = may
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ctx = trinh_duyet.new_context(viewport={"width": 1300, "height": 1000})
    ctx.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ctx.new_page()
    loi = []
    p.on("pageerror", lambda e: loi.append(str(e)))
    p.goto(f"http://127.0.0.1:{cong}/#nhom")
    return ctx, p, loi


def dat(p, sel, v):
    p.eval_on_selector(sel, "(e, v) => { e.value = v; }", v)


def test_15_2_15_3_khoi_bot_dang_doc_gi_va_sau_o_cua_the_xss_va_khong_the(may, trinh_duyet):  # noqa: F811
    _, _, app = may
    g = cho_bo(app, nhan=True)
    (g / "tong" / "04-bang-doi-tuong.md").write_text("# Bảng đối tượng\n\n| Mã | Đối tượng | Được nhờ gì |\n|---|---|---|\n| D1 | Admin | tất cả |\n| D3 | Người nhà | việc nhà |\n", encoding="utf-8")
    (g / "the" / "mau-v5.md").write_text(THE_V5.replace("Bạn <b>NV</b>", 'Bạn <img src=x onerror="window.dinh=1"> <b>NV</b>'), encoding="utf-8")
    nhom.dat(app.db, "G1", nghe=True, ten="Gia đình")
    nhom.dat(app.db, "G2", nghe=True, ten="Lớp B")
    assert app.dat_nhom("G1", {"the": "the/mau-v5.md"})[0] == 200
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Gia đình')")
    p.wait_for_function("() => document.querySelector('#n9-tt').textContent.includes('Thẻ 11111')")
    assert p.locator("#n9-doc").get_attribute("open") is not None  # mở sẵn
    assert "Thẻ đang dùng: Thẻ 11111 · Mẫu" in p.inner_text("#n9-tt") and "mã kiểm" in p.inner_text("#n9-tt") and "ghép lúc" in p.inner_text("#n9-tt")
    # 17-2: khối "Vai của bot" cũ (r-*) và ô vai cũ đã bỏ; thẻ sửa trên màn luôn theo tên tệp the/<thread>.md
    assert p.locator("#r-vai, #r-nl, #r-dt, #r-qt, #r-nl2, #r-vaicu, #vai-xem").count() == 0
    p.wait_for_function("() => document.querySelector('#tv-vai').options.length > 0")
    assert p.locator("#n9-doc img").count() == 0
    p.click("#n9-toan")  # toàn văn đã định dạng, không thực thi gì
    p.wait_for_selector("#n9-van h1, #n9-van p, #n9-van li", state="attached")
    assert p.locator("#n9-van").is_visible() and p.locator("#n9-van img, #n9-van script").count() == 0
    assert '<img src=x onerror="window.dinh=1">' in p.inner_text("#n9-van")
    p.wait_for_timeout(300)
    assert p.evaluate("() => window.dinh") is None
    # nhóm không thẻ: vẫn có bản đọc chung
    p.click("#n1-ds button:has-text('Lớp B')")
    p.wait_for_function("() => document.querySelector('#n9-tt').textContent.includes('Không thẻ, dùng luật chung')")
    assert not p.locator("#n9-van").is_visible()
    assert not loi, loi
    ctx.close()


class PhienGia:
    def __init__(self, chu):
        self.buf, self.cho, self.dong_roi = chu.encode(), threading.Condition(), False

    def song(self):
        return not self.dong_roi

    def doc(self, tu=0, giay=15):
        with self.cho:
            if not self.dong_roi and tu >= len(self.buf):
                self.cho.wait(1)
            return self.buf[tu:], len(self.buf), self.dong_roi

    def ghi(self, d):
        return True

    def co(self, cot, hang):
        pass

    def dong(self, cho=5):
        with self.cho:
            self.dong_roi = True
            self.cho.notify_all()
        return True


def test_15_8_doi_nhom_thi_khung_xem_truc_tiep_roi_phien_cu_va_nut_dung_theo_nhom(may, trinh_duyet):  # noqa: F811
    _, _, app = may

    class Nao(NaoKhong):
        def mo_phien(self, lo, khi_thoat=None, cot=120, hang=32):
            return PhienGia("PHIEN-CUA-NHOM-A\r\n")

    app.may.nao = Nao()
    app.may.cl.mo(0, None, "100", nhom.bang_gom(app.db))
    nhom.dat(app.db, "G1", nghe=True, ten="Nhóm A")
    nhom.dat(app.db, "G2", nghe=True, ten="Nhóm B")
    app.db.kv_dat("session_G1", "S1")
    app.db.kv_dat("session_G2", "S2")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm A')")
    p.wait_for_selector("#n7-mo", state="visible")
    p.click("#n7-mo")
    p.wait_for_selector("#n7-man .xterm", state="attached")
    p.wait_for_function("() => document.querySelector('#n7-man').textContent.includes('PHIEN-CUA-NHOM-A')")
    assert p.locator("#n7-dong").is_visible() and not p.locator("#n7-mo").is_visible()
    p.click("#n1-ds button:has-text('Nhóm B')")  # đổi nhóm: khung không còn hiện phiên của nhóm A
    p.wait_for_function("() => document.querySelector('#n7-man').hidden")
    assert p.locator("#n7-man .xterm").count() == 0 and not p.locator("#n7-dong").is_visible() and p.locator("#n7-mo").is_visible()
    p.click("#n1-ds button:has-text('Nhóm A')")  # quay lại: gắn đúng phiên của nhóm A, nút Đóng hiện
    p.wait_for_function("() => document.querySelector('#n7-man').textContent.includes('PHIEN-CUA-NHOM-A')")
    assert p.locator("#n7-dong").is_visible() and not p.locator("#n7-mo").is_visible()
    p.click("#n7-dong")
    p.wait_for_function("() => document.querySelector('#n7-man').hidden")
    assert not loi, loi
    ctx.close()


def test_15_6_nut_mo_thu_muc_nhom_va_chi_dan_tai_lieu(may, trinh_duyet, monkeypatch):  # noqa: F811
    from zalobot.nen import chung

    _, _, app = may
    mo = []
    monkeypatch.setattr(chung, "mo_thu_muc", lambda p: mo.append(p))
    nhom.dat(app.db, "G1", nghe=True, ten="Nhóm A")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm A')")
    p.wait_for_selector("#n10-mo", state="visible")
    assert "tai-lieu/" not in p.inner_text("#n10-tm")  # 18: bỏ dòng giải thích, đường dẫn cùng một dòng với tiêu đề
    assert p.inner_text("#n10-ten").startswith("Thư mục: nhom/nhom-a-1")
    p.click("#n10-mo")
    for _ in range(50):
        if mo:
            break
        p.wait_for_timeout(100)
    assert [x.name for x in mo] == [app.may.duong_nhom("G1").name] and (mo[0] / "tai-lieu").is_dir()
    assert not loi, loi
    ctx.close()


def test_15_8_bam_xem_o_nhom_a_roi_doi_sang_b_khi_api_dang_cham_khong_dua_phien(may, trinh_duyet):  # noqa: F811
    import time

    _, _, app = may

    class Nao(NaoKhong):
        def mo_phien(self, lo, khi_thoat=None, cot=120, hang=32):
            time.sleep(1.5)  # API mở phiên chậm: admin kịp đổi nhóm
            return PhienGia("PHIEN-CUA-NHOM-A\r\n")

    app.may.nao = Nao()
    app.may.cl.mo(0, None, "100", nhom.bang_gom(app.db))
    nhom.dat(app.db, "G1", nghe=True, ten="Nhóm A")
    nhom.dat(app.db, "G2", nghe=True, ten="Nhóm B")
    app.db.kv_dat("session_G1", "S1")
    app.db.kv_dat("session_G2", "S2")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm A')")
    p.wait_for_selector("#n7-mo", state="visible")
    p.click("#n7-mo")
    p.click("#n1-ds button:has-text('Nhóm B')")  # đổi nhóm khi request còn chạy
    p.wait_for_function("() => localStorage.getItem('tin-cay:G1') === '1'", timeout=10000)  # kết quả về: tin cậy ghi cho nhóm A
    p.wait_for_timeout(800)
    assert p.evaluate("() => localStorage.getItem('tin-cay:G2')") is None  # không ghi nhầm nhóm B
    assert p.locator("#n7-man .xterm").count() == 0 and "PHIEN-CUA-NHOM-A" not in p.inner_text("#n7-man")  # khung ở B không gắn phiên A
    assert p.locator("#n7-mo").is_visible() and not p.locator("#n7-dong").is_visible()
    p.click("#n1-ds button:has-text('Nhóm A')")  # quay lại A: phiên A đã mở, gắn đúng
    p.wait_for_function("() => document.querySelector('#n7-man').textContent.includes('PHIEN-CUA-NHOM-A')")
    assert p.locator("#n7-dong").is_visible()
    assert not loi, loi
    ctx.close()


def test_16_7_xem_toan_van_luon_moi_va_khoi_bot_doc_gi_tu_tai_lai_khong_can_f5(may, trinh_duyet):  # noqa: F811
    _, _, app = may
    g = cho_bo(app)
    nhom.dat(app.db, "G1", nghe=True, ten="Gia đình")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Gia đình')")
    p.wait_for_function("() => document.querySelector('#n9-tt').textContent.includes('mã kiểm')")
    ma = p.inner_text("#n9-tt").split("mã kiểm ")[1][:8]
    p.click("#n9-toan")
    p.wait_for_selector("#n9-van:not([hidden])")
    assert "Tài liệu của nhóm" not in p.inner_text("#n9-van")
    p.click("#n9-toan")  # ẩn
    (app.may.chuan_bi_thu_muc("G1") / "tai-lieu" / "bang-gia.txt").write_text("giá", encoding="utf-8")
    p.click("#n9-toan")  # không F5: bấm là hỏi lại bản đọc
    p.wait_for_function("() => document.querySelector('#n9-van').textContent.includes('Tài liệu của nhóm')")
    # đổi thẻ nằm ngoài trang: tự làm mới màn Nhóm (5 giây) cũng vẽ lại mã kiểm
    (g / "tong" / "01-luat-cung.md").write_text((g / "tong" / "01-luat-cung.md").read_text(encoding="utf-8") + "\n- C9 · Điều thêm.\n", encoding="utf-8")
    p.wait_for_function("(m) => { const t = document.querySelector('#n9-tt').textContent; return t.includes('mã kiểm ') && !t.includes(m); }", arg=ma, timeout=15000)
    assert not loi, loi
    ctx.close()


def test_16_7_bam_xem_toan_van_o_nhom_a_roi_doi_sang_b_khi_api_cham_khong_hien_van_ban_nhom_a(may, trinh_duyet):  # noqa: F811
    from tests.loi.test_dot14 import THE_MAU

    _, _, app = may
    g = cho_bo(app)
    (g / "the" / "G1.md").write_text(THE_MAU.replace("tên vai lấy từ bảng vai.", "VAI-RIENG-NHOM-MOT"), encoding="utf-8")
    nhom.dat(app.db, "G1", nghe=True, ten="Nhóm A")
    nhom.dat(app.db, "G2", nghe=True, ten="Nhóm B")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm A')")
    p.wait_for_function("() => document.querySelector('#n9-tt').textContent.includes('mã kiểm')")
    giu = []
    p.route("**/api/luat/ban-doc*", lambda r: giu.append(r) if "thread=G1" in r.request.url else r.continue_())  # API chậm: giữ yêu cầu nhóm A
    p.click("#n9-toan")
    for _ in range(50):
        if giu:
            break
        p.wait_for_timeout(100)
    assert giu
    p.click("#n1-ds button:has-text('Nhóm B')")  # đổi nhóm khi yêu cầu còn treo
    p.wait_for_function("() => document.querySelector('#n10-ten').textContent.includes('nhom-b')")
    for r in giu:
        r.continue_()
    p.wait_for_timeout(1000)
    assert p.locator("#n9-van").is_hidden() and "VAI-RIENG-NHOM-MOT" not in p.inner_text("#n9-doc")  # không vẽ bản đọc nhóm A dưới nhóm B
    assert not loi, loi
    ctx.close()
