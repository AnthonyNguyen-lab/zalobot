"""Đợt 14 (14-3, 14-4, 14-5, 14-11) trên Chrome THẬT: màn Luật theo danh mục, định dạng an toàn, #luat/..., Mục lục, nhãn máy chặn."""

import shutil
import urllib.parse

import pytest

from tests.loi.test_dot14 import bo_gia
from tests.web.test_api_dot2 import may  # noqa: F401 - fixture dùng chung
from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung

XAU = ('<script>window.dinh=1</script>\n<img src=x onerror="window.dinh=2">\n[bấm](javascript:window.dinh=3)\n![a](http://127.0.0.1:1/y.png)\n'
       '# <i onclick="window.dinh=4">tiêu đề</i>\n| Cột <b>1</b> | Cột 2 |\n|---|---|\n| <img src=y onerror="window.dinh=5"> | **đậm** và `mã` |\n'
       '- gạch **một** <u>x</u>\n')


def mo_man(may, trinh_duyet, duoi="", rong=1200):  # noqa: F811
    cong, ck, app = may
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ctx = trinh_duyet.new_context(viewport={"width": rong, "height": 900})
    ctx.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ctx.new_page()
    p.goto(f"http://127.0.0.1:{cong}/#luat{duoi}")
    p.wait_for_selector("#lu-dm .lu-dmt", state="attached")
    return ctx, p


def dat(p, sel, v):
    p.eval_on_selector(sel, "(e, v) => { e.value = v; }", v)


def dat_bo(app, nhan=True):
    shutil.rmtree(app.thu_muc / "luat", ignore_errors=True)
    shutil.copytree(bo_gia(nhan=nhan) / "luat", app.thu_muc / "luat")
    return app.thu_muc / "luat"


def test_14_2_man_luat_co_7_danh_muc_va_dem_muc(may, trinh_duyet):  # noqa: F811
    dat_bo(may[2])
    ctx, p = mo_man(may, trinh_duyet)
    ten = p.locator("#lu-dm .lu-dmt b").all_inner_texts()
    assert [t[2:] for t in ten] == ["Luật tổng", "Luật cứng", "Luật mềm", "Năng lực", "Kỹ năng", "Phân vai", "Khác"], ten
    assert "7 mục" in p.locator("#lu-dm .lu-dmt small").first.inner_text() and "mục ·" in p.locator("#lu-dm .lu-dmt small").nth(4).inner_text()
    assert "Đang dùng" in p.inner_text("#lu-tt") and "0 lỗi" in p.inner_text("#lu-tt")
    ctx.close()


def test_14_3_noi_dung_dinh_dang_va_khong_thuc_thi_gi(may, trinh_duyet):  # noqa: F811
    g = dat_bo(may[2])
    (g / "bai-rieng" / "xau.md").write_text(XAU, encoding="utf-8")
    (g / "tong" / "02-luat-mem.md").write_text("# 2. Luật mềm\n\n- **Giữ chỗ:** <script>window.dinh=6</script> <img src=z onerror=\"window.dinh=7\">\n", encoding="utf-8")
    ctx, p = mo_man(may, trinh_duyet, "/khac/" + urllib.parse.quote("bai-rieng/xau.md", safe=""))
    p.wait_for_selector("#lu-nd h1")
    nd = p.locator("#lu-nd")
    assert nd.locator("h1").inner_text() == '<i onclick="window.dinh=4">tiêu đề</i>'  # tiêu đề được định dạng, HTML bên trong là chữ
    assert nd.locator("th").count() == 2 and nd.locator("td strong").inner_text() == "đậm" and nd.locator("td code").inner_text() == "mã"
    assert nd.locator("li strong").inner_text() == "một" and "<u>x</u>" in nd.locator("li").inner_text()
    chu = nd.inner_text()
    for con in ("<script>window.dinh=1</script>", '<img src=x onerror="window.dinh=2">', "[bấm](javascript:window.dinh=3)", "![a](http://127.0.0.1:1/y.png)"):
        assert con in chu, con  # còn nguyên là chữ, không thành link/ảnh
    assert p.locator("#lu-ct img, #lu-ct script, #lu-ct u, #lu-nd b, #lu-ct i[onclick], #lu-ct a[href^=javascript], #luat [onerror]").count() == 0
    p.click(".lu-dmt:has-text('Luật mềm')")
    p.click(".lu-tep[title='tong/02-luat-mem.md']")
    p.wait_for_selector(".lu-dieu")
    assert "<script>window.dinh=6</script>" in p.inner_text(".lu-dieu") and p.locator("#luat img, #luat script").count() == 0
    p.wait_for_timeout(300)
    assert p.evaluate("() => window.dinh") is None
    ctx.close()


