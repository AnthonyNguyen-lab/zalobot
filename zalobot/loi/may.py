"""Ráp bộ máy lô: gom lô + bộ não (BoNao) + trạm MCP + tầng gửi. Dùng chung cho bot thật, chay_tran, chay_lo_that, chay_dui."""

import hashlib
import os
import re
import threading
import time
import unicodedata
from pathlib import Path

from zalobot.loi import he_thong, kenh, khoi, luat, mcp, nhom, quyen
from zalobot.loi.chay_lo import ChayLo
from zalobot.nao.giao_dien import LoVao
from zalobot.nen import chung

RUN_PY = str(Path(__file__).resolve().parents[2] / "run.py")


def _khong_dau(s):
    """Bỏ dấu tiếng Việt để so tên thư mục gõ tay với tên đã chốt."""
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower())
                   if unicodedata.category(c) != "Mn").replace("đ", "d")


def che_so(chu):
    """Che mã Zalo dài trong đường tệp ghi vào Nhật ký."""
    return re.sub(r"\d{9,}", lambda m: m.group(0)[:2] + "…" + m.group(0)[-3:], chu)


def bam_che(x):
    return "g" + hashlib.sha256(str(x).encode()).hexdigest()[:10]


def _xoa(tep):
    try:
        os.unlink(tep)
    except OSError:  # đã mất, hoặc Windows còn giữ: lần khởi động sau don_tam dọn
        pass


def _tam_that(thu_muc):
    """tam/ đúng là thư mục thật trong thư mục dữ liệu. Là liên kết (symlink, junction) thì không xoá gì qua nó."""
    tam = Path(thu_muc) / "tam"
    return not tam.is_symlink() and tam.is_dir() and os.path.realpath(tam) == os.path.join(os.path.realpath(thu_muc), "tam")


def don_tam(thu_muc):
    """Xoá tệp tạm sót của lần chạy trước (bot tắt giữa lô). CHỈ gọi khi đang giữ khoá một-bản của thư mục dữ liệu."""
    if not _tam_that(thu_muc):
        return
    for mau in ("he-thong-*.md", "mcp-*.json"):
        for f in (Path(thu_muc) / "tam").glob(mau):
            _xoa(f)


