"""Cửa chạy duy nhất của ZaloBot. Các ca --thu chỉ phân tuyến vào hàm thật của gói zalobot."""

import base64
import json
import logging
import os
import shutil
import signal
import socket
import sys
import threading
import time
import uuid
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I bật -P: tự thêm thư mục của run.py
os.umask(0o077)

from zalobot import __version__  # noqa: E402
from zalobot.loi import media, admin, chay, db as kho, dieu_hanh, gom, im_tin, khoi, loc, mcp, mcp_may, may, nhom  # noqa: E402
from zalobot.loi import doi_ban, luat, quyen, so_tin, tuy_bien, vong, xuat  # noqa: E402
from zalobot.loi import kenh as kenh_bot  # noqa: E402
from zalobot.loi.may import don_tam  # noqa: E402
from zalobot.nao import claude  # noqa: E402
from zalobot.nen import chung, kenh, kiem_cai, trang_thai  # noqa: E402
from zalobot.web import may_chu  # noqa: E402
from zalobot.zalo import cau, dau_hieu, do_truong, luong, trinh_duyet  # noqa: E402


def mo_db(ten=None):
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    return kho.DB(thu_muc / (ten or "zalobot.db"))


def ca_chuan_hoa_khung(v):
    return {"tin": luong.doc_khung_thu(v["bot_uid"], v["khung"])}


def ca_luu_tin(v):
    db = mo_db("thu-" + uuid.uuid4().hex + ".db")
    db.dat_pham_vi(v["pham_vi"])
    for t in v["da_bat"]:
        db.bat_chat(t)
    vg = vong.Vong(db, cau.FakeBridge())
    for t in v["tin"]:
        vg.luu(dict(t))
    ra = {"luu": db.msg_id_co_chu(), "dem": db.dem_khong_luu()}
    db.dong()
    return ra


def ca_khop_tin_bot(v):
    ten, db = "thu-" + uuid.uuid4().hex + ".db", None
    db = mo_db(ten)
    so, ket_qua = so_tin.SoTin(db), []
    for e in v["su_kien"]:
        k = e["loai"]
        if k == "ghi_so":
            so.ghi_so(e["thread"], e["cli"], e["chu"], e["gio"])
        elif k == "gui_xong":
            so.gui_xong(e["cli"], e["trang_thai"], e.get("msg_id"))
        elif k == "khoi_dong_lai":
            db.dong()
            db = mo_db(ten)
            so = so_tin.SoTin(db)
        elif k == "tu_nick_bot":
            ket_qua.append(so.khop(e["thread"], e["chu"], e.get("cli"), e.get("msg_id"), e["gio"]))
    db.dong()
    return {"ket_qua": ket_qua}


def ca_cap_cli_msg_id(v):
    c = so_tin.CapId(v["lon_nhat_truoc"])
    return {"ids": [c.cap(ms) for ms in v["dong_ho"]]}


def ca_kiem_khung_kenh(v):
    k, ra = kenh.Kenh(v["the"]), []
    for b in v["khung"]:
        try:
            du = base64.b64decode(b)
        except ValueError:
            du = b""
        ok, dl = k.nhan(du)
        ra.append({"nhan": ok, "du_lieu": dl})
    return {"ket_qua": ra}


def ca_chia_tin(v):
    try:
        return {"phan": cau.chia_tin(v["chu"], v["gioi_han"])}
    except ValueError:
        return {"loi": "gioi_han"}


def ca_kiem_chuoi(v):
    return {"hop_le": dau_hieu.kiem_chuoi(v["loai"], v["chu"])}


def ca_chay_gia(v):
    db = mo_db("thu-" + uuid.uuid4().hex + ".db")
    db.dat_pham_vi(v["pham_vi"])
    cb = cau.FakeBridge(v["bot_uid"])
    cb.dat_phien(**v["bi_mat"])
    cb.nap_khung(v["khung"])
    vong.Vong(db, cb).chay(min(float(v["giay"]), 1.0), nghi_ms=0)
    n = db.so_tin()
    db.dong()
    return {"so_tin_luu": n}


def ca_bo_quyen_lo(v):
    q, bo = quyen.bo_quyen_lo(v["tick"])
    return {"quyen": q, "bo": bo}


def ca_lenh_claude(v):
    return {"argv": claude.lenh_claude(v["quyen"], v.get("session"), v["model"], v["cwd"], v["mcp_config"], v["he_thong"])}


def ca_gom_lo(v):
    return gom.chay_ca(v)


def ca_mcp_ep(v):
    return mcp.chay_ca(v)


def ca_admin_ma(v):
    return admin.chay_ca(v)


def ca_loc_tra_loi(v):
    return {"gui": loc.loc_tra_loi(v["cac_chu"], v.get("bi_mat", []), v.get("ma_khoi", ""))}


def ca_khoi_tin(v):
    kh, loi = khoi.khoi_tin(v["ma"], v["ten_nhom"], v["loai"], v.get("admin"), v["thanh_vien"], v["tin"], v["quyen"])
    return {"loi": loi} if loi else {"khoi": kh}


def ca_doc_ket_qua_nao(v):
    loai, session, _ = claude.doc_ket_qua_nao(v["stdout"], v.get("stderr", ""), v["ma_thoat"], v.get("het_gio", False))
    return {"ket_qua": loai, "session": session}


class CauMau(cau.FakeBridge):
    """Cầu giả cho ca giam_sat: mỗi mẫu đặt song / ket_noi / phien / mo_lai_loi."""

    mau = {}

    def alive(self):
        return self.mau["song"]

    def ket_noi(self):
        return self.mau["ket_noi"]

    def phien(self, uid_da_biet=""):
        return self.mau["phien"]

    def reopen(self):
        if self.mau.get("mo_lai_loi"):
            raise OSError("mo lai loi")
        return True


def ca_nap_mau(v):
    """Ghi dữ liệu mẫu vào DB thật (cho ca web): admin, nhóm, tin, lô."""
    db = mo_db()
    if v.get("admin"):
        db.kv_dat("admin_uid", v["admin"]["uid"])
        db.kv_dat("admin_ten", v["admin"]["ten"])
    for t in v.get("thread", []):
        db.bat_chat(t["thread"], t["nghe"], t["loai"], t["ten"])
        nhom.dat(db, t["thread"], loai=t["loai"], ten=t["ten"], nghe=t["nghe"], phien=t["phien"], tick=list(t["quyen"]))
    for t in v.get("tin", []):
        db.luu_tin({"msg_id": t["msg_id"], "thread": t["thread"], "uid": t["uid"], "ten": "", "chu": t["chu"], "gio": t["gio"],
                    "loai": "nhom"})
    for lo in v.get("lo", []):
        i = db.them_lo(lo["thread"], [], lo["bat_dau"], lo["bat_dau"], ["tl"], {}, "sonnet")
        if lo["trang_thai"] != "injected":
            tc = [{"cong_cu": "send", "ly_do": "ngoai_quyen"}] * int(lo.get("tu_choi") or 0)
            db.xong_lo(i, lo["ket_qua"], lo["bat_dau"] + lo["giay"], lo["giay"], tc)
    db.dong()
    return {"ok": True}


