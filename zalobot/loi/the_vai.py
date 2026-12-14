"""Đợt 17-2: màn Nhóm "Thẻ vai của bot" sửa thẻ ngay trên màn.

Thẻ LUÔN theo tên tệp (the/<thread>.md, mọi chat riêng dùng chung the/rieng.md như luat.tim_the). Máy đọc thẻ ra các ô
(vai, năng lực, kỹ năng, đối tượng theo thành viên, ngoại lệ riêng); Lưu chỉ thay ĐÚNG dòng/mục đã đổi, mọi byte khác giữ nguyên,
rồi ghi qua đường ghi luật sẵn có (app.luat_ghi: soát trước khi lưu, Lịch sử nguồn tay, Hoàn tác). Phiên claude giữ nguyên:
mã luật đổi A -> B là việc của nap_luat (đợt 16).

Thành viên lấy từ group_members_info (app.ho_so_nhom). uid KHÔNG ra trang: mỗi thành viên có khoá k (băm uid, 12 ký tự) và tên che."""

import hashlib
import json
import logging
import re
import time

from zalobot.loi import luat

MODEL_CHON = ("", "sonnet", "opus", "haiku")  # "" = Mặc định (theo cài đặt); bot tự dùng bản mới nhất của từng loại
TOI_DA_NGOAI_LE, TOI_DA_CHU_DONG = 50, 300
_NHAN = re.compile(r"^(\s*[-*]\s*)\*\*(.+?):?\*\*:?\s*(.*)$")
_TV = re.compile(r"(D\d+(?:\.\d+)?)\s*·\s*(.*?)\s*\(uid (\d{3,30})\)")


def che(uid):
    s = str(uid or "")
    return s[:2] + "…" + s[-3:] if len(s) > 6 else "…"


def khoa_tv(uid):
    return hashlib.sha256(("tv:" + str(uid)).encode()).hexdigest()[:12]


def duong_the(goc, thread, loai):
    """Đường thẻ theo tên tệp của nơi này (có thể chưa có tệp)."""
    return luat.tim_the(goc, thread, loai, "") or ("the/rieng.md" if loai == "rieng" else f"the/{thread}.md")


def _muc(L, ten):
    """(chỉ số dòng tiêu đề, chỉ số đầu thân, chỉ số hết thân) của mục `## n. <ten>` trong danh sách dòng (giữ đuôi dòng); None nếu thiếu."""
    dau = None
    for i, d in enumerate(L):
        if d.startswith("## "):
            if dau is not None:
                return dau, dau + 1, i
            if re.match(rf"##\s*(\d+\.\s*)?{re.escape(ten)}", d, re.I):
                dau = i
    return (dau, dau + 1, len(L)) if dau is not None else None


def _nhan(d):
    m = _NHAN.match(d.rstrip("\r\n"))
    return (m.group(2).strip().lower(), m.group(3).strip()) if m else ("", "")


def chon(goc):
    """Danh sách chọn từ bảng: vai (chỉ tên), năng lực (mã · tên), kỹ năng (mã · tên), đối tượng (mã · tên)."""
    n = luat._noi_dung(goc)
    bang = lambda t: [o for _, _d, o in luat._bang(n.get(t, ""))[1] if o and o[0]]  # noqa: E731
    tep = luat.cac_tep(goc)
    nl = [{"ma": f.rsplit("/", 1)[-1][:-3], "ten": luat._tieu_de(goc, f), "duong": f} for f in tep if luat.danh_muc_cua(f) == "nang-luc"]
    kn_tep = {luat._ma_muc(f, "ky-nang"): f for f in tep if luat.danh_muc_cua(f) == "ky-nang"}
    # NK-83: thẻ ghi nhiều vai trên một dòng "- **Vai:** A, B" (tách theo ", ") nên tên vai có dấu phẩy không chọn được
    return {"vai": [x for x in dict.fromkeys(o[0] for o in bang("03-bang-vai")) if "," not in x],
            "nang_luc": nl,
            "ky_nang": [{"ma": o[0], "ten": o[1] if len(o) > 1 else "", "duong": kn_tep.get(o[0], "")} for o in bang("05-bang-ky-nang")],
            "doi_tuong": [{"ma": o[0], "ten": o[1] if len(o) > 1 else ""} for o in bang("04-bang-doi-tuong")]}


