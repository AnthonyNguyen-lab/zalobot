"""Đợt 18: giao diện mới theo mẫu v2 (3 khối thẻ vai, thanh Lưu dính đáy). Chrome headless thật; uid GIẢ."""

import os
import urllib.request

from tests.web.test_api_dot2 import may  # noqa: F401 - fixture dùng chung
from tests.web.test_man_nhom_dot15 import mo_nhom
from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung
from tests.web.test_the_vai_dot17 import THE, chuan_bi


def lay(cong, ck, duong):
    r = urllib.request.Request(f"http://127.0.0.1:{cong}{duong}", headers={"Cookie": ck.split(";")[0]})
    with urllib.request.urlopen(r) as x:
        return x.status, x.headers.get("Content-Type"), x.read()


def test_19_6a_khong_con_font_dong_goi(may):  # noqa: F811
    """19-6: font Be Vietnam Pro đã bỏ khỏi gói: /fonts/... trả 404, style.css không còn @font-face."""
    cong, ck, app = may
    for k in ("Regular", "Medium", "SemiBold", "Bold"):
        try:
            lay(cong, ck, f"/fonts/BeVietnamPro-{k}.ttf")
            assert False, "font đã bỏ phải 404"
        except urllib.error.HTTPError as e:
            assert e.code == 404
    assert "@font-face" not in lay(cong, ck, "/style.css")[2].decode("utf-8")


def test_18_man_nhom_giao_dien_moi(may, trinh_duyet):  # noqa: F811
    cong, ck, app = may
    g = chuan_bi(app)
    (g / "the" / "G1.md").write_text(THE, encoding="utf-8")
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.click("#n1-ds button:has-text('Nhóm G1')")
    p.wait_for_selector("#tv-dt .tv-tv")
    p.wait_for_timeout(500)
    # giao diện dùng MỘT font hệ thống như Zalo web: thân trang, tiêu đề, ô chọn, nút phải cùng fontFamily
    # kiểm cả 2 nhánh (kính trên macOS / phẳng), vì html.kinh có selector mạnh hơn body
    co_kinh = p.evaluate("() => document.documentElement.classList.contains('kinh')")
    for bat in (co_kinh, not co_kinh):
        p.evaluate("b => document.documentElement.classList.toggle('kinh', b)", bat)
        ff = {sel: p.eval_on_selector(sel, "e => getComputedStyle(e).fontFamily")
              for sel in ("body", "#f-vai h3", "#tv-vai", "#f-vai button[type=submit]")}
        assert len(set(ff.values())) == 1, (bat, ff)  # cùng một font ở mọi chỗ
        assert "Be Vietnam Pro" not in ff["body"], (bat, ff["body"])  # không còn là font chính
    p.evaluate("b => document.documentElement.classList.toggle('kinh', b)", co_kinh)  # trả lại như ban đầu
    assert p.eval_on_selector("body", "e => getComputedStyle(e).fontSize") == "17px"
    assert [x.strip() for x in p.locator("#f-vai .khoi-dau h3").all_inner_texts()] == ["Bot là ai", "Nói với ai", "Làm gì, tránh gì"]
    assert p.locator("#f-vai table").count() == 0
    # mỗi thành viên một hàng có ô tròn chữ đầu; người chưa có vai tô vàng (thieu)
    assert p.locator("#tv-dt .tv-tv .tv-av").count() == 2 and p.locator("#tv-dt .tv-tv.thieu").count() >= 1
    n = p.locator("#tv-dt .tv-tv.thieu").count()
    p.select_option("#tv-dt .tv-tv.thieu >> nth=0 >> select", "D3")
    assert p.locator("#tv-dt .tv-tv.thieu").count() == n - 1  # chọn vai xong thì hết tô vàng
    # thanh Lưu dính đáy: cuộn xuống giữa form vẫn thấy nút Lưu thẻ trong khung nhìn
    p.evaluate("() => document.querySelector('#tv-dt').scrollIntoView({block:'center'})")
    p.select_option("#n6-model", "opus")
    assert p.locator("#f-vai button[type=submit]").is_visible()
    assert p.eval_on_selector("#f-vai .chan-luu", "e => getComputedStyle(e).position") == "sticky"
    # cửa sổ hẹp: nhãn nằm trên ô, không bị bóp
    p.set_viewport_size({"width": 700, "height": 900})
    p.wait_for_timeout(200)
    assert p.eval_on_selector("#f-vai .truong", "e => getComputedStyle(e).gridTemplateColumns").count(" ") == 0
    assert not p.evaluate("() => document.documentElement.scrollWidth > innerWidth + 2")
    if os.environ.get("CHUP18"):
        d = os.environ["CHUP18"]
        p.set_viewport_size({"width": 1300, "height": 1000}); p.wait_for_timeout(300)
        p.locator("#chitiet").screenshot(path=os.path.join(d, "that-nhom.png"))
        p.set_viewport_size({"width": 420, "height": 900}); p.wait_for_timeout(300)
        p.locator("#f-vai").screenshot(path=os.path.join(d, "that-nhom-hep.png"))
    assert not loi, loi
    ctx.close()