def ca_im_tin(v):
    return im_tin.chay_ca(v)


def ca_loc_email(v):
    email = email_claude()
    return {"gui": loc.loc_tra_loi(v["cac_chu"], [email] if email else [], "")}


def ca_giam_sat(v):
    d = Path(os.environ.get("ZALOBOT_DU_LIEU") or ".")
    db, dong, cb = mo_db("thu-" + uuid.uuid4().hex + ".db"), [float(v["bat_dau"])], CauMau()
    if v.get("dau_song_cu"):
        db.kv_dat("dau_song", int(v["dau_song_cu"]))
    bot = chay.Bot(db, cb, trang_thai.TrangThai(d / ("STATUS-" + uuid.uuid4().hex)), lambda: dong[0])
    buoc = []
    for m in v["mau"]:
        dong[0], cb.mau = float(m["t"]), m
        buoc.append(bot.kiem_tra())
    return {"buoc": buoc, "khoang": bot.cac_khoang}


def ca_chay_nao_gia(v):
    """Bộ não Claude thật (nao.claude) với ZALOBOT_CLAUDE do bộ chấm đặt: lõi dựng LoVao, không biết đây là claude giả."""
    import tempfile

    from zalobot.nao.giao_dien import LoVao

    d = Path(tempfile.mkdtemp(prefix="zb-nao-"))
    kq = claude.Claude().chay_lo(LoVao(khoi=v["khoi"], cwd=str(d), quyen=tuple(v["quyen"]), session=v.get("session"), model=v["model"],
                                       mcp_config=str(d / "mcp.json"), he_thong=str(d / "he-thong.md"), han_gio=int(v.get("gio") or 20),
                                       ma_lo="L" + uuid.uuid4().hex[:8]))
    return {"ket_qua": kq.loai, "session": kq.session, "tu_choi": kq.tu_choi, "loi": kq.loi or None}


def email_claude():
    """Email tài khoản Claude lấy từ `<claude> auth status` thật, nạp vào bí mật của lớp lọc."""
    import subprocess

    try:
        r = subprocess.run([claude.lenh(), "auth", "status"], capture_output=True, timeout=30, env=claude.moi_truong())
        return json.loads(r.stdout.decode("utf-8", "replace")).get("email") or ""
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):  # chưa cài claude: bot vẫn chạy, web báo chưa đăng nhập
        return ""


def ca_chay_lo_that(v):
    """Bộ não Claude thật + server MCP thật (run.py mcp qua nen.kenh) + tầng gửi giả, cho một lô."""
    import tempfile

    from zalobot.nao.giao_dien import LoVao

    thread, email = Path(v["cwd"]).name, email_claude()
    tram = kenh_bot.Tram(mo_db("thu-" + uuid.uuid4().hex + ".db"), lambda *a: None, [email] if email else [])
    duong, dung = kenh_bot.bat_may_chu(tram)
    tam = Path(tempfile.mkdtemp(prefix="zb-lo-"))
    ht = chung.ghi_bi_mat(tam / "he-thong.md", v["he_thong"])
    cfg = kenh_bot.tep_mcp(str(tam), duong, tram.the_kenh, tram.mo_lo(1, thread, v["quyen"]), may.RUN_PY)
    try:
        kq = claude.Claude().chay_lo(LoVao(khoi=v["khoi"], cwd=v["cwd"], quyen=tuple(v["quyen"]), model=v["model"], mcp_config=cfg,
                                           he_thong=str(ht), han_gio=int(v.get("gio") or 150), ma_lo="L" + uuid.uuid4().hex[:8]))
    finally:
        tong = tram.dong_lo(1)
        dung.set()
    return {"ket_qua": kq.loai, "ket_qua_chu": kq.chu, "gui": [g["chu"] for g in tong["gui"]],
            "tu_choi": kq.tu_choi + [{"cong_cu": x} for x in tong["tu_choi"]]}


def dung_may(gom_giay, thread, tick=("tl",), model="haiku", dua_tin=True):
    """DB + cấu hình nhóm + bộ máy lô (Claude thật hoặc ZALOBOT_CLAUDE) + vòng lưu tin; tầng gửi giả ghi vào danh sách."""
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    db, da_gui = mo_db("thu-" + uuid.uuid4().hex + ".db"), []
    email = email_claude()
    m = may.May(db, claude.Claude(), thu_muc, lambda th, chu, q: da_gui.append({"thread": th, "chu": chu}), [email] if email else [],
                gom_giay, model_mac_dinh=model)
    for th in thread:
        db.bat_chat(th, True, "nhom", "Nhóm " + th)
        nhom.dat(db, th, loai="nhom", ten="Nhóm " + th, nghe=True, phien="bat", tick=list(tick), model=model)
    m.mo(time.time() - 5, "uid-admin-thu", "uid-bot-thu")
    return m, vong.Vong(db, None, None, sau_luu=m.tin), da_gui


def ca_chay_tran(v):
    """Vòng thật: tin vào qua Vong.luu, gom lô, nao.claude (ZALOBOT_CLAUDE = giả), tầng gửi giả; tới het thì dừng."""
    m, vg, _ = dung_may(v["gom_giay"], v["thread"])
    t0, tin, i = time.time(), sorted(v["tin"], key=lambda x: x["t"]), 0
    while time.time() - t0 < v["het"]:
        while i < len(tin) and tin[i]["t"] <= time.time() - t0:
            vg.luu({"msg_id": "m%d" % i, "thread": tin[i]["thread"], "uid": "uid-thanh-vien", "ten": "An", "chu": "xin chao %d" % i,
                    "gio": int(time.time() * 1000), "loai": "nhom"})
            i += 1
        m.cl.buoc()
        time.sleep(0.1)
    xong = [{"thread": c["thread"], "ket_qua": c["loai"]} for c in list(m.cl.chi_tiet)]
    m.dong()
    return {"lo": xong}


