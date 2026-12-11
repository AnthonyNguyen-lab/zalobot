"""Kênh MCP (Đ1-14): từ chối không thẻ, thẻ sai 5 lần, khung HTTP, khung > 1 MB; pipe Windows kiểm tham số trên lớp giả."""

import json
import os
import socket
import sys
import struct
import threading

import pytest

from tests.helpers import khung, tam
from zalobot.nen import kenh

THE = "ab" * 16


def test_d1_14_khung_dung_duoc_nhan_bo_khoa_the():
    ok, dl = kenh.doc_khung(khung({"lenh": "gui", "n": 1}, THE), THE)
    assert ok and dl == {"lenh": "gui", "n": 1}


def test_d1_14_kenh_tu_choi_khong_the_the_sai_http_pickle_khung_lon():
    k = kenh.Kenh(THE)
    assert k.nhan(khung({"a": 1}, None)) == (False, None)
    assert k.nhan(khung({"a": 1}, "x" * 32)) == (False, None)
    assert k.nhan(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n") == (False, None)
    assert k.nhan(b"\x80\x04N.") == (False, None)  # byte của một gói tuần tự hoá kiểu pickle
    to = struct.pack(">I", kenh.TOI_DA + 1) + b"x" * 10
    assert k.nhan(to) == (False, None)


def test_d1_14_sau_5_lan_sai_kenh_khoa_ca_khung_dung():
    k = kenh.Kenh(THE)
    for _ in range(4):
        assert k.nhan(b"xx")[0] is False
    assert k.nhan(khung({"a": 1}, THE))[0] is True  # 4 lần sai: chưa khoá, khung đúng vẫn qua
    k.nhan(b"xx")
    assert k.khoa and k.nhan(khung({"a": 1}, THE)) == (False, None)


def test_d1_14_do_dai_khong_khop_thieu_hoac_thua_byte_bi_tu_choi():
    ok = khung({"a": 1}, THE)
    assert kenh.doc_khung(ok[:-1], THE)[0] is False and kenh.doc_khung(ok + b"x", THE)[0] is False
    assert kenh.doc_khung(struct.pack(">I", 3) + b"[1]", THE)[0] is False  # không phải object


def test_d1_14_khung_dung_nhan_o_dung_gioi_han_1mb():
    o = json.dumps({"the": THE, "x": "y" * (kenh.TOI_DA - 60)}).encode()
    assert len(o) <= kenh.TOI_DA and kenh.doc_khung(struct.pack(">I", len(o)) + o, THE)[0]


class Api:
    def __init__(self, tra=1234):
        self.tra, self.goi = tra, []

    def ConvertStringSecurityDescriptorToSecurityDescriptorW(self, sddl):
        self.goi.append(("sd", sddl))
        return "SD"

    def CreateNamedPipeW(self, *a):
        self.goi.append(("pipe", a))
        return self.tra


def test_d1_14_pipe_windows_dacl_first_instance_va_tu_choi_may_khac():
    api = Api()
    assert kenh.tao_pipe_windows(api, "S-1-5-21-1", "zb-abc") == 1234
    sd = [g for g in api.goi if g[0] == "sd"][0][1]
    assert sd == "D:P(A;;GA;;;S-1-5-21-1)"  # chỉ SID hiện tại
    ten, mo, che_do, _n, _o, _i, _t, thuoc_tinh = [g for g in api.goi if g[0] == "pipe"][0][1]
    assert mo & kenh.FILE_FLAG_FIRST_PIPE_INSTANCE and che_do & kenh.PIPE_REJECT_REMOTE_CLIENTS
    assert thuoc_tinh == "SD" and ten.startswith("\\\\.\\pipe\\") and ten.endswith("zb-abc")


def test_d1_14_pipe_windows_trung_ten_thi_dung():
    try:
        kenh.tao_pipe_windows(Api(tra=-1), "S-1", "x")
        raise AssertionError("phải dừng")
    except OSError:
        pass


def test_d1_14_pipe_windows_khong_dung_tcp_va_ten_ngau_nhien_do_goi_dat(monkeypatch):
    import secrets
    import socket

    def cam(*a, **k):
        raise AssertionError("pipe Windows không được mở socket")

    monkeypatch.setattr(socket, "socket", cam)
    a, b = "zb-" + secrets.token_hex(8), "zb-" + secrets.token_hex(8)
    assert a != b and kenh.tao_pipe_windows(Api(), "S-1-5-21-1", a) == 1234


@pytest.mark.skipif(sys.platform == "win32", reason="UNIX socket: chỉ mac/Linux")
def test_d1_14_socket_mac_thu_muc_700_quyen_600_va_phuc_vu_the_dung():
    d = tam() / "kenh"
    s, duong = kenh.tao_may_chu_mac(str(d))
    assert oct(os.stat(d).st_mode & 0o777) == "0o700" and oct(os.stat(duong).st_mode & 0o777) == "0o600"
    dung, t = kenh.chay_nen(s, THE, lambda dl: {"tra": dl})
    try:
        for the, mong in ((THE, {"tra": {"x": 1}}), ("sai" * 8, {"loi": "tu_choi"})):
            c = socket.socket(socket.AF_UNIX)
            c.connect(duong)
            c.sendall(khung({"x": 1}, the))
            assert json.loads(c.makefile().readline()) == mong
            c.close()
    finally:
        dung.set()
        t.join(3)
        s.close()


def test_d1_14_doc_tu_socket_tu_choi_do_dai_lon_truoc_khi_doc_than():
    a, b = socket.socketpair()
    a.sendall(struct.pack(">I", kenh.TOI_DA + 1))
    ket = []
    th = threading.Thread(target=lambda: ket.append(kenh.doc_tu_socket(b, kenh.Kenh(THE))))
    th.start()
    th.join(3)
    assert ket == [(False, None)]
    a.close()
    b.close()
