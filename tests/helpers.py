"""Dụng cụ chung cho test (import thẳng, không conftest)."""

import atexit
import json
import os
import shutil
import struct
import tempfile
from pathlib import Path


def tam():
    """Thư mục thử %TEMP%/zb-test-*: tự dọn khi tiến trình pytest thoát (một chỗ cho mọi ca)."""
    d = Path(tempfile.mkdtemp(prefix="zb-test-"))
    atexit.register(shutil.rmtree, d, True)
    return d


def khung(obj, the="a" * 32, **k):
    """Khung kênh đúng chuẩn: 4 byte độ dài + JSON có thẻ."""
    b = json.dumps({"the": the, **obj} if the is not None else obj).encode("utf-8")
    return struct.pack(">I", len(b)) + b


class GiaDong:
    """Chạy lệnh giả: ghi lại đối số, không chạy gì."""

    def __init__(self):
        self.goi = []

    def __call__(self, lenh, **k):
        self.goi.append(list(lenh))

        class R:
            returncode, stdout, stderr = 0, "", ""

        return R()


def che_uid(u):
    return "****" + str(u)[-4:]


def moi_truong_du_lieu():
    d = tam() / "du-lieu"
    os.environ["ZALOBOT_DU_LIEU"] = str(d)
    return d


def tin_json(msg_id="m1", tu="2000", den="1000", chu="xin chào", ts=1700000000000, **them):
    return dict(msgId=msg_id, uidFrom=tu, idTo=den, content=chu, ts=str(ts), **them)


def khung_tin(msgs, cmd=501, nhom=False):
    """Khung JSON thẳng (encrypt 0) mang danh sách tin."""
    return json.dumps({"cmd": cmd, "encrypt": 0, "data": {"groupMsgs" if nhom else "msgs": msgs}})


def khung_ma_hoa(msgs, khoa, enc=2, cmd=501, nhom=False):
    """Khung byte (1 phiên bản + 2 cmd LE + 1 sub + JSON) với data mã hoá theo encrypt 1/2/3."""
    import base64
    import zlib

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    ro = json.dumps({"groupMsgs" if nhom else "msgs": msgs}).encode()
    if enc in (1, 2):
        ro = zlib.compress(ro)
    if enc in (2, 3):
        iv, aad = os.urandom(16), os.urandom(16)
        ro = iv + aad + AESGCM(khoa).encrypt(iv, ro, aad)
    than = json.dumps({"encrypt": enc, "data": base64.b64encode(ro).decode()}).encode()
    return bytes([1]) + cmd.to_bytes(2, "little") + bytes([0]) + than
