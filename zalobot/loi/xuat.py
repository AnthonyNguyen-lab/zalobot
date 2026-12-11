"""Xuất bằng chứng che cho đo thật (mục 2.10): thread, uid thành mã giả nhất quán; chỉ thread thử có chữ."""

import hashlib
import json
import shutil
from pathlib import Path

from zalobot.loi import so_tin
from zalobot.nen import chung

SO_CHEP = ("so", "ghi-chu", "gui-ra")


def gia(x):
    return "g" + hashlib.sha256(str(x).encode()).hexdigest()[:10]


bam = so_tin.bam


def _ghi(ra, ten, dong):
    chung.ghi_bi_mat(ra / ten, "\n".join(json.dumps(d, ensure_ascii=False) for d in dong) + ("\n" if dong else ""))


def xuat(db, ra, thread_thu, thu_muc_du_lieu):
    """thread_thu: danh sách id thread thử theo thứ tự (thu1, thu2...)."""
    from zalobot.loi import nhom, quyen

    ra, nhan = chung.tao_thu_muc(ra), {str(t): "thu%d" % (i + 1) for i, t in enumerate(thread_thu)}

    def them(d, thread):
        d["thread"] = gia(thread)
        if str(thread) in nhan:
            d["thu"] = nhan[str(thread)]
        return d

    tin = []
    for r in db.cac_hang("SELECT * FROM tin ORDER BY gio"):
        d = them(dict(uid=gia(r["uid"]), msg_id=r["msg_id"], gio=r["gio"], chu_sha256=bam(r["chu"]), tay=r["tay"],
                      lay_lai=r["lay_lai"], nhan_dien=r["nhan_dien"]), r["thread"])
        if r["thread"] in nhan:
            d["chu"] = r["chu"]
        tin.append(d)
    _ghi(ra, "tin.jsonl", tin)
    lo = []
    for r in db.cac_hang("SELECT * FROM lo ORDER BY id"):
        lo.append(them(dict(id=r["id"], trang_thai=r["trang_thai"], ket_qua=r["ket_qua"], msg_ids=json.loads(r["msg_ids"] or "[]"),
                            tao=r["tao"], chay=r["chay"], xong=r["xong"], goi_luc=r["goi_luc"], mcp_dau=r["mcp_dau"],
                            tin_cuoi_gio=r["tin_cuoi_gio"], giay=r["giay"], quyen=json.loads(r["quyen"] or "[]"),
                            bo_quyen=json.loads(r["bo_quyen"] or "{}"), tu_choi=json.loads(r["tu_choi"] or "[]"), model=r["model"],
                            so_gui=r["so_gui"], duration_ms=r["duration_ms"], duration_api_ms=r["duration_api_ms"],
                            model_dung=r["model_dung"], model_usage=json.loads(r["model_usage"] or "null")), r["thread"]))
    _ghi(ra, "lo.jsonl", lo)
    sg = []
    for r in db.cac_hang("SELECT * FROM so_gui ORDER BY id"):
        d = them(dict(lo=r["lo"], cli=r["cli"], msg_id=r["msg_id"], trang_thai=r["trang_thai"], gio=r["gio"],
                      chu_sha256=r["chu_sha"] or bam(r["chu_chuan"]), nhan=r["nhan"]), r["thread"])
        if r["thread"] in nhan:
            d["chu"] = r["chu_chuan"]
        sg.append(d)
    _ghi(ra, "so_gui.jsonl", sg)
    ds = []
    for (k,) in db.cac_hang("SELECT khoa FROM kv WHERE khoa LIKE 'nhom\\_%' ESCAPE '\\' ORDER BY khoa"):
        t, o = k[5:], nhom.lay(db, k[5:])
        ds.append(them(dict(loai=o["loai"], nghe=bool(o["nghe"]), phien=o["phien"], quyen=quyen.bo_quyen_lo(o["tick"])[0]), t))
    chung.ghi_json(ra / "nhom.json", ds)
    a = db.kv_lay("admin_uid")
    ad = {"co": bool(a), "uid": gia(a) if a else None, "bot_uid_nap": db.kv_lay("bot_uid_nap") or None,
          "khoang_sot": json.loads(db.kv_lay("khoang_sot_json") or "[]")}
    r = db.hang("SELECT thread FROM tin WHERE uid=? AND thread IN (SELECT thread FROM tin WHERE loai='rieng') LIMIT 1", (a or "",))
    t_ad = r[0] if r else (str(a) if a else None)  # chat 1-1: thread id = uid người kia; tin mã có thể chưa lưu (chat riêng chưa bật)
    if t_ad in nhan:
        ad["thu"] = nhan[t_ad]
    chung.ghi_json(ra / "admin.json", ad)
    for t, ten in nhan.items():
        d = ra / ("so-" + ten)
        d.mkdir(exist_ok=True)
        for x in SO_CHEP:
            src = Path(thu_muc_du_lieu) / "nhom" / (db.kv_lay("thu_muc_" + t) or t) / x
            if src.is_dir():
                shutil.copytree(src, d / x, dirs_exist_ok=True)
        f = Path(thu_muc_du_lieu) / "nhom" / (db.kv_lay("thu_muc_" + t) or t) / "viec-do.md"
        if f.is_file():
            shutil.copy2(f, d / "viec-do.md")