def tach(chu, ch):
    """Các ô của thẻ: {vai, nang_luc:[đường], ky_nang:[mã], doi_tuong:{uid: mã}, doi_tuong_chu, ngoai_le:[dòng], ghi_chu}."""
    L = chu.splitlines(keepends=True)
    ra = {"vai": "", "nang_luc": [], "ky_nang": [], "doi_tuong": {}, "doi_tuong_chu": "", "chay_quy_trinh": "", "ngoai_le": [], "ghi_chu": ""}
    m = _muc(L, "Vai")
    nl_chu, kn_chu, rieng = "", "", []
    if m:
        for d in L[m[1]:m[2]]:
            nhan, gt = _nhan(d)
            if nhan == "vai":
                ra["vai"] = gt
            elif nhan.startswith("năng lực"):  # cũ: "Năng lực · kỹ năng" một dòng; mới: hai dòng
                nl_chu += " " + gt
                if "kỹ năng" in nhan:
                    kn_chu += " " + gt
            elif nhan.startswith("kỹ năng"):
                kn_chu += " " + gt
            elif nhan.startswith("đối tượng"):
                ra["doi_tuong_chu"] = gt
                ra["doi_tuong"] = {u: ma for ma, _t, u in _TV.findall(gt)}
            elif d.strip():
                rieng.append(d.strip())
    ra["ghi_chu"] = "\n".join(rieng)
    co_kn = {k["ma"] for k in ch["ky_nang"]}
    ra["ky_nang"] = list(dict.fromkeys(a + b for a, b in luat.MA_KY_NANG.findall(kn_chu) if a + b in co_kn))
    ra["nang_luc"] = [x["duong"] for x in ch["nang_luc"]
                      if re.search(rf"(?<![\w-]){re.escape(x['ma'])}(?![\w-])", nl_chu) or (x["ten"] and x["ten"] in nl_chu)]
    m = _muc(L, "Chạy quy trình")
    if m:
        ra["chay_quy_trinh"] = "".join(L[m[1]:m[2]]).strip()
    m = _muc(L, "Ngoại lệ riêng")
    if m:
        ra["ngoai_le"] = [d.strip()[2:].strip() for d in L[m[1]:m[2]] if d.lstrip().startswith("- ") and not d.lstrip().startswith("- (không có)")]
    return ra


def thanh_vien(app, thread):
    """[{k, ten, che}] từ group_members_info; Zalo lỗi hay không có hàm thì []. Kèm map k -> uid (chỉ trong máy).

    NK-0103: bỏ uid của chính nick bot (tin bot gửi trong thread cũng nằm trong bảng tin với uid = bot_uid) để màn Thẻ vai
    không liệt kê nick bot như một thành viên; uid "thu-may" (tin thử máy) GIỮ để còn đo vai. bot_uid rỗng/chưa đăng nhập thì không lọc."""
    try:
        ds = json.loads(app.ho_so_nhom(thread))
    except Exception as e:  # noqa: BLE001 - không có thành viên thì vẫn sửa được các ô khác
        logging.getLogger("the_vai").warning("ho_so_nhom loi: %s", type(e).__name__)
        ds = []
    ra, map_ = [], {}
    for p in ds:
        u = str(p.get("id") or "")
        if not u or u == str(getattr(app, "bot_uid", "") or ""):  # NK-0103: nick bot không phải thành viên để chọn vai
            continue
        k = khoa_tv(u)
        map_[k] = u
        ra.append({"k": k, "ten": (p.get("displayName") or p.get("zaloName") or "")[:80], "che": che(u)})
    return ra, map_


def xem(app, thread):
    """GET /api/the-vai?thread=: dữ liệu form. (mã HTTP, kết quả)."""
    if thread not in app.thread_biet():
        return 404, {"loi": "thread lạ"}
    goc = luat.goc_luat(app.thu_muc)
    if not luat.dang_dung(goc):
        return 409, {"loi": "chưa có bộ luật"}
    o = app.cau_hinh_nhom(thread)
    duong = duong_the(goc, thread, o["loai"])
    chu = luat.doc_tep(goc, duong)
    ch = chon(goc)
    o_the = tach(chu or "", ch)
    tv, map_ = thanh_vien(app, thread)
    nguoc = {u: k for k, u in map_.items()}
    o_the["doi_tuong"] = {nguoc[u]: ma for u, ma in o_the["doi_tuong"].items() if u in nguoc}  # chỉ khoá, không uid
    return 200, {"duong": duong, "co_tep": chu is not None, "ma": hashlib.sha256(chu.encode("utf-8")).hexdigest() if chu is not None else "",
                 "the": o_the, "chon": ch, "thanh_vien": tv, "model": o["model"] or "", "model_chon": list(MODEL_CHON),
                 "vai_cu": bool((o["vai"] or "").strip()) and chu is None}