def ca_chay_dui(v):
    """Tin giả lập vào nhóm Trợ lý (tl, so, tc) qua đường thật tới lô, bộ não thật, MCP, lọc, tầng gửi giả."""
    m, vg, da_gui = dung_may(2, [v["nhom"]], ("tl", "so", "tc"), v.get("model") or "haiku")
    for i, t in enumerate(v["tin"]):
        vg.luu({"msg_id": "d%d" % i, "thread": v["nhom"], "uid": t["uid"], "ten": t.get("ten", ""), "chu": t["chu"],
                "gio": int(time.time() * 1000) + i, "loai": "nhom"})
    han = time.time() + 280
    while time.time() < han and not (m.cl.chi_tiet and not m.cl.gom.cho and not m.cl.gom.dang_chay):
        m.cl.buoc()
        time.sleep(0.2)
    lo = [{"ket_qua": c["ket_qua"], "gui": c["gui"], "tu_choi": c["tu_choi"]} for c in m.cl.chi_tiet]
    chu = "\n".join(c["chu"] for c in m.cl.chi_tiet)
    m.dong()
    return {"lo": lo, "ket_qua_chu": chu}


def hanh_dong(app, vg, x, v):
    lam = x["lam"]
    if lam in ("dung", "bo_dung"):
        app.dung(lam == "dung")
    elif lam in ("mo_phien", "dong_phien"):  # đúng đường web: POST /api/phien/<thread>/mo|dong
        ma, _ = app.phien(v["phien"]["thread"], lam[:-6], {})
        lam == "mo_phien" and v["phien"].update(mo=ma)
    elif lam == "tat_phien":
        app.dat_nhom(v["thread"][0]["thread"], {"phien": "tat"})
    elif lam == "doi_admin":  # đúng đường web: sinh mã mới -> người mới nhắn mã ở chat riêng của họ -> admin xác nhận
        vg.luu({"msg_id": "ma-moi", "thread": x["thread"], "uid": x["uid"], "ten": "Moi", "chu": app.sinh_ma()["ma"],
                "gio": int(time.time() * 1000) + 50, "loai": "rieng"})
        app.xac_nhan({"id_ung_vien": app.uv["id"], "ten_admin": "Mới"})


def dong_gui(g):
    """Một lệnh ra Zalo của cầu giả -> khoá hợp đồng: tin chữ (quote nếu có), tệp (tep), hành động (hd + muc)."""
    ex = g[-1] if isinstance(g[-1], dict) else {}
    return {"thread": g[0], "chu": g[1], "la_nhom": g[2], **({"tep": g[4]} if len(g) > 4 and isinstance(g[4], str) else {}),
            **({"quote": ex["quote"]} if "quote" in ex else {}), **({"hd": ex["hd"], "muc": ex["muc"]} if "hd" in ex else {})}