def test_18_thanh_trai_cu_xanh_zalo_va_man_luat_moi(may, trinh_duyet):  # noqa: F811
    from tests.web.test_man_luat_dm import dat_bo, mo_man
    dat_bo(may[2], nhan=True)
    ctx, p = mo_man(may, trinh_duyet, "/phan-vai/" + __import__("urllib.parse").parse.quote("the/lop/lop-a.md", safe=""))
    p.wait_for_selector(".lu-tep.on")
    p.wait_for_timeout(500)
    # thanh trái kiểu cũ: xanh Zalo, chỉ biểu tượng (không chữ), nút Trợ lý ở đầu cột
    assert p.locator(".sb-chu").count() == 0
    # thanh trái xanh Zalo: nhánh phẳng = xanh đặc, nhánh kính (macOS) = gradient xanh
    bg, anh = p.eval_on_selector("#sidebar", "e => [getComputedStyle(e).backgroundColor, getComputedStyle(e).backgroundImage]")
    if p.evaluate("() => document.documentElement.classList.contains('kinh')"):
        assert "0, 122, 255" in anh and "0, 98, 224" in anh, (bg, anh)
    else:
        assert bg == "rgb(0, 104, 255)" and anh == "none", (bg, anh)
    assert p.eval_on_selector("#sidebar", "e => e.getBoundingClientRect().width") == 64
    assert p.eval_on_selector(".sb-day", "e => e.firstElementChild.id") == "sb-chat"
    assert p.eval_on_selector(".sb-day", "e => [...e.children].filter(x => x.id == 'sb-nut-dung' || x.classList.contains('sb-gach')).map(x => x.tagName)") == ["HR", "BUTTON"]
    # nhãn trạng thái Luật là pill, chữ vẫn đủ
    assert p.locator("#lu-tt .pill").count() >= 3 and "Đang dùng" in p.inner_text("#lu-tt") and "0 lỗi" in p.inner_text("#lu-tt")
    assert p.eval_on_selector("#lu-tt .pill", "e => getComputedStyle(e).borderRadius") != "0px"
    if os.environ.get("CHUP18"):
        d = os.environ["CHUP18"]
        p.set_viewport_size({"width": 1300, "height": 900}); p.wait_for_timeout(300)
        p.screenshot(path=os.path.join(d, "that-luat.png"))
        p.set_viewport_size({"width": 390, "height": 800}); p.wait_for_timeout(400)
        p.screenshot(path=os.path.join(d, "that-dien-thoai.png"))
    # điện thoại: thanh trái xuống đáy màn hình
    p.set_viewport_size({"width": 390, "height": 800}); p.wait_for_timeout(300)
    h = p.eval_on_selector("#sidebar", "e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; }")
    assert h[0] > 600 and abs(h[1] - h[2]) < 2, h
    assert not p.evaluate("() => document.documentElement.scrollWidth > innerWidth + 2")
    ctx.close()


def test_18i_keo_do_rong_khung_chat(may, trinh_duyet):  # noqa: F811
    from tests.web.test_man_luat_dm import mo_man
    ctx, p = mo_man(may, trinh_duyet, "/")
    p.set_viewport_size({"width": 1400, "height": 800})
    p.evaluate("() => { const c = document.querySelector('#chat-agent'); c.hidden = false; document.body.classList.add('co-chat'); }")
    r0 = p.eval_on_selector("#chat-agent", "e => e.getBoundingClientRect().width")
    b = p.locator("#ca-keo").bounding_box()
    p.mouse.move(b["x"] + 4, b["y"] + 100); p.mouse.down(); p.mouse.move(b["x"] - 150, b["y"] + 100, steps=5); p.mouse.up()
    r1 = p.eval_on_selector("#chat-agent", "e => e.getBoundingClientRect().width")
    assert r1 > r0 + 100, (r0, r1)
    assert p.evaluate("() => localStorage.getItem('zb-chat-rong')") == str(int(r1)) or abs(float(p.evaluate("() => localStorage.getItem('zb-chat-rong')")) - r1) < 2
    ctx.close()


def test_19_0b_man_cai_dat_co_cong_tac_tro_ly_toan_quyen(may, trinh_duyet):  # noqa: F811
    """19-0: công tắc ở Cài đặt (mặc định bật, kèm giải thích), gạt thì lưu, ghi Lịch sử, tải lại vẫn đúng."""
    cong, ck, app = may
    ctx, p, loi = mo_nhom(may, trinh_duyet)
    p.goto(f"http://127.0.0.1:{cong}/#ketnoi")
    p.wait_for_selector("#k5-tq", state="attached")
    p.wait_for_function("() => document.querySelector('#k5-tt').textContent === 'Bật'")
    assert p.is_checked("#k5-tq") and "không hoàn tác được" in p.inner_text("#k5-khung") and "Tắt để trở lại quyền hẹp" in p.inner_text("#k5-khung")
    p.click("#k5-tq + i")
    p.wait_for_function("() => document.querySelector('#k5-luu').textContent.includes('Đã tắt')")
    assert app.tro_ly_toan_quyen() is False and not p.is_checked("#k5-tq")
    assert [x for x in app.agent.lich_su() if x["nguon"] == "tay" and "tắt" in x["mo_ta"]]
    p.reload()
    p.wait_for_function("() => document.querySelector('#k5-tt').textContent === 'Tắt'")
    assert not p.is_checked("#k5-tq") and not loi
    ctx.close()