def test_14_4_hash_mo_dung_muc_khi_tai_lai_va_nut_muc_luc_o_man_hep(may, trinh_duyet):  # noqa: F811
    dat_bo(may[2])
    h = "/phan-vai/" + urllib.parse.quote("the/lop/lop-a.md", safe="")
    ctx, p = mo_man(may, trinh_duyet, h)
    p.wait_for_selector(".lu-the")
    assert p.inner_text("#lu-ten") == "Thẻ · đổi tên tệp thành <mã nhóm>.md" and p.locator(".lu-tep.on").get_attribute("title") == "the/lop/lop-a.md"
    the = p.inner_text(".lu-the")
    assert "Năng lực" in the and "CD1" in the and "Ngoại lệ riêng: 0" in the and "chưa gắn nơi nào" in the
    assert "Khung chung kế thừa" in the and "Luật cứng (3 điều)" in the and "Luật mềm (2 điều)" in the and "Quyền công cụ" in the
    p.click(".lu-the a.lu-chip:has-text('Luật cứng')")
    p.wait_for_function("() => location.hash.startsWith('#luat/cung/')")
    p.wait_for_selector(".lu-dieu")
    p.go_back()
    p.wait_for_selector(".lu-the")
    p.reload()
    p.wait_for_selector(".lu-the")
    assert p.inner_text("#lu-ten").startswith("Thẻ ·") and p.url.endswith("#luat" + h)
    p.click(".lu-the a.lu-chip:has-text('CD1')")  # kỹ năng nối tới bấm được, nhảy sang danh mục Kỹ năng
    p.wait_for_function("() => location.hash.startsWith('#luat/ky-nang/')")
    p.wait_for_function("() => document.querySelector('#lu-ten').textContent.startsWith('CD1 ·')")
    assert not p.locator("#lu-mucluc").is_visible()
    ctx.close()
    ctx, p = mo_man(may, trinh_duyet, h, rong=500)
    assert p.locator("#lu-mucluc").is_visible()
    p.click("#lu-mucluc")
    p.click(".lu-tep[title='the/khuon.md']")
    p.wait_for_function("() => location.hash.includes('khuon.md')")
    assert not p.locator("#lu-dm").is_visible()  # chọn xong thì mục lục gập lại
    p.click("#lu-mucluc")
    assert p.locator("#lu-dm").is_visible()
    ctx.close()


def test_14_5_loi_may_ghep_hien_o_muc_bi_loi_va_to_dong(may, trinh_duyet):  # noqa: F811
    g = dat_bo(may[2])
    f = g / "the" / "lop" / "lop-a.md"
    f.write_text(f.read_text(encoding="utf-8").replace("dùng CD1", "dùng CD9"), encoding="utf-8")
    ctx, p = mo_man(may, trinh_duyet, "/phan-vai/" + urllib.parse.quote("the/lop/lop-a.md", safe=""))
    p.wait_for_selector(".lu-loi-ds")
    assert "mã kỹ năng CD9" in p.inner_text(".lu-loi-ds") and "1 lỗi" in p.inner_text("#lu-tt")
    assert p.locator(".lu-tep[title='the/lop/lop-a.md'] .lu-cham").count() == 1 and p.locator(".lu-tep[title='the/khuon.md'] .lu-cham").count() == 0
    p.wait_for_selector("#lu-nd .co-loi")
    assert "CD9" in p.locator("#lu-nd .co-loi").inner_text()
    ctx.close()


