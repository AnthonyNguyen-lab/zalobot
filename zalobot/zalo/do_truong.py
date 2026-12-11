"""Đo thăm dò trên nhóm thử (run.py --tham-do): gui_ma | tim | trich | anh. Đo, không phải tính năng.
Chỉ chạy khi thread_id bằng ZALOBOT_THREAD_THU. Kết quả chỉ gồm tên phép, mã giả của thread, kết quả, mã lỗi, số cli:
không chữ tin, không uid thô, không khoá."""

import base64
import json
import struct
import zlib

from zalobot.loi import so_tin, vong
from zalobot.nen import chung
from zalobot.zalo import cau

PHEP = ("gui_ma", "tim", "trich", "anh")
CHO_GIAY = 30


def che(thread):
    t = str(thread)
    return "****" + t[-4:] if len(t) > 4 else "****"


def duoc_phep(thread, env):
    return bool(thread) and str(thread) == str(env.get("ZALOBOT_THREAD_THU") or "\0")


def anh_png_nho(rong=64, cao=64):
    """Ảnh PNG tự vẽ (dải màu) rất nhỏ, dưới 50 KB."""
    raw = b"".join(b"\0" + bytes(v for x in range(rong) for v in ((x * 4) % 256, (y * 4) % 256, 160)) for y in range(cao))

    def khuc(k, d):
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))

    dau = khuc(b"IHDR", struct.pack(">IIBBBBB", rong, cao, 8, 2, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + dau + khuc(b"IDAT", zlib.compress(raw)) + khuc(b"IEND", b"")


def la_nhom(c, thread):
    return str(thread) in {g for g, _ in c.list_groups()}


def doi_echo(c, vg, thread, can, gio_cho):
    """Chờ khung dội của tin nick bot ở thread (mỗi vòng 0,5 giây, tối đa gio_cho giây); trả danh sách (cli, msg_id)."""
    thay = []
    for _ in range(int(gio_cho * 2) + 1):
        for t in c.fetch_new():
            vg.luu(t)
            if t.get("la_nick_bot") and t["thread"] == str(thread):
                thay.append((str(t.get("cli_msg_id") or ""), str(t["msg_id"])))
        if len({x[0] for x in thay}) >= can:
            break
        c.wait(500)
    return thay


def gui_ma(c, db, thread, dong_ho, gio_cho):
    so, cap, nhom = so_tin.SoTin(db), so_tin.CapId(int(db.kv_lay("cli_cuoi", "0") or 0), dong_ho), la_nhom(c, thread)
    vg, cli_gui, loi = vong.Vong(db, c), [], ""
    for i in (1, 2):
        cli = cap.cap()
        so.ghi_so(thread, cli, f"thu ma {i}", int(dong_ho() * 1000))
        try:
            c.send(thread, f"thu ma {i}", nhom, cli)
            so.gui_xong(cli, "da_gui")
        except cau.SendUnconfirmed:
            so.gui_xong(cli, "chua_ro")
            loi = "khong_ro"
        except cau.UnsafeSendError as e:
            so.gui_xong(cli, "hong")
            loi = str(e)[:40]
        cli_gui.append(cli)
    db.kv_dat("cli_cuoi", cap.cuoi)
    thay = doi_echo(c, vg, thread, len(cli_gui), gio_cho)
    doi = sorted({int(x[0]) for x in thay if x[0].isdigit()})
    kq = "loi" if loi and loi != "khong_ro" else ("khong_ro" if loi or not thay else "ok")
    return dict(ket_qua=kq, ma_loi=loi, co_msg_id=any(x[1] for x in thay), cli_gui=cli_gui, cli_doi=doi, giu_ma=set(cli_gui) <= set(doi))


def phan_hoi(r):
    """Kết quả một lệnh goi: ok khi Zalo trả error_code 0."""
    if not isinstance(r, dict) or not r.get("ok"):
        return dict(ket_qua="khong_ro" if isinstance(r, dict) and r.get("khong_ro") else "loi", ma_loi=str((r or {}).get("loi", ""))[:40])
    return dict(ket_qua="ok" if r.get("ma") == 0 else "loi", ma_loi="" if r.get("ma") == 0 else "ma_" + str(r.get("ma")))


def tim(c, db, thread, nhom):
    m = db.tin_moi_nhat(thread)
    if not m or not m["cli"]:
        return dict(ket_qua="loi", ma_loi="chua_co_tin_moi_nhat")
    ban_tin = {"rMsg": [{"gMsgID": int(m["msg_id"]), "cMsgID": int(m["cli"]), "msgType": 1}], "rIcon": "/-heart", "rType": 5, "source": 6}
    tham = {"react_list": [{"message": json.dumps(ban_tin), "clientId": int(m["gio"])}]}
    tham.update({"grid": str(thread), "imei": "{imei}"} if nhom else {"toid": str(thread)})
    r = c.goi("reaction", "/api/group/reaction" if nhom else "/api/message/reaction", tham)
    return dict(phan_hoi(r), co_msg_id=bool(m["msg_id"]))


def trich(c, db, thread, nhom, cli):
    m = db.tin_moi_nhat(thread)
    if not m or not m["cli"]:
        return dict(ket_qua="loi", ma_loi="chua_co_tin_moi_nhat")
    tham = dict(message="tra loi thu", clientId=cli, ttl=0, qmsgOwner=m["uid"], qmsgId=m["msg_id"], qmsgCliId=m["cli"], qmsgType=1,
                qmsgTs=m["gio"], qmsg=m["chu"], qmsgTTL=0)
    tham.update({"visibility": 0, "grid": str(thread)} if nhom else {"imei": "{imei}", "toid": str(thread)})
    r = c.goi("group" if nhom else "chat", "/api/group/quote" if nhom else "/api/message/quote", tham)
    return dict(phan_hoi(r), co_msg_id=True)


def anh(c, thread, nhom, cli):
    png = anh_png_nho()
    nhan = {"grid": str(thread)} if nhom else {"toid": str(thread)}
    tham = dict(totalChunk=1, fileName="thu.png", clientId=cli, totalSize=len(png), imei="{imei}", isE2EE=0, jxl=0, chunkId=1, **nhan)
    kieu = "group" if nhom else "message"
    up = c.goi("file", f"/api/{kieu}/photo_original/upload", tham, tep={"b64": base64.b64encode(png).decode(), "ten": "thu.png"},
               query={"type": "11" if nhom else "2"})
    d = ((up.get("du_lieu") or {}).get("data") or {}) if isinstance(up, dict) else {}
    if not d.get("photoId") or not d.get("normalUrl"):
        return dict(phan_hoi(up), ket_qua="loi", ma_loi=(phan_hoi(up)["ma_loi"] or "upload_khong_co_photoId"))
    gui = dict(photoId=d["photoId"], clientId=str(cli + 1), desc="", width=64, height=64, rawUrl=d["normalUrl"], hdUrl=d.get("hdUrl"),
               thumbUrl=d.get("thumbUrl"), hdSize=str(len(png)), zsource=-1, ttl=0, **nhan)
    gui.update({"oriUrl": d["normalUrl"]} if nhom else {"normalUrl": d["normalUrl"]})
    gui = {k: v for k, v in gui.items() if v is not None}
    return dict(phan_hoi(c.goi("file", f"/api/{kieu}/photo_original/send", gui)), co_msg_id=True)


def chay(phep, thread, c, db, env, dong_ho, gio_cho=CHO_GIAY):
    """Trả dict một dòng. Không đúng ZALOBOT_THREAD_THU thì từ chối TRƯỚC khi chạm vào cầu."""
    if phep not in PHEP or not duoc_phep(thread, env):
        return {"phep": str(phep)[:12], "thread": che(thread), "ket_qua": "tu_choi", "ma_loi": "khong_dung_thread_thu", "co_msg_id": False}
    kq = {"phep": phep, "thread": che(thread)}
    try:
        if phep == "gui_ma":
            kq.update(gui_ma(c, db, thread, dong_ho, gio_cho))
        else:
            nhom = la_nhom(c, thread)
            cli = so_tin.CapId(int(db.kv_lay("cli_cuoi", "0") or 0), dong_ho).cap()
            db.kv_dat("cli_cuoi", cli + 1)
            lam = {"tim": lambda: tim(c, db, thread, nhom), "trich": lambda: trich(c, db, thread, nhom, cli),
                   "anh": lambda: anh(c, thread, nhom, cli)}
            kq.update(lam[phep]())
    except Exception as e:  # noqa: BLE001 - phép đo hỏng thì ghi lỗi, không văng
        kq.update(ket_qua="loi", ma_loi=type(e).__name__, co_msg_id=False)
    return kq


def ghi_ket_qua(duong, kq, thoi_gian):
    """Nối một dòng vào tệp ghi (quyền 600). Không có chữ tin, uid thô, khoá."""
    cu = duong.read_text(encoding="utf-8") if duong.exists() else "# Kết quả đo thăm dò\n\n"
    chung.ghi_bi_mat(duong, cu + f"- {thoi_gian} `{json.dumps(kq, ensure_ascii=False, sort_keys=True)}`\n")