def ca_chay_bot(v):
    """Đường chạy thật của bot: tin vào Vong.luu -> DieuHanh.truoc_luu/sau_luu -> May/ChayLo -> nao.claude (ZALOBOT_CLAUDE) -> server MCP
    thật -> lọc -> tầng gửi GIẢ ghi mọi lệnh gửi (kể cả tin báo admin); DieuHanh.nhip mỗi vòng. Chỉ giả tệp claude và tầng gửi."""
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    db, bot_uid, admin = mo_db("thu-" + uuid.uuid4().hex + ".db"), "uid-bot-thu", "uid-admin-thu"
    db.kv_dat("bot_uid", bot_uid)
    db.kv_dat("claude_dang_nhap", "1")
    v.get("dung_truoc") and db.kv_dat("dung", "1")  # khởi động lại khi lần chạy trước còn đang Dừng khẩn cấp
    tt = trang_thai.TrangThai(thu_muc / "STATUS")
    tt.dat(ket_noi="song", phien="dang_nhap")
    cb = cau.FakeBridge(bot_uid)
    cb.dui_lai = False
    nao = claude.Claude(so_ghi=thu_muc / "tien-trinh-claude.json")
    email = email_claude()
    app = dieu_hanh.DieuHanh(db, cb, nao, thu_muc, tt, gom_giay=v.get("gom_giay", 30), bi_mat=[email] if email else [],
                             lay_tep=lambda link, f: media.lay_that(link, f, them=("127.0.0.1",)))  # đường tải thật; chỉ mở thêm loopback
    dem = {"goi_nao": 0, "tao_mcp": 0}
    nao_chay, mcp_tao = nao.chay_lo, app.may.cl.tao_mcp
    app.may.cl.han_gio = v.get("han_lo") or app.may.cl.han_gio  # hạn mỗi lô (giây) đi qua ChayLo -> LoVao.han_gio như thật
    nao.chay_lo = lambda lo: dem.__setitem__("goi_nao", dem["goi_nao"] + 1) or nao_chay(lo)
    app.may.cl.tao_mcp = lambda *a, **k: dem.__setitem__("tao_mcp", dem["tao_mcp"] + 1) or mcp_tao(*a, **k)
    for x in v["thread"]:
        db.bat_chat(x["thread"], True, x.get("loai", "nhom"), "Nhóm " + x["thread"])
        nhom.dat(db, x["thread"], loai=x.get("loai", "nhom"), ten="Nhóm " + x["thread"], nghe=True, phien="bat", tick=list(x.get("tick") or ["tl"]))
    for x in v.get("hen_truoc", []):  # hẹn đã có từ lần chạy trước (bot tắt qua giờ): tre = số giây quá hạn
        db.chay("INSERT INTO hen(thread, gio, lap, noi_dung, uid, ke, trang_thai, tao) VALUES(?, '09:00', ?, ?, ?, ?, 'cho', ?)",
                (x["thread"], x.get("lap", "mot_lan"), x.get("noi_dung", "hen cu"), admin, time.time() - x.get("tre", 0), time.time() - 3600))
    "web_toan_quyen" in v and db.kv_dat("tro_ly_toan_quyen", "1" if v["web_toan_quyen"] else "0")  # 19-1: thiếu khoá thì giữ mặc định sản phẩm (bật)
    chat_web = sorted(v.get("chat_web") or [], key=lambda x: x["t"])  # 19: ô chat web, đi qua ĐÚNG hàm POST /api/agent/gui gọi
    vg = vong.Vong(db, cb, tt, sau_luu=app.sau_luu, truoc_luu=app.truoc_luu)
    # admin đặt đúng đường thật; chat riêng admin KHÔNG bật nghe (phạm vi da_bat mặc định), không nạp sẵn tin nào
    t0, tin, i, truoc = time.time(), sorted(v["tin"], key=lambda x: x["t"]), 0, None
    hd = [{"t": x["t"], "lam": "dung" if x["bat"] else "bo_dung"} for x in v.get("dung", [])]
    hd += [dict(v["doi_admin"], lam="doi_admin")] if v.get("doi_admin") else []
    hd += [{"t": v["tat_phien"], "lam": "tat_phien"}] if v.get("tat_phien") else []
    ph = v.get("phien")  # {"thread", "mo": giây mở, "dong": giây đóng (tuỳ chọn)}; nhóm đã có session từ trước
    if ph:
        db.kv_dat("session_" + ph["thread"], "S0")
        hd += [{"t": ph["mo"], "lam": "mo_phien"}] + ([{"t": ph["dong"], "lam": "dong_phien"}] if ph.get("dong") else [])
        dl = next((x["t"] for x in hd if x["lam"] == "dung"), None)
        ph["mo"], ph["tat"], ph["goi_nao_khi_dong"], ph["dung_luc"] = None, None, None, dl
    hd.sort(key=lambda x: x["t"])
    dat = v.get("dat_admin_luc", None if v.get("chua_admin") else 0)
    while time.time() - t0 < v["het"]:
        if dat is not None and time.time() - t0 >= dat:  # đặt admin đúng đường web: sinh mã -> admin nhắn mã ở chat riêng -> xác nhận
            dat, truoc = None, {"admin": app.state()["admin"], **dem}
            vg.luu({"msg_id": "ma0", "thread": v["thread_admin"], "uid": admin, "ten": "Admin", "chu": app.sinh_ma()["ma"],
                    "gio": int(time.time() * 1000) + 50, "loai": "rieng"})
            app.xac_nhan({"id_ung_vien": app.uv["id"], "ten_admin": "Quản trị"})
        while hd and hd[0]["t"] <= time.time() - t0:  # thao tác của admin trên web: Dừng, bỏ Dừng, tắt phiên, đổi admin
            hanh_dong(app, vg, hd.pop(0), v)
        while chat_web and chat_web[0]["t"] <= time.time() - t0:
            app.agent.gui({"chu": chat_web.pop(0)["chu"]})
        while i < len(tin) and tin[i]["t"] <= time.time() - t0:
            e = tin[i]
            if e.get("thu"):  # 17-0: phần tử {"thu": true} đi qua ĐÚNG hàm tin thử thật (cùng hàm --tin-thu gọi qua cổng 127.0.0.1)
                app.nhan_tin_thu(e["thread"], e.get("chu", ""), gui_that=bool(e.get("gui")))
            elif e.get("khung"):  # tin đính kèm: khung 521 giả đi qua bộ đọc thật (luong.chuan_hoa) rồi Vong.luu
                bd = luong.BoDoc(bot_uid)
                bd.xu_ly(json.dumps({"cmd": 521, "encrypt": 0, "data": {"groupMsgs": [{
                    "msgId": "m%d" % i, "cliMsgId": "c%d" % i, "uidFrom": e["uid"], "idTo": e["thread"], "dName": "An",
                    "ts": str(int(time.time() * 1000)), "msgType": e["khung"]["msgType"], "content": e["khung"]["content"]}]}}))
                [vg.luu(t.day_du()) for t in bd.lay_tin()]
            else:
                vg.luu({"msg_id": "m%d" % i, "thread": e["thread"], "uid": e["uid"], "ten": "An", "chu": e["chu"], "loai": e.get("loai", "nhom"),
                        "gio": int(time.time() * 1000), "la_nick_bot": e["uid"] == bot_uid})
            i += 1
        app.nhip()
        p = ph and app.may.phien.get(ph["thread"])
        if p and not p.song() and ph["tat"] is None:
            ph["tat"] = round(time.time() - t0, 2)  # PTY đã tắt lúc nào
        if ph and ph["goi_nao_khi_dong"] is None and ph.get("dong") and time.time() - t0 >= ph["dong"]:
            ph["goi_nao_khi_dong"] = dem["goi_nao"]  # số lô đã bắt đầu tới lúc bấm Đóng
        time.sleep(0.1)
    app.may.cl.cho_xong(30)
    app.agent.luong and app.agent.luong.join(30)  # lô web chạy ở luồng riêng: chờ xong (giới hạn ~30 giây như cho_xong)
    nk = app.nhat_ky("tat_ca", 1)
    dong = [f"{x['thread']} {x['ket_qua']} " + " ".join(str(t.get("ly_do", "")) for t in x["tu_choi"]) for x in nk["lo"]]
    dong += [f"{x['loai']} " + " ".join(f"{k}={w}" for k, w in x.items() if k not in ("loai", "luc")) for x in nk["su_kien"]]
    # 17-0: kèm bat_dau/msg_ids để ca chấm biết lô nào chạy trước và lô nào có tin thử (thứ tự theo lúc chạy thật)
    ra = {"lo": [{"thread": x["thread"], "ket_qua": x["ket_qua"], "bat_dau": x.get("bat_dau"),
                  "msg_ids": next((json.loads(r[0] or "[]") for r in db.cac_hang("SELECT msg_ids FROM lo WHERE id=?", (x["id"],))), [])}
                 for x in reversed(nk["lo"])],
          "hen": [{k: h[k] for k in ("id", "thread", "lap", "noi_dung", "trang_thai")} for h in db.cac_hang("SELECT * FROM hen ORDER BY id")],
          "gui": [dong_gui(g) for g in cb.da_gui],  # CHỈ lệnh tới kênh thật
          "claude_dang_nhap": app.state()["claude"]["dang_nhap"],
          "nhat_ky": dong, "status": (thu_muc / "STATUS").read_text()}
    # 17-0: chỉ thêm khoá chan_thu khi lô CÓ tin thử (như tep/phien). Không có tin thử thì ra đúng 5 khoá
    # {lo, gui, claude_dang_nhap, nhat_ky, status} như bộ gốc cũ đòi; có tin thử thì khoá luôn có, rỗng là [].
    any(e.get("thu") for e in v.get("tin", [])) and ra.update(chan_thu=app.chan_thu_rows())
    ph and ra.update(phien={**ph, "lo_msg_ids": [json.loads(r[0] or "[]") for r in db.cac_hang("SELECT msg_ids FROM lo ORDER BY id")],
                            "tin_luu": [r[0] for r in db.cac_hang("SELECT msg_id FROM tin WHERE thread=? ORDER BY gio", (ph["thread"],))]})
    v.get("tep_mau") and ra.update(tep={
        "media": {r[0]: r[1] for r in db.cac_hang("SELECT msg_id, media_path FROM tin WHERE thread IN (%s) ORDER BY gio, msg_id" % ",".join(
            "?" * len(v["thread"])), tuple(x["thread"] for x in v["thread"]))},
        "lo_msg_ids": [json.loads(r[0] or "[]") for r in db.cac_hang("SELECT msg_ids FROM lo ORDER BY id")]})
    v.get("chua_admin") and ra.update(truoc_dat_admin=truoc, admin=app.state()["admin"], **dem)
    ghi = os.environ.get("GIA_GHI")
    ghi and Path(ghi).exists() and ra.update(ghi=Path(ghi).read_text())  # chỉ test của repo đặt GIA_GHI; bộ chấm giữ đúng 5 khoá
    app.may.dong()
    return ra