def _thay_dong(L, m, nhan_bat, moi):
    """Trong thân mục m: thay các dòng có nhãn khớp nhan_bat(nhan) bằng `moi` (danh sách dòng có đuôi), ở chỗ dòng đầu tiên khớp.
    Không có dòng nào khớp: chèn sau dòng nhãn cuối (hoặc đầu thân)."""
    vi_tri = [i for i in range(m[1], m[2]) if nhan_bat(_nhan(L[i])[0])]
    if vi_tri:
        for i in reversed(vi_tri[1:]):
            del L[i]
        L[vi_tri[0]:vi_tri[0] + 1] = moi
        return
    nhan_cuoi = [i for i in range(m[1], m[2]) if _nhan(L[i])[0]]
    chen = nhan_cuoi[-1] + 1 if nhan_cuoi else m[1]
    L[chen:chen] = moi


def ghep_the(chu, cu, moi, ch, ten_tv, eol="\n"):
    """Chữ thẻ mới: chỉ dòng/mục có ô đổi mới bị thay. cu/moi: dict ô như tach (doi_tuong: {uid: mã}); ten_tv: {uid: tên hiển thị}."""
    L = chu.splitlines(keepends=True)
    if L and not L[-1].endswith(("\n", "\r")):
        L[-1] += eol
    ten_nl = {x["duong"]: x for x in ch["nang_luc"]}
    ten_kn = {x["ma"]: x for x in ch["ky_nang"]}
    ten_dt = {x["ma"]: x["ten"] for x in ch["doi_tuong"]}
    m = lambda: _muc(L, "Vai")  # noqa: E731 - tính lại sau mỗi lần thay
    if (moi["vai"] != cu["vai"] or moi["nang_luc"] != cu["nang_luc"] or moi["ky_nang"] != cu["ky_nang"]
            or moi["doi_tuong"] != cu["doi_tuong"]) and m():
        mm = m()
        for i in reversed(range(mm[1], mm[2])):  # khuôn trống của thẻ mới: bỏ dòng giữ chỗ
            if L[i].strip() in ("(chưa có)", "Khuôn: tên vai lấy từ bảng vai."):
                del L[i]
    if moi["vai"] != cu["vai"] and m():
        _thay_dong(L, m(), lambda n: n == "vai", [f"- **Vai:** {moi['vai']}{eol}"] if moi["vai"] else [])
    if (moi["nang_luc"] != cu["nang_luc"] or moi["ky_nang"] != cu["ky_nang"]) and m():
        nl = ", ".join(f"{ten_nl[d]['ma']} · {ten_nl[d]['ten']}" for d in moi["nang_luc"] if d in ten_nl)
        kn = ", ".join(f"{k} · {ten_kn[k]['ten']}" if ten_kn[k]["ten"] else k for k in moi["ky_nang"] if k in ten_kn)
        dong = ([f"- **Năng lực:** {nl}{eol}"] if nl else []) + ([f"- **Kỹ năng:** {kn}{eol}"] if kn else [])
        _thay_dong(L, m(), lambda n: n.startswith("năng lực") or n.startswith("kỹ năng"), dong)
    if moi["doi_tuong"] != cu["doi_tuong"] and m():
        dt = "; ".join(f"{ma} · {ten_dt.get(ma, '')} · {ten_tv.get(u, '') or 'thành viên'} (uid {u})" for u, ma in moi["doi_tuong"].items() if ma)
        _thay_dong(L, m(), lambda n: n.startswith("đối tượng"), [f"- **Đối tượng:** {dt}{eol}"] if dt else [])
    if moi["chay_quy_trinh"] != cu["chay_quy_trinh"]:
        mm = _muc(L, "Chạy quy trình")
        if mm:
            than = L[mm[1]:mm[2]]
            trong_cuoi = len(than) - max((i + 1 for i, d in enumerate(than) if d.strip()), default=0)
            dong = [d + eol for d in moi["chay_quy_trinh"].splitlines()] or [f"(chưa có){eol}"]
            L[mm[1]:mm[2]] = [("  " + d) if d.startswith("#") else d for d in dong] + [eol] * trong_cuoi  # chữ không được thành tiêu đề mục
    if moi["ngoai_le"] != cu["ngoai_le"]:
        mm = _muc(L, "Ngoại lệ riêng")
        if mm:
            than = L[mm[1]:mm[2]]
            giu = [d for d in than if d.strip() and not d.lstrip().startswith("- ")]
            trong_cuoi = len(than) - max((i + 1 for i, d in enumerate(than) if d.strip()), default=0)  # dòng trống trước mục sau: giữ
            moi_dong = [f"- {x}{eol}" for x in moi["ngoai_le"]] or [f"- (không có){eol}"]
            L[mm[1]:mm[2]] = giu + moi_dong + [eol] * trong_cuoi
    return "".join(L)