def test_14_11_nhan_may_chan_tren_luat_cung_va_mem(may, trinh_duyet):  # noqa: F811
    dat_bo(may[2])
    ctx, p = mo_man(may, trinh_duyet, "/cung")
    p.wait_for_selector(".lu-dieu")
    assert p.locator(".lu-nhan.may").inner_text() == "Máy chặn" and "gửi đúng nơi" not in p.locator(".lu-nhan.may").inner_text()
    assert "M1:" in p.locator(".lu-nhan.may").get_attribute("title")
    assert p.locator(".lu-nhan.mot_phan").inner_text() == "Máy chặn một phần" and p.locator(".lu-nhan.chua").inner_text() == "Chưa gắn nhãn"
    p.click(".lu-dmt:has-text('Luật mềm')")
    p.click(".lu-tep[title='tong/02-luat-mem.md']")
    p.wait_for_selector(".lu-nhan.bo_nao")
    assert p.locator(".lu-nhan.bo_nao").inner_text() == "LLM giữ"
    ctx.close()
    dat_bo(may[2], nhan=False)  # không có tệp 08: mọi điều "chưa gắn nhãn", không lỗi
    ctx, p = mo_man(may, trinh_duyet, "/cung")
    p.wait_for_selector(".lu-dieu")
    assert p.locator(".lu-nhan.chua").count() == 3 and "0 lỗi" in p.inner_text("#lu-tt")
    ctx.close()


def test_14_hash_hong_khong_nem_loi_ve_trang_dau_danh_muc(may, trinh_duyet):  # noqa: F811
    dat_bo(may[2])
    cong, ck, _ = may
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ctx = trinh_duyet.new_context(viewport={"width": 1200, "height": 900})
    ctx.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ctx.new_page()
    loi = []
    p.on("pageerror", lambda e: loi.append(str(e)))
    p.goto(f"http://127.0.0.1:{cong}/#luat/tong/%ZZ")
    p.wait_for_selector("#lu-dm .lu-dmt", state="attached")
    p.wait_for_selector("#lu-nd *", state="attached")
    assert not loi, loi
    assert p.locator("#lu-ten").inner_text().strip() != ""  # rơi về mục đầu của danh mục, không trắng
    p.click(".lu-dmt:has-text('Luật mềm')")  # điều hướng vẫn chạy sau hash hỏng
    assert not loi, loi
    ctx.close()


def test_14_tao_the_khuon_trong_tren_chrome(may, trinh_duyet):  # noqa: F811
    g = dat_bo(may[2])
    ctx, p = mo_man(may, trinh_duyet)
    p.click("#lu-tao-mo")
    dat(p, "#lu-tao-ten", "Chăm sóc lớp C")
    dat(p, "#lu-tao-con", "lop")
    p.click("#lu-tao button[type=submit]")
    p.wait_for_function("() => location.hash.includes('cham-soc-lop-c')")
    assert (g / "the" / "lop" / "cham-soc-lop-c.md").is_file()
    p.wait_for_selector(".lu-the")
    assert "Chăm sóc lớp C" in p.inner_text("#lu-ten") or "cham-soc-lop-c" in p.inner_text("#lu-nd")
    # tên trùng: báo lỗi, không ghi đè
    p.click("#lu-tao-mo"); dat(p, "#lu-tao-ten", "Chăm sóc lớp C"); dat(p, "#lu-tao-con", "lop"); p.click("#lu-tao button[type=submit]")
    p.wait_for_function("() => document.querySelector('#lu-tao-tt').textContent.includes('Không tạo được')")
    ctx.close()


