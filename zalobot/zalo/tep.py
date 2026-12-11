"""Gửi tệp qua tab Zalo (các API web như AGS/zca): ảnh photo_original/upload+send, tệp asyncfile/upload+msg (chờ khung file_done).
Voice, video, gif chưa hỗ trợ (chưa đo): ném LoiTep, bot báo lại trong nhóm."""

import base64
import hashlib
import os
import struct
import time

from zalobot.zalo import cau

ANH = ("jpg", "jpeg", "png", "webp")
KHUC = 3 * 1024 * 1024
CHO_FILE_DONE = 90


class LoiTep(Exception):
    pass


def kich_thuoc_anh(d, duoi):
    """(rộng, cao) từ đầu tệp png/jpg/webp; không đọc được thì (0, 0)."""
    try:
        if d[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", d[16:24])
        if d[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(d):
                if d[i] != 0xFF:
                    i += 1
                    continue
                m = d[i + 1]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", d[i + 5:i + 9])
                    return w, h
                i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
        if d[:4] == b"RIFF" and d[8:12] == b"WEBP" and d[12:16] == b"VP8X":
            return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
    except (struct.error, IndexError):
        pass
    return 0, 0


def _ket_qua(r):
    """Phản hồi một lần gọi API tab -> dữ liệu (dict) hoặc ném loại lỗi."""
    if not isinstance(r, dict) or not r.get("ok"):
        if isinstance(r, dict) and r.get("khong_ro"):
            raise cau.SendUnconfirmed("khong_ro_ket_qua")
        raise LoiTep("tab:" + str((r or {}).get("loi", "khong_ro"))[:30])
    if r.get("ma") != 0:
        raise LoiTep("zalo_tu_choi:" + str(r.get("ma"))[:30])
    d = (r.get("du_lieu") or {}).get("data") if isinstance(r.get("du_lieu"), dict) else None
    return d if isinstance(d, dict) else (r.get("du_lieu") or {})


def gui_tep(c, thread, duong, la_nhom, cli, file_xong, cho=CHO_FILE_DONE):
    """c: cầu trình duyệt (có .goi); file_xong: dict fileId -> url do bộ đọc khung điền khi Zalo báo file_done. Trả msgId hoặc None."""
    ten = os.path.basename(duong)
    duoi = os.path.splitext(ten)[1].lstrip(".").lower()
    if duoi in ("mp4", "gif", "aac", "m4a", "mp3", "wav", "ogg", "opus"):
        raise LoiTep("chua_ho_tro_" + duoi)
    with open(duong, "rb") as f:
        d = f.read()
    nhan = {"grid": str(thread)} if la_nhom else {"toid": str(thread)}
    kieu, loai = ("group", "11") if la_nhom else ("message", "2")
    anh = duoi in ANH
    khuc = max(1, -(-len(d) // KHUC))
    ket = None
    for i in range(khuc):
        tham = dict(totalChunk=khuc, fileName=ten, clientId=cli, totalSize=len(d), imei="{imei}", isE2EE=0, jxl=0, chunkId=i + 1, **nhan)
        r = c.goi("file", f"/api/{kieu}/{'photo_original' if anh else 'asyncfile'}/upload", tham, query={"type": loai},
                  tep={"b64": base64.b64encode(d[i * KHUC:(i + 1) * KHUC]).decode(), "ten": ten})
        ket = _ket_qua(r)
    if anh:
        if not ket.get("photoId") or not ket.get("normalUrl"):
            raise LoiTep("upload_khong_co_photoId")
        w, h = kich_thuoc_anh(d, duoi)
        gui = dict(photoId=ket["photoId"], clientId=str(cli + 1), desc="", width=w, height=h, rawUrl=ket["normalUrl"], hdUrl=ket.get("hdUrl"),
                   thumbUrl=ket.get("thumbUrl"), hdSize=str(len(d)), zsource=-1, ttl=0, **nhan)
        gui.update({"oriUrl": ket["normalUrl"]} if la_nhom else {"normalUrl": ket["normalUrl"]})
        r = c.goi("file", f"/api/{kieu}/photo_original/send", {k: v for k, v in gui.items() if v is not None})
        return cau.tim_msg_id(r.get("du_lieu")) if r.get("ok") and r.get("ma") == 0 else _ket_qua(r) and None
    fid = str(ket.get("fileId", ""))
    if not fid or fid == "-1":
        raise LoiTep("upload_khong_co_fileId")
    han = time.time() + cho
    while fid not in file_xong and time.time() < han:  # khung file_done do luồng đọc điền
        time.sleep(0.5)
    if fid not in file_xong:
        raise LoiTep("het_gio_cho_file_done")
    gui = dict(fileId=fid, checksum=hashlib.md5(d).hexdigest(), checksumSha="", extention=duoi, totalSize=len(d), fileName=ten,
               clientId=str(ket.get("clientFileId", cli)), fType=1, fileCount=0, fdata="{}", fileUrl=file_xong[fid], zsource=-1, ttl=0, **nhan)
    r = c.goi("file", f"/api/{kieu}/asyncfile/msg", gui)
    _ket_qua(r)
    return cau.tim_msg_id(r.get("du_lieu"))