def _sach_dong(x):
    return isinstance(x, str) and 0 < len(x.strip()) <= TOI_DA_CHU_DONG and x.isprintable()


def ghi(app, b, bay_gio=time.time):
    """POST /api/the-vai {thread, ma_cu, vai, nang_luc, ky_nang, doi_tuong:{k: mã}, ngoai_le:[dòng], model}. (mã HTTP, kết quả).
    Thẻ: qua app.luat_ghi (409 khi tệp đổi từ lúc mở; soát lỗi mới thì giữ bản cũ). Model: qua app.dat_nhom (Lịch sử như cũ)."""
    thread = b.get("thread")
    if not isinstance(thread, str) or thread not in app.thread_biet():
        return 404, {"loi": "thread lạ"}
    goc = luat.goc_luat(app.thu_muc)
    if not luat.dang_dung(goc):
        return 409, {"loi": "chưa có bộ luật"}
    o = app.cau_hinh_nhom(thread)
    ch = chon(goc)
    duong = duong_the(goc, thread, o["loai"])
    chu = luat.doc_tep(goc, duong)
    cu = tach(chu or "", ch)
    vai, nl, kn, dt, ng, model = (b.get(k) for k in ("vai", "nang_luc", "ky_nang", "doi_tuong", "ngoai_le", "model"))
    qt = b.get("chay_quy_trinh", cu["chay_quy_trinh"])
    if not isinstance(qt, str) or len(qt) > 4000 or "\0" in qt:
        return 400, {"loi": "chạy quy trình không hợp lệ"}
    chuan = lambda x: "\n".join(d.rstrip() for d in x.replace("\r\n", "\n").strip().splitlines())  # noqa: E731
    qt = cu["chay_quy_trinh"] if chuan(qt) == chuan(cu["chay_quy_trinh"]) else chuan(qt)
    if isinstance(vai, list) and any(isinstance(x, str) and "," in x for x in vai):
        return 400, {"loi": "tên vai không được có dấu phẩy"}  # NK-83: một dòng "- **Vai:** A, B" tách theo ", " -> tên có phẩy ghi vào là đọc lại sai
    if isinstance(vai, list) and all(isinstance(x, str) for x in vai):
        # nhiều vai: một dòng "- **Vai:** A, B" (ghep chọn dòng bảng vai theo từng tên);
        # bỏ ô rỗng để không ghi ra "A, " hay ", A" khi màn gửi kèm ô chưa chọn
        vai = ", ".join(x.strip() for x in vai if x.strip())
    cu_vai = [x for x in cu["vai"].split(", ") if x]
    if not isinstance(vai, str) or len(vai) > 200 or "\n" in vai or any(x not in ch["vai"] and x not in cu_vai for x in vai.split(", ") if x):
        return 400, {"loi": "vai phải chọn từ bảng vai"}
    if not isinstance(nl, list) or any(x not in {y["duong"] for y in ch["nang_luc"]} for x in nl):
        return 400, {"loi": "năng lực lạ"}
    if not isinstance(kn, list) or any(x not in {y["ma"] for y in ch["ky_nang"]} for x in kn):
        return 400, {"loi": "kỹ năng lạ"}
    tv, map_ = thanh_vien(app, thread)
    ma_dt = {y["ma"] for y in ch["doi_tuong"]}
    if not isinstance(dt, dict) or any(k not in map_ or (v and v not in ma_dt) for k, v in dt.items()):
        return 400, {"loi": "đối tượng lạ"}
    if not isinstance(ng, list) or len(ng) > TOI_DA_NGOAI_LE or not all(_sach_dong(x) for x in ng):
        return 400, {"loi": "ngoại lệ không hợp lệ"}
    if model not in MODEL_CHON:
        return 400, {"loi": "model"}
    hom_nay = time.strftime("%d/%m", time.localtime(bay_gio()))
    ng = [x.strip() if x.strip() in cu["ngoai_le"] or luat.DUOI_NGOAI_LE.search(x.strip()) else f"{x.strip()} · admin · {hom_nay}" for x in ng]
    ten_tv = {map_[t["k"]]: t["ten"] for t in tv}
    dt_uid = dict(cu["doi_tuong"])  # thành viên không còn trong danh sách: giữ dòng cũ
    for k, v in dt.items():
        dt_uid[map_[k]] = v
    dt_uid = {u: v for u, v in dt_uid.items() if v}
    moi = {"vai": vai, "nang_luc": [x for x in dict.fromkeys(nl)], "ky_nang": list(dict.fromkeys(kn)), "doi_tuong": dt_uid, "ngoai_le": ng,
           "chay_quy_trinh": qt}
    so = lambda d: {**d, "nang_luc": sorted(d["nang_luc"]), "ky_nang": sorted(d["ky_nang"])}  # noqa: E731 - thứ tự chọn không phải thay đổi
    if so(moi) == so({k: cu[k] for k in moi}):
        moi = {k: cu[k] for k in moi}
    goc_chu = chu if chu is not None else luat.chu_the(o["ten"] or app.ten_tu_tin(thread), o["vai"] or "")  # câu 3a: dồn ô vai cũ vào thẻ mới
    cu_tach = tach(goc_chu, ch) if chu is None else cu
    eol = "\r\n" if "\r\n" in (chu or "") else "\n"
    moi_chu = ghep_the(goc_chu, cu_tach, moi, ch, ten_tv, eol)
    kq = {"ok": True, "duong": duong, "doi_the": False}
    if moi_chu != (chu or None):
        ma, r = app.luat_ghi({"duong": duong, "noi_dung": moi_chu, "ma_cu": b.get("ma_cu") if isinstance(b.get("ma_cu"), str) else "-"})
        if ma != 200:
            return ma, r
        kq["doi_the"] = r.get("doi", True)
    if model != (o["model"] or ""):
        ma, r = app.dat_nhom(thread, {"model": model})
        if ma != 200:
            return ma, r
    if o.get("the"):  # câu 2a: thẻ luôn theo tên tệp; nơi còn gắn thẻ khác thì bỏ gắn (Lịch sử ghi như mọi lần đổi nhóm)
        app.dat_nhom(thread, {"the": ""})
    return 200, kq


# ---- 17-2 ý 14: lô có tin thử máy (uid thu-may, msg_id thu-<số>) gắn nhãn "thử" ở màn Nhật ký. Chỉ đọc lo.msg_ids, không đổi schema.
def la_tin_thu(msg_id, uid=""):
    return uid == "thu-may" or (isinstance(msg_id, str) and re.fullmatch(r"thu-\d+", msg_id) is not None)


def gan_nhan_thu(db, kq):
    """Thêm "thu": True/False cho mỗi lô trong kết quả nhat_ky (dieu_hanh không sửa: gắn ở đây, may_chu gọi)."""
    ids = [int(l["id"]) for l in kq.get("lo", [])]
    thu = set()
    for i in range(0, len(ids), 500):
        phan = ids[i:i + 500]
        for r in db.cac_hang(f"SELECT id, msg_ids FROM lo WHERE id IN ({','.join('?' * len(phan))})", tuple(phan)):
            try:
                ms = json.loads(r["msg_ids"] or "[]")
            except ValueError:
                ms = []
            if any(la_tin_thu(m) for m in ms if isinstance(m, str)):
                thu.add(int(r["id"]))
    for l in kq.get("lo", []):
        l["thu"] = int(l["id"]) in thu
    return kq