def test_14_man_nhom_the_chung_chat_rieng(may, trinh_duyet):  # noqa: F811
    dat_bo(may[2])
    cong, ck, app = may
    ten, gia_tri = ck.split(";")[0].split("=", 1)
    ctx = trinh_duyet.new_context(viewport={"width": 1200, "height": 900})
    ctx.add_cookies([{"name": ten, "value": gia_tri, "url": f"http://127.0.0.1:{cong}"}])
    p = ctx.new_page()
    p.goto(f"http://127.0.0.1:{cong}/#nhom")
    p.wait_for_selector("#n8-rieng:not([hidden])")
    opts = p.locator("#n8-rieng-the option").all_inner_texts()
    assert opts[:2] == ["Tự theo tên tệp", "Không thẻ"] and len(opts) > 2, opts
    p.select_option("#n8-rieng-the", index=2)
    for _ in range(50):
        if app.db.kv_lay("the_rieng", ""):
            break
        p.wait_for_timeout(100)
    assert app.db.kv_lay("the_rieng", "").endswith(".md")
    ctx.close()


def test_14_16_sua_luat_tren_web(may, trinh_duyet):  # noqa: F811
    g = dat_bo(may[2])
    duong = "tong/02-luat-mem.md"
    ctx, p = mo_man(may, trinh_duyet, "/mem/" + urllib.parse.quote(duong, safe=""))
    p.wait_for_selector(".lu-dieu")
    p.click("#lu-nd button:has-text('Sửa')")
    chu = p.input_value("#lu-nd textarea")
    assert chu == (g / duong).read_text(encoding="utf-8")
    # XSS: chữ HTML trong ô sửa là chữ, lưu xong hiện là chữ
    dat(p, "#lu-nd textarea", chu + '\n<img src=x onerror="window.dinh=9">\n')
    # tệp đổi sau lúc mở -> 409, không ghi
    (g / duong).write_text(chu + "\n<!-- doi ngoai -->\n", encoding="utf-8")
    p.click("#lu-nd button:has-text('Lưu')")
    p.wait_for_function("() => document.querySelector('#lu-nd .hint').textContent.includes('đã đổi')")
    assert "doi ngoai" in (g / duong).read_text(encoding="utf-8") and "onerror" not in (g / duong).read_text(encoding="utf-8")
    p.click("#lu-nd button:has-text('Huỷ')")
    p.wait_for_selector("#lu-nd button:has-text('Sửa')")
    # mở lại, sửa hợp lệ, lưu
    p.click("#lu-nd button:has-text('Sửa')")
    moi = p.input_value("#lu-nd textarea") + '\n<img src=x onerror="window.dinh=9">\n'
    dat(p, "#lu-nd textarea", moi)
    p.click("#lu-nd button:has-text('Lưu')")
    p.wait_for_selector("#lu-nd button:has-text('Sửa')")
    assert (g / duong).read_text(encoding="utf-8") == moi
    p.wait_for_timeout(300)
    assert p.evaluate("() => window.dinh") is None and p.locator("#lu-nd img").count() == 0
    ctx.close()


def test_14_13_menu_trai_chi_mot_danh_muc_mo_ma_ngan_va_mo_ta_moi(may, trinh_duyet):  # noqa: F811
    dat_bo(may[2], nhan=True)
    ctx, p = mo_man(may, trinh_duyet, "/phan-vai/" + urllib.parse.quote("the/lop/lop-a.md", safe=""))
    p.wait_for_selector(".lu-tep.on")
    assert p.locator("#lu-dm .lu-dms").count() == 1 and p.locator(".lu-dmt.on").inner_text().startswith("▾ Phân vai")  # chỉ danh mục đang chọn mở
    assert "ghi" not in p.inner_text("#luat .sub") and "Bấm Sửa" in p.inner_text("#luat .sub")
    for ma in p.locator(".lu-tep .ma").all_inner_texts():
        assert len(ma) <= 5, ma  # mã dài (tên tệp) không hiện làm cột to
    assert p.evaluate("() => Math.max(...[...document.querySelectorAll('.lu-tep .ma')].map(e => parseFloat(getComputedStyle(e).fontSize)))") < 18
    p.click(".lu-dmt:has-text('Luật tổng')")  # bấm danh mục khác: mở nó, gấp cái cũ
    p.wait_for_selector(".lu-tep[title='tong/05-bang-ky-nang.md'] .ma")
    assert p.locator("#lu-dm .lu-dms").count() == 1 and p.locator(".lu-tep[title='tong/05-bang-ky-nang.md'] .ma").inner_text() == "05"
    ctx.close()