CA = {k[3:]: f for k, f in list(globals().items()) if k.startswith("ca_")}


def chay_thu(ten):
    v = json.loads(sys.stdin.readline())
    sys.stdout.write(json.dumps(CA[ten](v), ensure_ascii=False) + "\n")
    return 0


def chay_web(cong, thu_muc, db, tt, app=None):
    may, kho_dn = may_chu.tao_may_chu(cong, thu_muc, db, tt, app)
    cong = may.server_address[1]
    chung.ghi_json(thu_muc / "web.json", {"cong": cong})
    link = f"http://127.0.0.1:{cong}/?t={kho_dn.them_token()}"
    sys.stdout.write(json.dumps({"cong": cong, "link": link}) + "\n")
    sys.stdout.flush()
    try:
        may.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def web_thu():
    """Web với cầu giả và không bộ não thật: cho ca web hộp đen, anh.py, cam kết không gọi claude hay Chrome."""
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    db, nao = mo_db(), claude.Claude()
    app = dieu_hanh.DieuHanh(db, cau.FakeBridge(), nao, thu_muc)
    return chay_web(0, thu_muc, db, trang_thai.TrangThai(thu_muc / "STATUS"), app)


def mo_bot():
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    return thu_muc, mo_db(), trang_thai.TrangThai(thu_muc / "STATUS")


DA_CHAY = 3  # mã thoát: đã có bot khác giữ thư mục dữ liệu


CO_THEO_LENH = {"zalo": "yeu_cau_mo_cua_so", "quan_ly": "yeu_cau_mo_quan_ly"}


def mo_kenh_dieu_khien(tat_bot, dat_co=None, tin_thu=None):
    """Kênh nội bộ để --tat báo bot tự dọn, biểu tượng nhờ đưa tab lên (chỉ đặt cờ, không chạm Chrome ở luồng này): mac UNIX socket 600, Windows named pipe chỉ người dùng hiện tại. Trả (đường, thẻ, sự kiện dừng)."""
    import secrets
    import tempfile

    the = secrets.token_hex(16)

    def xu_ly(dl):
        lenh = dl.get("lenh")
        if lenh == "tat":
            tat_bot.set()
        elif isinstance(lenh, str) and lenh in CO_THEO_LENH and dat_co:
            dat_co(CO_THEO_LENH[lenh])
        elif lenh == "tin-thu" and tin_thu and isinstance(dl.get("thread"), str) and isinstance(dl.get("chu"), str):
            return dict(tin_thu(dl["thread"], dl["chu"], bool(dl.get("gui"))))
        else:
            return {"ok": False}
        return {"ok": True}

    if chung.may() == "windows":
        h, duong, api = kenh.tao_may_chu_windows()
        dung, _ = kenh.chay_nen_windows(api, h, duong, the, xu_ly)
    else:
        sock, duong = kenh.tao_may_chu_mac(tempfile.mkdtemp(prefix="zbd-"))
        dung, _ = kenh.chay_nen(sock, the, xu_ly)
    return duong, the, dung


def tat():
    """Tắt bot đúng cách: báo bot tự dọn qua kênh nội bộ; quá 7 giây thì giết cả cây tiến trình. Còn sót con nào cũng dọn."""
    thu_muc = chung.thu_muc_du_lieu()
    if not chung.dang_chay(thu_muc):
        print("ZaloBot không chạy")
        return 0
    ban = chung.doc_json(thu_muc / "bot.json", {}) or {}
    pid = ban.get("pid")
    cay = chung.phan_rieng().cay_pid(pid) if pid else []  # chụp TRƯỚC khi bot thoát (thoát rồi thì con đổi cha)
    try:
        kenh.goi(ban["kenh"], ban["the"], {"lenh": "tat"}, 3)
    except (OSError, KeyError, ValueError):
        pass
    han = time.time() + 7
    while time.time() < han and chung.dang_chay(thu_muc):
        time.sleep(0.2)
    em = not chung.dang_chay(thu_muc)
    if not em and pid:
        cay = list(dict.fromkeys(cay + chung.phan_rieng().cay_pid(pid)))
    if chung.may() != "windows" or not em:
        chung.phan_rieng().giet_ds(cay[1:] if em else cay)  # bot đã thoát êm thì chỉ dọn con còn sót, không đụng pid của bot
    han = time.time() + 2
    while time.time() < han and chung.dang_chay(thu_muc):
        time.sleep(0.1)
    if chung.dang_chay(thu_muc):
        sys.stderr.write("Không tắt được ZaloBot\n")
        return 1
    (thu_muc / "bot.json").unlink(missing_ok=True)
    print("Đã tắt ZaloBot" if em else "Đã tắt ZaloBot (bot không phản hồi nên dừng cưỡng bức)")
    return 0


def lenh_bot():
    return [chung.lenh_python()[0], str(Path(__file__).resolve())]


