"""Vòng chạy bot: đọc/lưu tin, giám sát kết nối. Chỉ ket_noi = mat mới tự mở lại Chrome, mở NGẦM (thu nhỏ). Trần 3 lượt / 10 phút
chỉ tính Chrome chết khi mới sống dưới 120 giây (admin đóng cửa sổ một Chrome chạy lâu thì không tính);
phiên hỏng (đăng xuất, đổi nick) thì web đỏ, KHÔNG tự mở lại; KHÔNG BAO GIỜ khởi động lại Chrome vì im tin."""

import json
import logging
import time

from zalobot.loi import vong

log = logging.getLogger("chay")
CUA_SO_MO_LAI_GIAY, TOI_DA_MO_LAI = 600, 3
CHO_PHIEN_GIAY = 30  # Chrome sống mà trang đang chuyển hướng: chờ phiên rõ rồi mới tính một đợt chết
LUI_GIAY = (0, 15, 45)  # khoảng lùi trước lần thử thứ 1, 2, 3 trong MỘT đợt Chrome chết (lượt đếm theo đợt chết, không theo lần thử)
CHO_TEN_GIAY = 60
SONG_TOI_THIEU = 120  # Chrome chết khi sống chưa tới chừng này giây mới tính vào trần mở lại


def gio(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


class Bot:
    def __init__(self, db, cau, tt, dong_ho=time.time, chu_ky_giay=5):
        self.db, self.cau, self.tt, self.dong_ho, self.chu_ky = db, cau, tt, dong_ho, chu_ky_giay
        self.vong = vong.Vong(db, cau, tt, dong_ho)
        self.cac_lan_chet, self.lan_cuoi, self.luc_song, self.dung_mo_lai, self.cho_tu = [], 0.0, None, False, None
        self.dang_chet, self.lan_thu, self.lan_thu_cuoi, self.dang_doc, self.ten_thu_cuoi = False, 0, 0.0, False, 0.0
        self.luc_mo, self.tinh_luot = dong_ho(), ""  # lúc mở Chrome gần nhất
        self.dau_song_cu = int(db.kv_lay("dau_song", "0") or 0)  # dấu sống cuối của lần chạy trước (bot tắt/chết lúc đó)
        self.mo_quan_ly = lambda nen=False: None  # run.py đặt khi web đã sẵn sàng
        self.cac_khoang = []  # [[đầu, cuối|None]] giây epoch (cho bộ chấm và Nhật ký); cuối None = còn mở
        self.sot_tu = None  # đầu khoảng có thể sót tin; đầu cuối MỞ cho tới khi đọc lại được thì mới đóng
        if self.dau_song_cu and self.dong_ho() - self.dau_song_cu > 15:
            self._mo_sot(self.dau_song_cu)

    def _ghi_chu(self, dong):
        self.tt.ghi_chu_moi(dong)

    def nhan_dien_bot(self):
        """Uid + tên nick bot: lấy từ DB nếu đã có, hỏi tab khi thiếu (uid chỉ trong DB, không lên web). Luôn đặt doc.bot_uid."""
        uid, ten = self.db.kv_lay("bot_uid"), self.db.kv_lay("bot_ten")
        uid and not self.db.kv_lay("bot_uid_nap") and self.db.kv_dat("bot_uid_nap", "db")
        if (not uid or not ten) and self.dong_ho() - self.ten_thu_cuoi >= (CHO_TEN_GIAY if uid else 0):
            self.ten_thu_cuoi = self.dong_ho()
            u, t = self.cau.get_bot_profile()
            if u:
                uid, ten = u, t or ten
                self.db.kv_dat("bot_uid", uid)
                self.db.kv_dat("bot_uid_nap", "trang")
                ten and self.db.kv_dat("bot_ten", ten)
        if uid:
            self.cau.doc.bot_uid = uid
        if ten:
            self.tt.dat(ten_nick=ten)

    def dung(self):
        """Gọi khi bot tắt êm: ghi dấu sống cuối để lần chạy sau biết khoảng có thể sót tin."""
        self.dang_doc and self.db.kv_dat("dau_song", int(self.dong_ho()))

    def kiem_tra(self):
        """Một chu kỳ giám sát. Trả về mã trạng thái để test: song | da_mo_lai | het_luot | phien_hong."""
        bay_gio = self.dong_ho()
        kn, ph = self.cau.ket_noi(), self.cau.phien(self.db.kv_lay("bot_uid"))
        h = self.cau.health()
        self.tt.dat(ket_noi=kn, phien=ph or self.tt.lay("phien", "dang_xuat"), lan_tai_trang=h.get("lan_tai_trang", 0),
                    lan_lay_dang_nhap=h.get("lan_lay_dang_nhap", 0))
        ph and self.tt.dat(phien_ro=1)  # phiên đã đọc được, không còn là giá trị đặt sẵn lúc khởi động
        url = self.cau.url_quan_ly()
        url and self.db.kv_dat("qly_url_cuoi", url)
        self.lam_yeu_cau()
        if kn == "song":
            self.luc_song = bay_gio
            self.dang_chet, self.lan_thu, self.cho_tu = False, 0, None
            self.dang_doc = ph in (None, "dang_nhap")
            if ph in ("dang_xuat", "doi_nick"):
                self._mo_sot(bay_gio)  # mất phiên: có thể sót tin từ lúc này tới khi quét QR lại và đọc lại được
            if ph == "dang_nhap":
                self.nhan_dien_bot()
                self.db.kv_dat("dau_song", int(bay_gio))
                self._dong_sot(bay_gio)
            return "song" if ph in (None, "dang_nhap") else "phien_hong"
        self.dang_doc = False
        song = self.cau.alive()
        if song and ph in ("dang_xuat", "doi_nick"):  # Chrome còn sống, chỉ phiên hỏng: KHÔNG mở lại
            self.dang_chet, self.lan_thu = False, 0
            self._mo_sot(bay_gio)
            return "phien_hong"
        if song and ph is None:  # quãng chuyển hướng: chờ phiên rõ, chưa tính là Chrome chết
            self._mo_sot(self.luc_song or bay_gio)
            self.cho_tu = self.cho_tu or bay_gio
            if bay_gio - self.cho_tu < CHO_PHIEN_GIAY:
                return "cho_phien"
        if self.dung_mo_lai:
            return "het_luot"
        if not self.dang_chet:  # đợt Chrome chết MỚI: đây mới là một lượt
            self._mo_sot(self.luc_song or bay_gio)
            self.cac_lan_chet = [t for t in self.cac_lan_chet if bay_gio - t < CUA_SO_MO_LAI_GIAY]
            self.tinh_luot = "khong tinh luot"
            if bay_gio - self.luc_mo < SONG_TOI_THIEU:
                if len(self.cac_lan_chet) >= TOI_DA_MO_LAI:
                    return self._het_luot("mat ket noi: da mo lai 3 lan trong 10 phut, dung tu mo lai")
                self.cac_lan_chet.append(bay_gio)
                self.tinh_luot = f"tinh luot {len(self.cac_lan_chet)}/{TOI_DA_MO_LAI}"
            self.dang_chet, self.lan_thu = True, 0
        if self.lan_thu >= len(LUI_GIAY):
            if bay_gio - self.lan_thu_cuoi < CHO_TEN_GIAY:  # ân hạn: lần thử cuối vừa mở, cho Chrome tải xong
                return "cho_mo_lai"
            return self._het_luot("mat ket noi: mo lai Chrome khong duoc sau 3 lan thu, dung tu mo lai")
        if bay_gio - self.lan_thu_cuoi < LUI_GIAY[self.lan_thu]:
            return "cho_mo_lai"
        self.lan_thu += 1
        self.lan_thu_cuoi, self.cho_tu = bay_gio, None
        try:
            self.cau.reopen()
        except Exception as e:  # noqa: BLE001 - mở lại hỏng: thử tiếp theo khoảng lùi, hết lần thì dừng
            log.warning("mo lai Chrome loi %s", type(e).__name__)
            self._ghi_chu(f"mat ket noi: mo lai Chrome loi {type(e).__name__} (lan thu {self.lan_thu})")
            return "mo_lai_loi"
        self.luc_mo = self.dong_ho()
        self.db.kv_lay("yeu_cau_mo_quan_ly") or self.db.kv_dat("yeu_cau_mo_quan_ly", "nen")  # đang có người bấm biểu tượng thì giữ
        self._ghi_chu(f"{'mat ket noi' if song else 'dong cua so'}: mo lai Chrome ngam ({self.tinh_luot}), lan thu {self.lan_thu}")
        return "da_mo_lai"

    def lam_yeu_cau(self):
        """Việc web hoặc biểu tượng nhờ (đặt cờ ở kv): làm ở luồng này, luồng duy nhất được chạm Chrome."""
        if not self.cau.alive():
            return  # Chrome vừa đóng: giữ cờ, làm sau khi mở lại
        co = self.db.kv_lay("yeu_cau_mo_quan_ly")
        if co:
            self.db.kv_dat("yeu_cau_mo_quan_ly", "")
            self.mo_quan_ly(nen=True) if co == "nen" else self.mo_quan_ly()
        if self.db.kv_lay("yeu_cau_mo_cua_so"):  # sau tab quản lý: nhờ cả hai thì tab Zalo đứng trước
            self.db.kv_dat("yeu_cau_mo_cua_so", "")
            self.cau.dua_len_truoc()

    def _het_luot(self, ghi_chu):
        self.dung_mo_lai = True
        for co in ("yeu_cau_mo_quan_ly", "yeu_cau_mo_cua_so"):  # không mở lại nữa: cờ cũ không được nổ ở lần chạy sau
            self.db.kv_dat(co, "")
        self.tt.dat(mo_lai="het_luot")
        self._ghi_chu(ghi_chu)
        return "het_luot"

    def _mo_sot(self, tu):
        """Bắt đầu khoảng có thể sót tin từ lúc sống cuối; giữ đầu sớm nhất nếu khoảng trước chưa đóng. Đầu cuối để MỞ ('hh:mm:ss-')."""
        if not (self.db.kv_lay("bot_uid") or int(self.db.kv_lay("dau_song", "0") or 0)):
            return  # chưa từng đăng nhập: chưa nghe tin nào nên không có gì để sót
        if self.sot_tu is None:
            self.cac_khoang.append([int(tu), None])
        self.sot_tu = self.sot_tu or tu
        self.db.kv_dat("khoang_sot_json", json.dumps(self.cac_khoang))
        self.tt.dat(khoang_sot=f"{gio(self.sot_tu)}-")

    def _dong_sot(self, bay_gio):
        """Đọc lại được (nối + đăng nhập): đóng khoảng sót ở lúc này."""
        if self.sot_tu is not None:
            self.cac_khoang[-1][1] = int(bay_gio)
            self.db.kv_dat("khoang_sot_json", json.dumps(self.cac_khoang))
            self.tt.dat(khoang_sot=f"{gio(self.sot_tu)}-{gio(bay_gio)}")
            self._ghi_chu(f"co the sot tin tu {gio(self.sot_tu)} den {gio(bay_gio)}")
            self.sot_tu = None

    def chay(self, dung=lambda: False, nghi_ms=200, moi_nhip=None):
        while not dung():
            self.vong.buoc()
            moi_nhip and moi_nhip()
            self.lam_yeu_cau()  # mỗi nhịp, để bấm biểu tượng là thấy ngay
            if self.dong_ho() - self.lan_cuoi >= self.chu_ky:
                self.lan_cuoi = self.dong_ho()
                try:
                    self.kiem_tra()
                except Exception as e:  # noqa: BLE001 - lỗi giám sát không được làm sập vòng đọc
                    log.warning("giam sat loi %s", type(e).__name__)
            self.cau.wait(nghi_ms)