class May:
    def __init__(self, db, bo_nao, thu_muc, gui, bi_mat=(), gom_giay=30, dong_ho=time.time, model_mac_dinh="sonnet",
                 gui_tep=None, hanh_dong=None):
        self.db, self.nao, self.thu_muc, self.dong_ho, self.model_mac_dinh = db, bo_nao, Path(thu_muc), dong_ho, model_mac_dinh
        self.tram = kenh.Tram(db, gui, bi_mat, dong_ho=dong_ho)
        self.tram.gui_tep, self.tram.thu_muc_nhom, self.tram.hanh_dong = gui_tep, self.cwd, hanh_dong
        self.tram.ep.co_moi_nhat = self.la_tin_moi_nhat  # 17-1: bỏ quote khi trích tin mới nhất
        self.duong_kenh, self.dung_kenh = kenh.bat_may_chu(self.tram)
        self.cl = ChayLo(db, bo_nao, self.cau_hinh, self.tao_mcp, dong_ho, gom_giay,
                         dong_mcp=self.dong_lo, chet_the=self.tram.chet_the)
        self.cl.doc_lai_luat = self.doc_lai_luat
        self.dung_vong, self.phien, self.dem_phien = threading.Event(), {}, 0
        self.khoa_thu_muc = threading.RLock()
        self.tep_tam = {}  # id lô/phiên -> tệp tạm (system prompt, cấu hình MCP có thẻ lô) xoá khi lô/phiên xong

    def cau_hinh(self, thread):
        o = nhom.lay(self.db, thread)
        tv = {r[0] for r in self.db.cac_hang("SELECT DISTINCT uid FROM tin WHERE thread=?", (thread,))}
        model = o["model"] or self.db.kv_lay("model_mac_dinh") or self.model_mac_dinh
        return {"loai": o["loai"], "ten": o["ten"], "tick": o["tick"], "model": model, "thanh_vien": tv}

    # ---- thư mục của nơi (15-B): nhom/<tên bỏ dấu>-<6 số cuối mã>, chốt MỘT lần khi tạo (kv thu_muc_<thread>), đổi tên nhóm sau đó không đổi.
    # Mọi chỗ dùng thư mục nhóm phải đi qua duong_nhom/cwd: không ghép nhom/<thread> ở chỗ khác.
    def ten_thu_muc_moi(self, thread, da_dung=()):
        import unicodedata

        o = nhom.lay(self.db, thread)
        r = self.db.hang("SELECT ten FROM tin WHERE thread=? AND ten<>'' ORDER BY gio DESC LIMIT 1", (thread,))
        o["ten"] = o["ten"] or (r[0] if r else "")  # nơi chưa ai đặt tên: lấy tên thấy trong tin, như màn Nhóm
        if not self.db.kv_lay("nhom_" + str(thread)):
            o["loai"] = self.db.kv_lay("loai_" + str(thread)) or o["loai"]
        x = unicodedata.normalize("NFD", (o["ten"] or "").replace("đ", "d").replace("Đ", "D"))
        ten = re.sub(r"[^a-z0-9]+", "-", "".join(c for c in x if not unicodedata.combining(c)).lower()).strip("-")
        duoi = (re.sub(r"\D", "", str(thread))[-6:] or re.sub(r"[^a-z0-9]", "", str(thread).lower())[-6:] or "0")
        dau = "rieng" if o["loai"] == "rieng" else ("" if ten else "nhom")
        cho = 48 - len(duoi) - len(dau) - (1 if dau else 0) - 1 - 3  # chừa chỗ cho "-" trước số cuối và hậu tố -NN khi trùng
        ten = ten[:max(0, cho)].strip("-")
        goc = "-".join(x for x in (dau, ten, duoi) if x)
        if not luat.ten_hop_le(goc):
            goc = "nhom-" + duoi
        ra, n = goc, 1
        while ra in da_dung:  # chỉ trùng với tên đã chốt cho nơi khác (kv); thư mục còn sót mà mất kv thì dùng lại đúng tên đó
            n += 1
            ra = "%s-%d" % (goc, n)
        return ra

    def duong_nhom(self, thread):
        """Đường thư mục của nơi (không tạo). Chưa chốt tên mà thư mục cũ nhom/<thread> còn đó (chưa dời được) thì dùng thư mục cũ."""
        t = str(thread)
        with self.khoa_thu_muc:
            ten = self.db.kv_lay("thu_muc_" + t)
            if not ten:
                if (self.thu_muc / "nhom" / t).is_dir():
                    return self.thu_muc / "nhom" / t
                dung = {r[0] for r in self.db.cac_hang("SELECT gia_tri FROM kv WHERE khoa LIKE 'thu\\_muc\\_%' ESCAPE '\\'")}
                ten = self.ten_thu_muc_moi(t, dung)
                self.db.kv_dat("thu_muc_" + t, ten)
            return self.thu_muc / "nhom" / ten

    def la_tin_moi_nhat(self, thread, msg_id):
        """17-1: trong thread này, msg_id có phải tin MỚI NHẤT không (không tin nào của ai, kể cả bot vừa gửi, đứng sau nó).
        So theo (gio, msg_id) để hai tin cùng mili giây vẫn có thứ tự xác định."""
        r = self.db.hang("SELECT gio, msg_id FROM tin WHERE msg_id=? AND thread=?", (str(msg_id), str(thread)))
        if not r:
            return False
        gio, mid = int(r[0]), str(r[1])
        sau = self.db.hang("SELECT 1 FROM tin WHERE thread=? AND (gio > ? OR (gio = ? AND msg_id > ?)) LIMIT 1",
                           (str(thread), gio, gio, mid))
        if sau:
            return False
        # Lệnh gửi của bot cũng là tin xen giữa: có nơi (chay_bot dùng cầu giả) khung dội không về bảng tin,
        # nên phải tính cả sổ gửi. Lệnh đang xét chưa vào sổ ở thời điểm này nên không tự chặn mình.
        return not self.db.hang("SELECT 1 FROM so_gui WHERE thread=? AND gio>=? AND trang_thai IN ('cho', 'da_gui', 'chua_ro') LIMIT 1",
                                (str(thread), gio))

    def thread_theo_ten(self, ten):
        """Tìm thread theo tên thư mục nhóm (bỏ dấu, không phân biệt hoa thường) hoặc đúng thread id. Trả (thread, loai) hoặc (None, None)."""
        can = str(ten or "").strip()
        if not can:
            return None, None
        if self.db.hang("SELECT 1 FROM chats WHERE thread=?", (can,)):
            r = self.db.hang("SELECT loai FROM chats WHERE thread=?", (can,))
            return can, (r[0] if r and r[0] else "nhom")
        khoa = _khong_dau(can)
        for r in self.db.cac_hang("SELECT thread, loai FROM chats"):
            t = str(r["thread"])
            ten_tm = self.db.kv_lay("thu_muc_" + t) or ""
            for ung in (ten_tm, t):
                u = _khong_dau(ung)
                if u and u == khoa:
                    return t, (r["loai"] or "nhom")
        return None, None

    def cwd(self, thread):
        return chung.tao_thu_muc(self.duong_nhom(thread))

    def chuan_bi_thu_muc(self, thread):
        """cwd + tai-lieu/ (admin bỏ tài liệu vào đây, bot đọc được khi có quyền Trả lời)."""
        d = self.cwd(thread)
        chung.tao_thu_muc(d / "tai-lieu")
        return d

    def doi_thu_muc_cu(self):
        """Một lần cho mỗi nơi khi lên bản đợt 15: nhom/<thread> -> tên mới. Session cũ cắt một lần (claude lưu phiên theo đường dẫn), Nhật ký 'đổi thư mục'.
        Lỗi dời (Windows đang mở thư mục...) thì giữ tên cũ, ghi Nhật ký, lần khởi động sau thử lại; không chặn bot. Trả số nơi đã dời."""
        goc, xong = self.thu_muc / "nhom", 0
        if not goc.is_dir():
            return 0
        for d in sorted(goc.iterdir()):
            t = d.name
            if not d.is_dir() or d.is_symlink() or self.db.kv_lay("thu_muc_" + t):
                continue
            if not (self.db.kv_lay("nhom_" + t) or self.db.kv_lay("loai_" + t) or self.db.hang("SELECT 1 FROM tin WHERE thread=? LIMIT 1", (t,))):
                continue  # không phải thư mục của một nơi bot biết (tên đã đổi, tệp lạ): không đụng
            try:
                with self.khoa_thu_muc:
                    dung = {r[0] for r in self.db.cac_hang("SELECT gia_tri FROM kv WHERE khoa LIKE 'thu\\_muc\\_%' ESCAPE '\\'")}
                    moi = self.ten_thu_muc_moi(t, dung)
                    os.replace(d, goc / moi)
                    self.db.kv_dat("thu_muc_" + t, moi)
            except OSError as e:
                self.db.ghi_su_kien(self.dong_ho(), "doi_thu_muc_loi", thread=bam_che(t), loi=type(e).__name__)
                continue
            self.cat_session(t)
            self.db.ghi_su_kien(self.dong_ho(), "lam_moi", thread=bam_che(t), ly_do="đổi thư mục")
            xong += 1
        return xong

    def tao_mcp(self, thread, id_, quyen, ma_khoi="", admin="", fm=False):
        the = self.tram.mo_lo(id_, thread, quyen, ma_khoi, admin)
        if thread == mcp.AGENT_WEB and fm:  # 19-1: lô web toàn quyền máy làm việc trong <dữ liệu>/tuy-bien/
            cwd = chung.tao_thu_muc(self.thu_muc / "tuy-bien")
        else:
            cwd = self.chuan_bi_thu_muc(thread) if thread != mcp.AGENT_WEB else self.cwd(thread)
        for d in ("so", "ghi-chu", "gui-ra") if "so" in quyen else ():  # vùng ghi có sẵn, claude không phải tự tạo
            chung.tao_thu_muc(cwd / d)
        tam = chung.tao_thu_muc(self.thu_muc / "tam")
        cau_hinh = "cau_hinh" in quyen
        cfg = kenh.tep_mcp(str(tam), self.duong_kenh, self.tram.the_kenh, the, RUN_PY, **({"cau_hinh": True} if cau_hinh else {}))
        self.tep_tam[id_] = [cfg]
        if thread == mcp.AGENT_WEB:  # ô chat web: không phải một nơi Zalo, không vai, không luật nơi
            chu_ht = he_thong.WEB_FM if fm else he_thong.WEB
        else:
            o = nhom.lay(self.db, thread)
            ban_doc = self.nap_luat(thread, o["loai"], id_, cwd, o["the"], o["vai"])
            chu_ht = he_thong.ghep(ban_doc or o["vai"], o.get("cach_noi", "moi_tin"), fm, cau_hinh)
        ht = chung.ghi_bi_mat(tam / f"he-thong-{id_}.md", chu_ht)
        self.tep_tam[id_].append(str(ht))
        return cfg, the, str(cwd), str(ht)

    def xoa_tam(self, id_):
        tep = self.tep_tam.pop(id_, ())
        if _tam_that(self.thu_muc):
            for f in tep:
                _xoa(f)

    def dong_lo(self, id_):
        """Lô xong (kể cả lỗi, hết giờ): đóng thẻ MCP rồi xoá tệp tạm của lô."""
        try:
            return self.tram.dong_lo(id_)
        finally:
            self.xoa_tam(id_)

    def nap_luat(self, thread, loai, id_, cwd, gan="", vai=""):
        """Ghép bản đọc luật cho lô này (thay ô vai); ghi mã kiểm vào lô, lỗi vào Nhật ký. Trả "" nếu chưa có bộ luật.
        Thẻ đã gắn mà mất thì vẫn chạy với bản đọc chung và ghi lỗi (Nhật ký, màn Nhóm)."""
        chu, ma, loi = luat.ban_doc_cho(self.thu_muc, thread, loai, gan, vai, cwd)
        mat = luat.loi_the_gan(luat.goc_luat(self.thu_muc), gan) if chu else ""
        loi = loi + [mat] if mat else loi
        luat.chep_vao_nhom(self.thu_muc, cwd, chu)
        dau = "|".join(loi)
        if dau != self.db.kv_lay("luat_loi_" + str(thread), ""):  # một lỗi chỉ ghi Nhật ký một lần, đổi lỗi thì ghi tiếp
            self.db.kv_dat("luat_loi_" + str(thread), dau)
            loi and self.db.ghi_su_kien(self.dong_ho(), "luat_loi", thread=bam_che(thread), loi=[che_so(x) for x in loi[:5]], dung_ban_cu=bool(chu))
        cu = self.db.kv_lay("luat_ma_" + str(thread), "")
        if ma != cu:  # luật của nơi này đổi hoặc mất
            self.db.kv_dat("luat_ma_" + str(thread), ma)
            co_phien = self.db.kv_lay("session_" + str(thread)) or self.db.kv_lay("session_fm_" + str(thread))
            if cu and ma and co_phien:  # đổi mã A -> B: GIỮ phiên (trí nhớ); lô kế tiếp có một dòng máy báo đọc lại (doc_lai_luat)
                dau = self.db.kv_lay("luat_doi_" + str(thread), "").split(">")[0] or cu  # đổi liên tiếp: giữ mã cũ đầu tiên
                self.db.kv_dat("luat_doi_" + str(thread), "" if dau == ma else f"{dau}>{ma}")
                self.db.ghi_su_kien(self.dong_ho(), "luat_doi", thread=bam_che(thread), ly_do="luật đổi, giữ phiên")
            elif co_phien:  # bộ luật MẤT (hoặc lần đầu có mã): giữ cách cũ, cắt phiên; lô sau không báo đọc lại
                self.cat_session(str(thread))
                self.db.kv_dat("luat_doi_" + str(thread), "")
                self.db.ghi_su_kien(self.dong_ho(), "lam_moi", thread=bam_che(thread), ly_do="luật đổi")
        if ma:
            self.db.kv_dat("luat_ghep_luc", int(self.dong_ho()))
            isinstance(id_, int) and self.db.chay("UPDATE lo SET luat=? WHERE id=?", (ma, id_))
        return chu

    def doc_lai_luat(self, thread):
        """Dòng máy báo cho lô kế tiếp khi luật vừa đổi (đúng một lần: lấy ra là xoá). "" nếu không có."""
        v = self.db.kv_lay("luat_doi_" + str(thread), "")
        if not v:
            return ""
        self.db.kv_dat("luat_doi_" + str(thread), "")
        cu, _, moi = v.partition(">")
        return khoi.dong_doc_lai(cu[:8], moi[:8])

    def cat_session(self, thread):
        """Bỏ trí nhớ phiên của một nơi: id cũ cất vào luu-tru/<thread>/, lô sau mở phiên mới (cả phiên thường và fm)."""
        s = self.db.kv_lay("session_" + thread)
        if s:
            d = chung.tao_thu_muc(self.thu_muc / "luu-tru" / thread)
            chung.ghi_bi_mat(d / ("session-%d.txt" % int(self.dong_ho())), s)
            self.db.kv_dat("session_" + thread, "")
        self.db.kv_dat("session_fm_" + thread, "")
        self.db.kv_dat("luat_doi_" + thread, "")  # phiên mới không có "luật vừa đổi" để đọc lại

    def mo_phien(self, thread, cot=120, hang=32):
        """Mở phiên claude tương tác của nhóm (cùng cờ quyền với lô, --resume session nhóm). Trả (mã HTTP, kết quả).
        Trong lúc phiên mở, lô của nhóm không chạy (gom giữ tin); phiên đóng thì gom thành một lô."""
        s = self.db.kv_lay("session_" + thread)
        if not s:
            return 409, {"loi": "nhóm chưa có session"}
        with self.cl.khoa:
            g = self.cl.gom
            if g.dung_khan or thread in g.dang_chay or thread in g.phien_mo:
                return 409, {"loi": "đang Dừng, đang có lô chạy hoặc phiên đã mở"}
            g.phien_mo.add(thread)
            self.dem_phien += 1
            id_ = "phien-%d" % self.dem_phien
        try:
            ch = self.cau_hinh(thread)
            q, _ = quyen.bo_quyen_lo(ch["tick"])
            cfg, _, cwd, ht = self.tao_mcp(thread, id_, q, "")
            s = self.db.kv_lay("session_" + thread)  # tao_mcp có thể vừa cắt phiên (bộ luật mất): không resume phiên cũ
            if not s:
                self._phien_xong(thread, id_)
                return 409, {"loi": "nhóm chưa có session"}
            lo = LoVao(khoi="", cwd=cwd, quyen=tuple(q), session=s, model=ch["model"], mcp_config=cfg, he_thong=ht)
            self.phien[thread] = self.nao.mo_phien(lo, lambda: self._phien_xong(thread, id_), cot, hang)
        except Exception:  # noqa: BLE001
            self._phien_xong(thread, id_)
            raise
        return 200, {"ok": True}

    def _phien_xong(self, thread, id_):
        self.tram.chet_the(id_)  # thẻ phiên chết trước khi nhả khoá lô
        self.xoa_tam(id_)
        with self.cl.khoa:
            self.cl.gom.nha_phien(thread, self.dong_ho())

    def dong_phien(self, thread):
        p = self.phien.get(thread)
        return bool(p and p.song() and p.dong())

    def dong_het_phien(self):
        for th in list(self.phien):
            self.dong_phien(th)

    def mo(self, bat_dau, admin, bot_uid):
        self.cl.mo(bat_dau, admin, bot_uid, nhom.bang_gom(self.db))

    def tin(self, t):
        """Đưa một tin đã lưu vào gom lô (thread chưa cấu hình thì gom sẽ bỏ khong_nghe)."""
        with self.cl.khoa:
            self.cl.gom.thread.update({k: v for k, v in nhom.bang_gom(self.db).items()})
            self.cl.gom.tin(self.dong_ho(), t["thread"], t["msg_id"], t["uid"], t["gio"],
                            bool(t.get("tay")), bool(t.get("lay_lai")))

    def chay(self, giay, nghi=0.2):
        han = self.dong_ho() + giay
        while self.dong_ho() < han:
            self.cl.buoc()
            time.sleep(nghi)

    def dong(self):
        self.dong_het_phien()
        self.cl.dung()
        self.cl.cho_xong(5)
        self.dung_kenh.set()