def bat_bot_nen(thu_muc):
    """Bật bot thành tiến trình nền tách; đầu ra vào bot.log (bot không in link đăng nhập)."""
    # ponytail: bot.log nối thêm mãi, chưa xoay vòng; thêm khi tệp lớn thành vấn đề
    fd = os.open(thu_muc / "bot.log", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        return chung.phan_rieng().bat_nen(lenh_bot(), str(Path(__file__).resolve().parent), chung.lenh_python(chung.env_utf8())[1], fd)
    finally:
        os.close(fd)


def cho_web_san_sang(thu_muc, p, giay=90):
    han = time.time() + giay
    while time.time() < han:
        cong = (chung.doc_json(thu_muc / "bot.json", {}) or {}).get("cong")
        if cong:
            try:
                socket.create_connection(("127.0.0.1", int(cong)), timeout=1).close()
                return True
            except (OSError, ValueError):
                pass
        if p is not None and p.poll() not in (None, DA_CHAY):  # DA_CHAY: một lần bấm khác đã bật bot, cứ đợi bot đó
            return False
        time.sleep(0.2)
    return False


def chay_bot():
    """Chạy thật: web (luồng riêng) + Chrome của bot + vòng đọc/lưu/giám sát + gom lô + bộ não. Cần admin quét QR trong Chrome của bot."""
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    han = time.time() + 1.5  # --tat/--mo-web chỉ thử khoá trong chớp mắt: đợi chút rồi mới coi là đã có bot
    khoa = chung.khoa_mot_ban(thu_muc)
    while not khoa and time.time() < han:
        time.sleep(0.1)
        khoa = chung.khoa_mot_ban(thu_muc)
    if not khoa:
        sys.stderr.write("ZaloBot đã đang chạy: mở trang quản lý bằng run.py --mo-web, tắt bằng run.py --tat\n")
        return DA_CHAY
    tat_bot = threading.Event()
    kho_co = []  # db mở sau kênh; lệnh đưa tab chỉ được gửi khi web đã sẵn sàng
    ung_thu = []  # app chỉ có sau khi mở db; kênh mở trước nên đi qua hộp này
    duong_dk, the_dk, dung_dk = mo_kenh_dieu_khien(
        tat_bot, lambda co: kho_co and kho_co[0].kv_dat(co, int(time.time())),
        lambda th, chu, gui: (ung_thu[0].nhan_tin_thu(th, chu, gui_that=gui) if ung_thu else
                              {"ok": False, "loi": "bot chưa sẵn sàng"}))
    ban_chay = {"pid": os.getpid(), "kenh": duong_dk, "the": the_dk}
    chung.ghi_json(thu_muc / "bot.json", ban_chay)  # quyền 600; --tat đọc để gửi lệnh tắt
    thu_muc, db, tt = mo_bot()
    tt.dat(ket_noi="mat", phien="dang_xuat", lan_tai_trang=0, lan_lay_dang_nhap=0, khoang_sot="", mo_lai="", da_tat=0, phien_ro=0)
    if not chung.gan_chinh_minh():  # Windows: bot tắt thì Chrome, claude, MCP của bot chết theo (Job Object)
        sys.stderr.write("CẢNH BÁO: không đưa được bot vào Job Object; bot chết đột ngột có thể để sót tiến trình con\n")
    giu = chung.giu_may_thuc()
    cb = trinh_duyet.TrinhDuyet(thu_muc).start()
    nao = claude.Claude(so_ghi=thu_muc / "tien-trinh-claude.json")
    nao.don_mo_coi(thu_muc / "nhom")  # tiến trình claude/mcp mồ côi của lần chạy trước (khớp cả dòng lệnh, cwd, giờ bắt đầu)
    don_tam(thu_muc)  # đang giữ khoá một-bản: tệp tạm còn lại là của lần chạy đã chết
    app = dieu_hanh.DieuHanh(db, cb, nao, thu_muc, tt, bi_mat=[e for e in [email_claude()] if e])
    app.dung_bot = tat_bot.set  # đợt 20 W2: đổi bản xong thì bot tự tắt như --tat (vòng chính thấy cờ rồi dọn)
    # 20-3: kiểm bản mới lúc khởi động và định kỳ trong luồng nền (dùng chung nhịp với /api/ban-moi)
    from zalobot.loi.cap_nhat import kiem_ban_dung_chung

    def _vong_kiem_ban():
        while not tat_bot.is_set():
            try:
                kb = kiem_ban_dung_chung()
                if kb.can_kiem_ngay():
                    kb.kiem()
            except Exception as e:  # noqa: BLE001 - mạng hỏng không được làm chết vòng nền
                logging.getLogger("run").warning("kiem ban moi loi: %s", type(e).__name__)
            tat_bot.wait(60)

    threading.Thread(target=_vong_kiem_ban, daemon=True).start()
    ung_thu.append(app)  # 17-0: kênh nội bộ đã mở từ trước, từ đây --tin-thu bơm được
    db.kv_dat("claude_dang_nhap", "1" if nao.kiem_dang_nhap() else "0")
    may, _ = may_chu.tao_may_chu(int(os.environ.get("ZALOBOT_CONG") or 8780), thu_muc, db, tt, app)
    for co in (*CO_THEO_LENH.values(), "qly_url_cuoi"):  # cờ cũ của lần chạy trước: lúc khởi động không tự đưa tab Zalo lên
        db.kv_dat(co, "")
    kho_co.append(db)
    chung.ghi_json(thu_muc / "web.json", {"cong": may.server_address[1]})
    threading.Thread(target=may.serve_forever, daemon=True).start()
    chung.ghi_json(thu_muc / "bot.json", {**ban_chay, "cong": may.server_address[1]})  # có cong = web đã sẵn sàng
    sys.stdout.write(f"ZaloBot đang chạy. Lấy link vào trang quản lý: run.py --web-link (cổng {may.server_address[1]})\n")
    sys.stdout.flush()
    bot = chay.Bot(db, cb, tt)
    bot.vong.sau_luu, bot.vong.truoc_luu = app.sau_luu, app.truoc_luu
    bot.mo_quan_ly = lambda nen=False: cb.mo_quan_ly(may.server_address[1], may_chu.KhoDangNhap(thu_muc), nen=nen, cu=db.kv_lay("qly_url_cuoi"))
    bot.mo_quan_ly()  # tab Zalo đã mở ở nền; trang quản lý đứng trước
    don = {"dang": False}

    def _dung(*_):
        if don["dang"]:  # tín hiệu thứ hai (kể cả tới ngay sau tín hiệu đầu) bị bỏ qua, không cắt ngang khối dọn
            return
        don["dang"] = True  # đặt cờ NGAY trong hàm xử lý, trước khi ném ngắt: không có khoảng hở tới khối finally
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _dung)  # kill -TERM vẫn chạy khối finally (đóng Chrome, nhả caffeinate)
    try:
        bot.chay(dung=tat_bot.is_set, moi_nhip=app.nhip)
    except KeyboardInterrupt:
        pass
    finally:
        app.may.dong()
        bot.dung()
        cb.stop()
        giu and giu.dung()
        tt.dat(da_tat=1)
        dung_dk.set()
        if chung.may() != "windows":
            shutil.rmtree(Path(duong_dk).parent, ignore_errors=True)  # thư mục socket zbd-* (NK-50)
        (thu_muc / "bot.json").unlink(missing_ok=True)
        khoa.close()
    return 0


