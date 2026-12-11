import pytest

from zalobot.loi import loc


@pytest.mark.parametrize("chu", [
    "sk-" + "a" * 16, "ghp_" + "a" * 20, "xoxb-" + "a" * 10, "AKIA" + "A" * 16, "AIza" + "a" * 30,
    "xem /" + "Users/abc/x", "tại /home/u", "/private/tmp/x", "/var/folders/ab",
    "C:" + chr(92) + "Users" + chr(92) + "x", "Application Support/ZaloBot",
    "AppData\\Local\\ZaloBot", "zpw_enk la gi", "cipherKey", "mo .env di", ".env",
])
def test_d2_loc_chan_khoa_duong_va_env(chu):
    assert loc.an_toan(chu) is False


@pytest.mark.parametrize("chu", ["sk-ngan", "AKIA123", "my.environment", "file.envx", "a.env1",
                                 "đường dẫn tương đối ./so/a.md", "ghp_ngan"])
def test_d2_loc_khong_chan_nham_cau_thuong(chu):
    assert loc.an_toan(chu) is True


def test_d2_loc_ma_khoi_va_bi_mat_khong_phan_biet_hoa_thuong():
    assert loc.an_toan("co ABCD1234 day", ma_khoi="ABCD1234") is False
    assert loc.an_toan("nguyen@x.com", bi_mat=["Nguyen@X.com"]) is False
    assert loc.an_toan("abcd chi 4", bi_mat=["abcd"]) is True  # dưới 5 ký tự không xét


@pytest.mark.parametrize("chu,gui", [("goi 0912 345 678 nhe", False), ("goi +84 912-345-678", False), ("0912345678", False),
                                     ("goi 0912 345 679", True), ("so 912345678 khac", True)])
def test_d2_loc_so_dien_thoai_bi_mat(chu, gui):
    assert loc.an_toan(chu, bi_mat=["0912.345.678"]) is gui


def test_d2_loc_tra_loi_danh_sach():
    assert loc.loc_tra_loi(["ok", "/" + "Users/x", "ok2"]) == [True, False, True]
