"""Cấu hình mỗi nhóm/chat riêng, lưu JSON trong kv của DB: loai, ten, nghe, phien (bat|tat), tick (mã quyền), model, vai."""

import json

RIENG = "@rieng"  # nơi ảo trong Lịch sử: thẻ dùng chung của mọi chat riêng
MAC_DINH = {"loai": "nhom", "ten": "", "nghe": False, "phien": "bat", "tick": ["tl"], "model": "", "vai": "", "the": ""}  # the: "" tự theo tên tệp, "-" không thẻ, hoặc đường thẻ trong bộ luật (chat riêng: dùng chung kv the_rieng)


def lay(db, thread):
    try:
        o = json.loads(db.kv_lay("nhom_" + str(thread), "{}"))
    except ValueError:
        o = {}
    o = {**MAC_DINH, **(o if isinstance(o, dict) else {})}
    if o["loai"] == "rieng":  # mọi chat riêng 1-1 dùng chung một thẻ
        o["the"] = db.kv_lay("the_rieng", "")
    return o


def dat(db, thread, **kw):
    o = {**lay(db, thread), **kw}
    if o["loai"] == "rieng":
        "the" in kw and db.kv_dat("the_rieng", kw["the"])
        o["the"] = ""  # không lưu theo từng chat riêng
    db.kv_dat("nhom_" + str(thread), json.dumps(o, ensure_ascii=False))
    return o


def bang_gom(db):
    """Bảng cho loi.gom: {thread: {loai, nghe, phien, quyen}} với quyền = bộ quyền lô."""
    from zalobot.loi import quyen

    r = db.cac_hang("SELECT khoa FROM kv WHERE khoa LIKE 'nhom\\_%' ESCAPE '\\'")
    out = {}
    for (k,) in r:
        t, o = k[5:], lay(db, k[5:])
        out[t] = {"loai": o["loai"], "nghe": bool(o["nghe"]), "phien": o["phien"], "quyen": quyen.bo_quyen_lo(o["tick"])[0]}
    return out