def tin_thu(thread, chu, gui=False):
    """17-0: bơm một TIN THỬ vào bot đang chạy (không phải tin Zalo thật). Bot tắt -> báo lỗi, không tự bật.
    Đi qua kênh nội bộ trong thư mục dữ liệu (bot.json quyền 600): chỉ người dùng máy gọi được."""
    thu_muc = chung.thu_muc_du_lieu()
    if not chung.dang_chay(thu_muc):
        sys.stderr.write("ZaloBot không chạy: bật bằng run.py --bat-nen rồi thử lại\n")
        return 1
    ban = chung.doc_json(thu_muc / "bot.json", {}) or {}
    duong, the = ban.get("kenh"), ban.get("the")
    if not (duong and the):
        sys.stderr.write("Bot chạy nhưng chưa mở kênh nội bộ: chờ vài giây rồi thử lại\n")
        return 1
    try:
        dong = kenh.goi(duong, the, {"lenh": "tin-thu", "thread": str(thread), "chu": str(chu), "gui": bool(gui)}, 30)
        kq = json.loads(dong or b"{}")
    except (OSError, ValueError) as e:
        sys.stderr.write(f"Không gọi được bot: {type(e).__name__}\n")
        return 1
    if not kq.get("ok"):
        sys.stderr.write(f"Không bơm được tin thử: {kq.get('loi') or 'lỗi không rõ'}\n")
        return 1
    print(f"Đã bơm tin thử vào {kq.get('thread')} (msg_id {kq.get('msg_id')}, số {kq.get('so')})"
          f"{' — có gửi ra Zalo' if gui else ' — KHÔNG gửi ra Zalo (ghi chan_thu)'}")
    return 0


def web_link():
    thu_muc = chung.thu_muc_du_lieu()
    cong = (chung.doc_json(thu_muc / "web.json", {}) or {}).get("cong")
    try:
        socket.create_connection(("127.0.0.1", int(cong)), timeout=2).close()
    except (OSError, TypeError, ValueError):
        sys.stderr.write("Bot chưa chạy: hãy chạy run.py --bat-nen trước\n")
        return 1
    print(f"http://127.0.0.1:{cong}/?t={may_chu.KhoDangNhap(thu_muc).them_token()}")
    return 0


def bat_neu_chua():
    """Bot chưa chạy thì bật thành tiến trình nền TÁCH (đóng terminal hay phiên agent không tắt bot), rồi đợi web sẵn sàng. Trả mã thoát."""
    thu_muc = chung.tao_thu_muc(chung.thu_muc_du_lieu())
    p = None
    khoa = chung.khoa_mot_ban(thu_muc)
    if khoa:  # giữ được khoá = chắc chắn không có bot: bỏ bot.json còn sót để không chạm cổng cũ (NK-51)
        (thu_muc / "bot.json").unlink(missing_ok=True)
        khoa.close()
        p = bat_bot_nen(thu_muc)
    if cho_web_san_sang(thu_muc, p):
        return 0
    sys.stderr.write("Không bật được ZaloBot: xem tệp bot.log trong thư mục dữ liệu\n")
    return 1


def bat_nen():
    """run.py --bat-nen (bước cài của agent, NK-54): bật bot nền, không mở trình duyệt, không in link."""
    ma = bat_neu_chua()
    ma == 0 and print("ZaloBot đang chạy nền. Lấy link vào trang quản lý: run.py --web-link")
    return ma


def gui_lenh(lenh):
    """Nhờ bot đang chạy làm một việc qua kênh nội bộ. Trả True nếu bot nhận."""
    ban = chung.doc_json(chung.thu_muc_du_lieu() / "bot.json", {}) or {}
    try:
        return json.loads(kenh.goi(ban["kenh"], ban["the"], {"lenh": lenh}, 5)).get("ok") is True
    except (OSError, KeyError, ValueError, AttributeError):
        return False


def _bam_bieu_tuong(lenh, xong):
    if bat_neu_chua() != 0:
        chung.thong_bao("khong_bat_duoc")
        return 1
    if not gui_lenh(lenh):
        sys.stderr.write("ZaloBot đang chạy nhưng không nhận lệnh: tắt bằng run.py --tat rồi bấm lại\n")
        return 1
    print(xong)
    return 0


def mo_web():
    """Biểu tượng "Zalo Quản lý": bot chưa chạy thì bật nền; trang quản lý mở trong Chrome của bot, không đụng trình duyệt của admin."""
    return _bam_bieu_tuong("quan_ly", "Đã mở trang quản lý trong Chrome của bot")


def mo_zalo():
    """Biểu tượng "ZaloBot": bot chưa chạy thì bật nền; đưa tab Zalo trong Chrome của bot lên trước."""
    return _bam_bieu_tuong("zalo", "Đã đưa tab Zalo của bot lên trước")


def khoi_phuc():
    """19-4: dời <dữ liệu>/tuy-bien/web/ sang tuy-bien/luu-tru/<giờ>-khoi-phuc/ (không xoá). Bot chạy hay tắt đều được; không đổi công tắc, luật, DB."""
    d = chung.thu_muc_du_lieu()
    ds = tuy_bien.khoi_phuc(d) if d.is_dir() else []
    if not ds:
        print("không có giao diện tuỳ biến")
        return 0
    print(f"đã dời {len(ds)} tệp của tuy-bien/web/ sang tuy-bien/luu-tru/ (không xoá):")
    [print("  " + x) for x in ds]
    return 0


def tao_loi_tat():
    """Hai biểu tượng. mac: ~/Applications. Windows: Desktop thật (kể cả khi OneDrive chuyển chỗ).
    ZALOBOT_THU_MUC_LOI_TAT: tạo vào thư mục khác (đo thử, không ghi đè lối tắt thật). Chạy lại thì ghi đè cái cũ."""
    goc = Path(__file__).resolve().parent
    dich = os.environ.get("ZALOBOT_THU_MUC_LOI_TAT")
    if chung.may() != "windows":
        if not (goc / ".venv" / "bin" / "python").exists():
            sys.stderr.write("Chưa có .venv: cài theo CAI-DAT.md trước\n")
            return 1
        for app in chung.phan_rieng().tao_app(Path(dich) if dich else Path.home() / "Applications", goc, os.environ):
            print("Đã tạo " + str(app))
        return 0
    rieng = chung.phan_rieng()
    noi = Path(dich) if dich else rieng.desktop()
    noi.mkdir(parents=True, exist_ok=True)
    ok = True
    for bat, ten, hinh in (("ZaloBot-Mo-Zalo.bat", "ZaloBot", "zalobot.ico"), ("ZaloBot-Mo-Web.bat", "Zalo Quản lý", "quan-ly.ico")):
        ok = rieng.tao_lnk(noi / (ten + ".lnk"), goc / bat, goc, ten, goc / "bieu-tuong" / hinh) and ok
    if ok:
        rieng.xoa_lnk_cu(noi, goc)
    print(("Đã tạo lối tắt trên Desktop" if not dich else "Đã tạo lối tắt ở " + str(noi)) if ok else "Không tạo được lối tắt")
    return 0 if ok else 1


