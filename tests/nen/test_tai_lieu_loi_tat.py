"""Agent cài phải tự tạo biểu tượng và nói admin biểu tượng nằm đâu (phiếu lối tắt): CAI-DAT mục 2, 3b, 4."""

from pathlib import Path

CHU = (Path(__file__).resolve().parents[2] / "CAI-DAT.md").read_text(encoding="utf-8")


def doan(dau, cuoi):
    return CHU[CHU.index("\n" + dau):CHU.index("\n" + cuoi)]


def test_muc_2_tao_loi_tat_la_buoc_8_sau_web_link():
    muc = doan("## 2. ", "## 2b.")
    assert muc.index("7. Lấy link web") < muc.index("run.py --web-link") < muc.index("8. Tạo biểu tượng") < muc.index("run.py --tao-loi-tat")
    assert "tự mở trang quản lý" in muc and "chỉ để dự phòng" in muc


def test_muc_3b_cho_phep_tao_loi_tat():
    assert "8. run.py --tao-loi-tat." in doan("### 3b.", "## 4.")


def test_12_8_muc_4_cau_cuoi_noi_admin_dung_nguyen_van():
    assert ("\"Trang quản lý đã mở trong cửa sổ Chrome của bot. Quét QR ở tab Zalo bên cạnh. Lần sau bấm biểu tượng 'Zalo Quản lý' "
            "(mac: Applications của bạn, Launchpad hoặc Spotlight; Windows: Desktop)\"") in doan("## 4.", "## 5.")


def test_12_8_readme_hai_bieu_tuong_cach_tat_va_cookie():
    muc = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
    muc = muc[muc.index("## Chạy và tắt"):muc.index("## Cập nhật bản mới")]
    assert all(x in muc for x in ("| `ZaloBot` |", "| `Zalo Quản lý` |", "ZaloBot-Tat.bat", "run.py --tat", "cookie"))
    assert "ZaloBot mở trang quản lý" not in muc + CHU


def test_12_cai_dat_windows_khong_dung_python_store():
    muc = doan("## 2. ", "## 2b.")
    assert "py -3.13 -m venv .venv" in muc and "py -0p" in muc and "Windows: `py -m venv" not in muc
    loi = CHU[CHU.index("| TRUOT python python_store "):].split("\n", 1)[0]
    assert all(x in loi for x in ("py -0p", "py -3.13 -m venv .venv", "python.org", "per-user", "không cần cài thêm"))
    assert "không dùng Python từ Microsoft Store" in (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
