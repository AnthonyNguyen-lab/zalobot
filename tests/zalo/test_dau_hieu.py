import pytest

from zalobot.zalo import dau_hieu as dh


@pytest.mark.parametrize("s", ["https://wpa.chat.zalo.me", "https://zalo.me", "https://a-b.zalo.me"])
def test_d1_10_host_api_hop_le(s):
    assert dh.kiem_chuoi("host_api", s)


@pytest.mark.parametrize("s", ["https://zalo.me/", "https://zalo.me\n", "http://zalo.me", "https://zalo.me:8443",
                               "https://x.evil.com", "https://zalo.me.evil.com", "https://U@zalo.me", "https://ZALO.me"])
def test_d1_10_host_api_lac(s):
    assert not dh.kiem_chuoi("host_api", s)


def test_ws_url():
    assert dh.kiem_chuoi("ws_url", "wss://ws1.chat.zalo.me/?zpw_ver=1")
    assert not dh.kiem_chuoi("ws_url", "wss://ws1.chat.zalo.me.x.io/")
    assert not dh.kiem_chuoi("ws_url", "ws://chat.zalo.me/")
    assert not dh.kiem_chuoi("ws_url", "wss://chat.zalo.me/a b")


def test_ma_id():
    assert dh.kiem_chuoi("ma_id", "abc_DEF-09")
    assert not dh.kiem_chuoi("ma_id", "abc\n")
    assert not dh.kiem_chuoi("ma_id", "")
    assert not dh.kiem_chuoi("ma_id", "a" * 65)


def test_loai_la_khong_hop_le():
    assert not dh.kiem_chuoi("khac", "x")