def tham_do(phep, thread):
    if not do_truong.duoc_phep(thread, os.environ):
        print(json.dumps(do_truong.chay(phep, thread, None, None, os.environ, time.time)))
        return 2
    thu_muc, db, _ = mo_bot()
    cb = trinh_duyet.TrinhDuyet(thu_muc).start()
    try:
        han = time.time() + 120
        while time.time() < han and cb.phien() != "dang_nhap":
            cb.wait(1000)
        cb.doc.bot_uid = cb.get_bot_profile()[0]
        kq = do_truong.chay(phep, thread, cb, db, os.environ, time.time)
    finally:
        cb.stop()
    print(json.dumps(kq, ensure_ascii=False))
    for ten in ("tham-do.md", "do-ghi.md"):
        do_truong.ghi_ket_qua(Path(__file__).resolve().parent / "phieu" / "nguoi-thu-dot1" / ten, kq, time.strftime("%Y-%m-%d %H:%M"))
    return 0


def dem_khung(giay):
    """Đo chỉ đọc: mở Chrome của bot, đếm cmd:sub của mọi khung WS trong N giây đầu (không lưu, không gửi). In số đếm."""
    thu_muc, _, _ = mo_bot()
    cb = trinh_duyet.TrinhDuyet(thu_muc).start()
    try:
        t0 = time.time()
        while time.time() - t0 < giay:
            cb.wait(500)
            cb.fetch_new()
        print(json.dumps({"giay": giay, "khung": cb.doc.dem["khung"], "cmd_sub": cb.doc.dem_cmd}, sort_keys=True))
    finally:
        cb.stop()
    return 0


def doi_admin():
    """Lối cứu hộ (mất tài khoản admin cũ): bỏ admin hiện tại, huỷ session chat riêng của họ, ghi Nhật ký.
    Đặt admin mới bằng mã 6 số trên web."""
    _, db, _ = mo_bot()
    cu = db.kv_lay("admin_uid")
    db.kv_dat("admin_uid", "")
    db.kv_dat("admin_ten", "")
    cu and db.kv_dat("session_" + cu, "")
    db.ghi_su_kien(time.time(), "doi_admin_cuu_ho", cu=dieu_hanh.che(cu))
    print("Đã bỏ admin cũ. Nếu bot đang chạy, hãy chạy lại bot; rồi vào trang quản lý, sinh mã 6 số và nhắn mã từ Zalo của admin mới.")
    return 0


def xuat_che(thu_muc_ra, thread_thu=()):
    """Bằng chứng che (mục 2.10): thread, uid là mã giả nhất quán; chỉ thread thử có chữ."""
    thu_muc, db, _ = mo_bot()
    xuat.xuat(db, thu_muc_ra, thread_thu, thu_muc)
    return 0


def main(argv):
    if argv == ["mcp"]:
        return mcp_may.chay()
    if argv == ["--phien-ban"]:  # không bật bot, không đụng thư mục dữ liệu
        print("ZaloBot v" + __version__)
        return 0
    if len(argv) == 2 and argv[0] == "--thu" and argv[1] in CA:
        return chay_thu(argv[1])
    if argv == ["--web-thu"]:
        return web_thu()
    if argv == ["--tao-du-lieu"]:
        print(chung.tao_thu_muc(chung.thu_muc_du_lieu()))
        return 0
    if len(argv) == 5 and argv[0] == "--doi-ban":  # đợt 20 W2: tiến trình đổi bản, bot cũ sinh ra rồi tự tắt
        return doi_ban.chay_doi_ban(int(argv[1]), argv[2], argv[3], argv[4])
    if argv == ["--kiem-cai", "tat-ca"]:
        return 1 if kiem_cai.chay() else 0
    if not argv:
        return chay_bot()
    if argv == ["--web-link"]:
        return web_link()
    if len(argv) >= 3 and argv[0] == "--tin-thu":  # 17-0: --tin-thu <thread|tên thư mục> "<chữ>" [--gui]
        gui = "--gui" in argv[3:]
        con = [x for x in argv[1:] if x != "--gui"]
        if len(con) != 2:
            sys.stderr.write('dùng: run.py --tin-thu <thread hoặc tên thư mục nhóm> "<chữ>" [--gui]\n')
            return 2
        return tin_thu(con[0], con[1], gui=gui)
    if len(argv) == 3 and argv[0] == "--tham-do":
        return tham_do(argv[1], argv[2])
    if len(argv) == 2 and argv[0] == "--kiem-luat":
        return luat.kiem_thu_muc(argv[1])
    if argv == ["--bat-nen"]:
        return bat_nen()
    if argv == ["--mo-web"]:
        return mo_web()
    if argv == ["--mo-zalo"]:
        return mo_zalo()
    if argv == ["--tat"]:
        return tat()
    if argv == ["--khoi-phuc"]:
        return khoi_phuc()
    if argv == ["--tao-loi-tat"]:
        return tao_loi_tat()
    if argv == ["--doi-admin"]:
        return doi_admin()
    if len(argv) == 2 and argv[0] == "--dem-khung":
        return dem_khung(float(argv[1]))
    if len(argv) == 2 and argv[0] == "--xuat-che":
        return xuat_che(argv[1])
    if len(argv) == 4 and argv[0] == "--xuat-che" and argv[2] == "--thread-thu":
        return xuat_che(argv[1], [x for x in argv[3].split(",") if x])
    sys.stderr.write("dùng: run.py [--phien-ban | --web-link | --tao-du-lieu | --kiem-cai tat-ca | --tham-do <phép> <thread> | "
                     "--kiem-luat <thư mục> | --bat-nen | --mo-web | --mo-zalo | --tat | --doi-ban <pid> <cũ> <mới> <len|ve> | --tao-loi-tat | --doi-admin | --dem-khung <giây> | "
                     "--xuat-che <thư mục> [--thread-thu <id1>,<id2>] | --tin-thu <thread|tên thư mục> \"<chữ>\" [--gui]]\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
