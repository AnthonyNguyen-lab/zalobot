"""Đợt 21 (U2): nút Tắt bot nổi ở đáy thanh bên. Chrome headless, dùng khung mo_trang của test đợt 20."""

import re

from tests.web.test_giao_dien_dot20 import mo_trang
from tests.web.test_o_chat import trinh_duyet  # noqa: F401 - fixture dùng chung

CHE_DO = ("sang", "toi", "kinh")


def vao_che_do(p, che_do):
    p.emulate_media(color_scheme="dark" if che_do == "toi" else "light")
    p.evaluate("(k) => document.documentElement.classList.toggle('kinh', k)", che_do == "kinh")
    p.wait_for_timeout(150)


def kenh(rgb):
    return [float(x) for x in re.findall(r"[\d.]+", rgb)]


def test_21_u2_co_chu_tat_va_aria_label(trinh_duyet):
    p = mo_trang(trinh_duyet)
    assert p.is_visible("#sb-nut-tat")
    assert "Tắt" in p.inner_text("#sb-nut-tat")
    assert p.get_attribute("#sb-nut-tat", "aria-label") == "Tắt bot"
    assert p.get_attribute("#sb-nut-tat", "data-the") == "tat"
    p.close()


def test_21_u2_mau_chu_khac_mute_va_stroke_trang(trinh_duyet):
    p = mo_trang(trinh_duyet)
    for cd in CHE_DO:
        vao_che_do(p, cd)
        mute = p.evaluate("""() => { const e = document.createElement('i'); e.style.color = 'var(--mute)'; document.body.appendChild(e);
            const c = getComputedStyle(e).color; e.remove(); return c; }""")
        mau = p.evaluate("() => getComputedStyle(document.querySelector('#sb-nut-tat')).color")
        chu = p.evaluate("() => getComputedStyle(document.querySelector('#sb-nut-tat .sb-tat-chu')).color")
        stroke = p.evaluate("() => getComputedStyle(document.querySelector('#sb-nut-tat svg')).stroke")
        sw = p.evaluate("() => getComputedStyle(document.querySelector('#sb-nut-tat svg')).strokeWidth")
        assert mau != mute and chu != mute, cd
        assert chu == "rgb(255, 255, 255)", cd
        assert stroke == "rgb(255, 255, 255)", (cd, stroke)
        assert float(sw.replace("px", "")) == 2.4, (cd, sw)
    p.close()


def test_21_u2_nen_khong_trong_suot_va_thien_do(trinh_duyet):
    p = mo_trang(trinh_duyet)
    for cd in CHE_DO:
        vao_che_do(p, cd)
        nen = p.evaluate("() => getComputedStyle(document.querySelector('#sb-nut-tat')).backgroundColor")
        k = kenh(nen)
        assert len(k) < 4 or k[3] > 0, (cd, nen)
        assert k[0] > k[1] and k[0] > k[2], (cd, nen)
    p.close()


def test_21_u2_cach_nut_dung_tu_12px(trinh_duyet):
    p = mo_trang(trinh_duyet)
    for cd in CHE_DO:
        vao_che_do(p, cd)
        dung = p.locator("#sb-nut-dung").bounding_box()
        tat = p.locator("#sb-nut-tat").bounding_box()
        assert tat["y"] > dung["y"], cd  # Tắt nằm sau (dưới) Dừng
        assert tat["y"] - (dung["y"] + dung["height"]) >= 12, (cd, dung, tat)
    p.close()


def test_21_u2_bam_van_mo_hop_xac_nhan(trinh_duyet):
    ghi = []
    p = mo_trang(trinh_duyet, ghi_post=ghi)
    assert p.locator("#hop-tat-bot").is_hidden()
    p.click("#sb-nut-tat")
    p.wait_for_selector("#hop-tat-bot", state="visible")
    assert ghi == []  # một bấm chưa tắt
    p.close()
