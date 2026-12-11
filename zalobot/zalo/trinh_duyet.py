"""Cầu Zalo thật: Chrome RIÊNG hiện cửa sổ (hồ sơ trong thư mục dữ liệu), đọc luồng WebSocket, gửi bằng ham_tab.js trong tab.
Không cổng gỡ lỗi, không headless, không gõ phím hay bấm vào trang. Chỉ Playwright của tiến trình này chạm vào tab."""

import json
import logging
import queue
import threading
import time
from urllib.parse import urlparse, urlsplit
from pathlib import Path

from zalobot.nen import chung
from zalobot.zalo import cam_xuc, cau, dau_hieu, luong, tep

log = logging.getLogger("trinh_duyet")
HAM_JS = "() => (" + (Path(__file__).with_name("ham_tab.js")).read_text(encoding="utf-8") + "\n)"
CO_CHROME = ["--use-mock-keychain", "--password-store=basic", "--no-first-run", "--no-default-browser-check", "--disable-sync"]
HO_SO_MAC_DINH = ("Library/Application Support/Google/Chrome", "AppData/Local/Google/Chrome/User Data", ".config/google-chrome")


def _la_zalo(url):
    return (urlparse(str(url)).hostname or "") in ("chat.zalo.me", "id.zalo.me")


CANH_NGAM_GIAY = 8


class LoiHoSo(Exception):
    pass


def _du_lieu(d):
    """Phần data của phản hồi Zalo đã giải mã ({error_code, data: {...}} hoặc đã là dict dữ liệu)."""
    d = d if isinstance(d, dict) else {}
    return d["data"] if isinstance(d.get("data"), dict) else d


def _tim_khoa(x, khoa, sau=4):
    """Giá trị đầu tiên của `khoa` trong dict lồng nhau (poll_id Zalo trả số hay chuỗi)."""
    if isinstance(x, dict) and sau:
        if khoa in x and x[khoa] not in (None, "", {}):
            return str(x[khoa])
        return next((m for m in (_tim_khoa(y, khoa, sau - 1) for y in x.values()) if m is not None), None)
    return None


def kiem_ho_so(ho_so, thu_muc, home=None):
    """Hồ sơ của bot nằm TRONG thư mục dữ liệu (không trùng chính nó) và không phải hồ sơ Chrome cá nhân."""
    p, d = Path(ho_so).resolve(), Path(thu_muc).resolve()
    if p == d or d not in p.parents:
        raise LoiHoSo("ho_so_phai_nam_trong_thu_muc_du_lieu")
    for x in HO_SO_MAC_DINH:
        xa = (Path(home or Path.home()) / x).resolve()
        if p == xa or xa in p.parents or p in xa.parents:
            raise LoiHoSo("khong_dung_ho_so_chrome_ca_nhan")
    return p


def tat_dich(ho_so):
    """Tắt bong bóng "Translate this page?" bằng cài đặt của hồ sơ. Không dùng --disable-features: cờ đó đè danh sách của Playwright."""
    f = Path(ho_so) / "Default" / "Preferences"
    cai = chung.doc_json(f, None) if f.exists() else {}
    if not isinstance(cai, dict):
        return  # tệp hỏng thì để Chrome tự lo
    cu = cai.get("translate") if isinstance(cai.get("translate"), dict) else {}
    if cu.get("enabled") is False:
        return
    cai["translate"] = {**cu, "enabled": False}
    chung.tao_thu_muc(f.parent)
    chung.ghi_json(f, cai)


def tuy_chon_chrome(chrome, kenh=None):
    """Tham số mở Chrome của bot (giữ sandbox của Chrome; bỏ cờ báo trình duyệt bị lái; không cổng gỡ lỗi)."""
    if kenh not in (None, "chrome"):
        raise ValueError("kenh_la")
    o = dict(headless=False, accept_downloads=False, args=list(CO_CHROME), ignore_default_args=["--enable-automation"],
             chromium_sandbox=True, no_viewport=True)  # trang co giãn theo cửa sổ thật, không cố định cỡ
    if chrome:
        o["executable_path"] = chrome
    return o


class TrinhDuyet(cau.Bridge):
    def __init__(self, thu_muc, chrome=None, bot_uid="", dong_ho=time.time):
        self.thu_muc, self.chrome, self.dong_ho = Path(thu_muc), chrome or chung.duong_chrome(), dong_ho
        self.doc = luong.BoDoc(bot_uid, dong_ho=dong_ho)
        self.pw = self.ctx = self.page = self.qly = self._ham = None  # page: tab Zalo; qly: tab trang quản lý
        self.lan_tai_trang, self.hong, self.ws_mo, self._hosts, self.phan_hoi_cuoi = 0, False, 0, None, {}
        self._goc = ""  # gốc trang quản lý (đặt ở lần mở đầu)
        self._ngam = None  # (app admin đang dùng, hạn): vừa mở ngầm thì còn canh cửa sổ tự bung
        self._chu, self._hang = None, queue.Queue()  # Playwright sync chỉ dùng được ở luồng đã tạo nó

    # ---- khởi động / dừng
    def start(self, nen=False):
        """nen=True (mở lại): cửa sổ thu nhỏ ngay, app admin đang dùng được trả lại lên trước."""
        from playwright.sync_api import sync_playwright

        self._chu = threading.get_ident()
        if not self.chrome:
            raise cau.UnsafeSendError("khong_co_chrome")
        ho_so = kiem_ho_so(self.thu_muc / "chrome", self.thu_muc)
        chung.tao_thu_muc(ho_so)
        tat_dich(ho_so)
        truoc = chung.app_truoc() if nen else 0
        self.pw = sync_playwright().start()
        try:
            self.ctx = self.pw.chromium.launch_persistent_context(str(ho_so), **tuy_chon_chrome(self.chrome))
        except Exception:
            self.stop()
            raise
        self.ctx.on("page", self._trang_moi)
        co = list(self.ctx.pages)  # không lấy bừa tab đầu: có thể là tab quản lý còn lại
        self.page = (next((p for p in co if _la_zalo(p.url)), None)
                     or next((p for p in co if p.url in ("about:blank", "chrome://newtab/")), None) or self.ctx.new_page())
        if nen:
            self._cua_so(self.page, "minimized")
            self.page.wait_for_timeout(300)  # Chrome tự đòi đứng trước hơi trễ sau khi mở
            chung.tra_focus(truoc)
        self._moc(self.page)
        try:
            self.page.goto(dau_hieu.URL_ZALO)
        finally:
            chung.tra_focus(truoc)
        self._ngam = (truoc, time.monotonic() + CANH_NGAM_GIAY) if nen else None
        return self

    def _canh_ngam(self):
        """Chrome có lúc tự bung và giành focus vài giây sau khi mở: trong CANH_NGAM_GIAY, mỗi nhịp thu nhỏ và trả focus lại.
        ponytail: admin tự bấm Dock mở Chrome bot đúng trong quãng này thì bị thu nhỏ một lần; bấm biểu tượng thì thôi canh."""
        if self._ngam:
            truoc, het = self._ngam
            if time.monotonic() > het:
                self._ngam = None
                return
            self._cua_so(self.page, "minimized")
            chung.tra_focus(truoc)

    def _hien(self, trang):
        """Admin bấm biểu tượng: bỏ thu nhỏ, chọn tab, rồi kích hoạt đúng app Chrome của bot (bring_to_front chỉ đổi tab)."""
        self._ngam = None
        self._cua_so(trang, "normal")
        trang.bring_to_front()
        chung.dua_app_len(self.chrome)

    def _cua_so(self, trang, trang_thai):
        """Thu nhỏ ("minimized") hoặc hiện lại ("normal") cửa sổ chứa `trang` bằng CDP. Cửa sổ đang phóng to thì giữ nguyên."""
        try:
            s = self.ctx.new_cdp_session(trang)
            try:
                w = s.send("Browser.getWindowForTarget")
                if (w["bounds"].get("windowState") == "minimized") != (trang_thai == "minimized"):
                    s.send("Browser.setWindowBounds", {"windowId": w["windowId"], "bounds": {"windowState": trang_thai}})
            finally:
                s.detach()
        except Exception as e:  # noqa: BLE001
            log.warning("doi cua so loi %s", type(e).__name__)

    def _tab_nen(self):
        """Thêm tab mà không bung cửa sổ đang thu nhỏ (ctx.new_page thì bung và giành focus)."""
        s = self.ctx.new_cdp_session(self.page)
        try:
            with self.ctx.expect_page() as moi:
                s.send("Target.createTarget", {"url": "about:blank", "background": True})
            return moi.value
        finally:
            s.detach()

    def _trang_moi(self, page):
        """Chỉ móc trang Zalo. Tab quản lý (và tab khác admin tự mở) không bị nghe, không bị đếm tải trang."""
        if page is not self.page and _la_zalo(page.url):
            self._moc(page)

    def mo_quan_ly(self, cong, kho, nen=False, cu=""):
        """Mở hoặc đưa lên trước tab trang quản lý (nen=True: chỉ mở, không bung cửa sổ). cu: địa chỉ lần trước, giữ phần #.
        Trên tab này bot CHỈ goto, bring_to_front, đọc thuộc tính url, và đóng cùng Chrome: không đọc trang, không evaluate, không móc.
        Link một lần chỉ đi thẳng vào tab: không in, không ghi log (lỗi chỉ ghi tên loại)."""
        goc = self._goc = f"http://127.0.0.1:{cong}/"
        thang = "#" + cu.split("#", 1)[1] if str(cu).startswith(goc) and "#" in cu else ""
        try:
            t = self.qly if self.qly and not self.qly.is_closed() else None
            t = t or next((p for p in self.ctx.pages if p is not self.page and p.url.startswith(goc)), None)
            vao = any(c["name"] == "zb" and kho.cookie_dung(c["value"]) for c in self.ctx.cookies(goc))
            if t is None or not (vao and t.url.startswith(goc)):
                t = t or (self._tab_nen() if nen else self.ctx.new_page())
                t.goto((goc if vao else goc + "?t=" + kho.them_token()) + thang)
            self.qly = t
            if not nen:
                self._hien(t)
            return True
        except Exception as e:  # noqa: BLE001 - chữ lỗi của Playwright chứa link
            log.warning("mo trang quan ly loi %s", type(e).__name__)
            return False

    def url_quan_ly(self):
        """Địa chỉ tab quản lý đang mở, chỉ gốc + phần # (không bao giờ có ?t=). Không có thì chuỗi rỗng."""
        try:
            if self.qly and not self.qly.is_closed() and self._goc and self.qly.url.startswith(self._goc):
                thang = urlsplit(self.qly.url).fragment.split("?")[0]
                return self._goc + ("#" + thang if thang else "")
        except Exception:  # noqa: BLE001
            pass
        return ""

    def reopen(self):
        """Chrome chết hoặc mất kết nối: đóng sạch Playwright cũ rồi mở lại cùng hồ sơ.
        (Thiếu hàm này thì Bridge.reopen mặc định trả True mà KHÔNG mở gì.)"""
        self.stop()
        self._ws_mat_tu = None
        self.hong, self._hosts, self.phan_hoi_cuoi = False, None, {}
        self.start(nen=True)
        return True

    def _moc(self, page):
        goc = luong.moc_websocket(self.doc)

        def ws(w):
            if dau_hieu.ws_hop_le(getattr(w, "url", "")):
                self.ws_mo += 1
                w.on("close", lambda _w: setattr(self, "ws_mo", max(0, self.ws_mo - 1)))
            goc(w)

        page.on("websocket", ws)
        page.on("popup", lambda p: p.close())
        page.on("load", self._tai_trang)

    def _tai_trang(self, _page=None):
        """Mỗi lần trang tải: biến đóng của ham_tab.js mất, lần dùng kế tạo lại và lấy đăng nhập một lần."""
        self.lan_tai_trang += 1
        self._ham, self._hosts = None, None

    def stop(self):
        for o in (self.ctx, self.pw):
            try:
                o and (o.close() if o is self.ctx else o.stop())
            except Exception:  # noqa: BLE001
                pass
        self.ctx = self.pw = self.page = self.qly = self._ham = self._ngam = None
        self.ws_mo = 0

    def alive(self):
        try:
            return bool(self.page) and not self.page.is_closed()
        except Exception:  # noqa: BLE001
            return False

    def dua_len_truoc(self):
        try:
            self._hien(self.page)
        except Exception:  # noqa: BLE001
            pass

    def wait(self, ms):
        self._phuc_vu()
        self._canh_ngam()
        try:
            if self.page:
                return self.page.wait_for_timeout(ms)  # Playwright sync chỉ chạy callback khi gọi API của nó
        except Exception:  # noqa: BLE001
            pass
        time.sleep(ms / 1000.0)

    # ---- gọi hàm trong tab (luồng khác gửi lệnh qua hàng đợi, luồng tạo cầu làm hộ trong wait)
    def _phuc_vu(self):
        while True:
            try:
                op, a, hop = self._hang.get_nowait()
            except queue.Empty:
                return
            try:
                hop["kq"] = self._lenh_that(op, a)
            except BaseException as e:  # noqa: BLE001 - trả nguyên cho luồng gọi
                hop["loi"] = e
            hop["xong"].set()

    def lenh(self, op, a=None):
        if self._chu is None or threading.get_ident() == self._chu:
            return self._lenh_that(op, a)
        hop = {"xong": threading.Event()}
        self._hang.put((op, a, hop))
        if not hop["xong"].wait(30):
            self.hong = True  # không biết lệnh đã chạy chưa: coi như chưa rõ, KHÔNG gửi lại
            raise cau.SendUnconfirmed("luong_cau_khong_tra_loi")
        if "loi" in hop:
            raise hop["loi"]
        return hop["kq"]

    def _lenh_that(self, op, a=None):
        for lan in (1, 2):
            try:
                if self._ham is None:
                    self._ham = self.page.evaluate_handle(HAM_JS)
                r = self._ham.evaluate("(f, x) => f(x[0], x[1])", [op, a])
                break
            except Exception:  # noqa: BLE001 - trang vừa tải lại: tạo lại hàm một lần
                self._ham = None
                if lan == 2:
                    raise
        if not isinstance(r, dict):
            self.hong = True
            raise cau.SendUnconfirmed("phan_hoi_khong_phai_object")
        self.phan_hoi_cuoi = r
        return r

    def hosts(self):
        """Host từ bản đồ dịch vụ, mỗi host phải qua kiem_chuoi host_api rồi mới dùng."""
        if self._hosts is None:
            r = self.lenh("hosts")
            khoa = ("chat", "group", "reaction", "file", "profile", "friend", "group_board", "conversation")  # khớp ham_tab.js (hosts)
            qua = {k: [h for h in r.get(k, []) if dau_hieu.kiem_chuoi("host_api", h)] for k in khoa}
            self._hosts = qua
        return self._hosts

    def goi(self, loai_host, duong, tham=None, **them):
        h = (self.hosts().get(loai_host) or [None])[0]
        if not h:
            return {"ok": False, "loi": "thieu_host"}
        return self.lenh("goi", dict(host=h, duong=duong, tham=tham, **them))

    # ---- đọc
    def fetch_new(self):
        self.doc.rut()
        return [t.day_du() for t in self.doc.lay_tin()]

    # ---- gửi: đích là thread_id trực tiếp, cli_msg_id do Python cấp; KHÔNG gõ vào trang
    def send(self, thread, chu, la_nhom, cli_msg_id, quote=None):
        t = str(thread)
        if self.hong or not dau_hieu.CHI_SO.fullmatch(t) or isinstance(cli_msg_id, bool) or not isinstance(cli_msg_id, int):
            raise cau.UnsafeSendError("khong_xac_minh_duoc_dich")
        tham = {"message": cau.plain(chu), "clientId": cli_msg_id, "ttl": 0}
        tham.update({"visibility": 0, "grid": t} if la_nhom else {"imei": "{imei}", "toid": t})
        duong = "/api/group/sendmsg" if la_nhom else "/api/message/sms"
        if quote:  # trích tin: như zca-js sendMessage có quote (tin chữ: qmsgType 1, qmsg là chữ gốc)
            tham.update(qmsgOwner=str(quote["uid"]), qmsgId=str(quote["msg_id"]), qmsgCliId=str(quote["cli"]), qmsgType=1,
                        qmsgTs=int(quote["gio"]), qmsg=str(quote["chu"]), qmsgTTL=0)
            duong = "/api/group/quote" if la_nhom else "/api/message/quote"
        try:
            r = self.goi("group" if la_nhom else "chat", duong, tham)
        except cau.SendUnconfirmed:
            raise
        except Exception as e:  # noqa: BLE001 - không biết tin đã đi chưa: KHÔNG gửi lại
            log.warning("send khong nhan duoc phan hoi %s", type(e).__name__)
            self.hong = True
            raise cau.SendUnconfirmed("khong_nhan_duoc_phan_hoi") from None
        if r.get("ok") and r.get("ma") == 0:
            self.msg_id_cuoi = cau.tim_msg_id(r.get("du_lieu"))
            return str(cli_msg_id)
        if r.get("khong_ro"):
            self.hong = True
            raise cau.SendUnconfirmed("khong_ro_ket_qua")
        raise cau.UnsafeSendError("zalo_tu_choi:" + str(r.get("ma", r.get("loi")))[:30])

    def send_tep(self, thread, duong, la_nhom, cli_msg_id):
        """Gửi MỘT tệp từ tab (như send: đích là thread_id số, cli do bot cấp, lỗi không rõ thì không gửi lại)."""
        t = str(thread)
        if self.hong or not dau_hieu.CHI_SO.fullmatch(t) or isinstance(cli_msg_id, bool) or not isinstance(cli_msg_id, int):
            raise cau.UnsafeSendError("khong_xac_minh_duoc_dich")
        try:
            self.msg_id_cuoi = tep.gui_tep(self, t, duong, la_nhom, cli_msg_id, self.doc.file_xong)
        except (cau.SendUnconfirmed, cau.UnsafeSendError):
            raise
        except tep.LoiTep as e:
            raise cau.UnsafeSendError(str(e)) from None
        except Exception as e:  # noqa: BLE001 - không biết tệp đã đi chưa: KHÔNG gửi lại
            log.warning("send tep khong nhan duoc phan hoi %s", type(e).__name__)
            self.hong = True
            raise cau.SendUnconfirmed("khong_nhan_duoc_phan_hoi") from None
        return str(cli_msg_id)

    # ---- đợt 4: gọi đúng API web mà zca-js 2.3.0 gọi (addReaction, undo, createPoll, getPollDetail, lockPoll, getGroupMembersInfo)
    def _goi_dich(self, thread, loai_host, duong, tham, **them):
        t = str(thread)
        if self.hong or not dau_hieu.CHI_SO.fullmatch(t):
            raise cau.UnsafeSendError("khong_xac_minh_duoc_dich")
        return self._ket_qua(loai_host, duong, tham, **them)

    def _ket_qua(self, loai_host, duong, tham, **them):
        """Gọi API; trả dữ liệu giải mã. Không rõ kết quả thì SendUnconfirmed (không làm lại), Zalo từ chối thì UnsafeSendError."""
        try:
            r = self.goi(loai_host, duong, tham, **them)
        except cau.SendUnconfirmed:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("goi %s khong nhan duoc phan hoi %s", duong, type(e).__name__)
            self.hong = True
            raise cau.SendUnconfirmed("khong_nhan_duoc_phan_hoi") from None
        if r.get("ok") and r.get("ma") == 0:
            return r.get("du_lieu")
        if r.get("khong_ro"):
            self.hong = True
            raise cau.SendUnconfirmed("khong_ro_ket_qua")
        raise cau.UnsafeSendError("zalo_tu_choi:" + str(r.get("ma", r.get("loi")))[:30])

    def react(self, thread, msg_id, cli, la_nhom, icon):
        ky_hieu, r_type = cam_xuc.tim(icon)
        msg = json.dumps({"rMsg": [{"gMsgID": int(msg_id), "cMsgID": int(cli), "msgType": 1}], "rIcon": ky_hieu, "rType": r_type, "source": 6},
                         separators=(",", ":"))
        tham = {"react_list": [{"message": msg, "clientId": int(self.dong_ho() * 1000)}]}
        tham.update({"grid": str(thread), "imei": "{imei}"} if la_nhom else {"toid": str(thread)})
        self._goi_dich(thread, "reaction", "/api/group/reaction" if la_nhom else "/api/message/reaction", tham)

    def undo(self, thread, msg_id, cli, la_nhom):
        tham = {"msgId": str(msg_id), "clientId": int(self.dong_ho() * 1000), "cliMsgIdUndo": str(cli)}
        tham.update({"grid": str(thread), "visibility": 0, "imei": "{imei}"} if la_nhom else {"toid": str(thread)})
        self._goi_dich(thread, "group" if la_nhom else "chat", "/api/group/undomsg" if la_nhom else "/api/message/undo", tham)

    def poll_create(self, thread, cau_hoi, lua_chon):
        tham = {"group_id": str(thread), "question": str(cau_hoi), "options": [str(x) for x in lua_chon], "expired_time": 0, "pinAct": False,
                "allow_multi_choices": False, "allow_add_new_option": False, "is_hide_vote_preview": False, "is_anonymous": False,
                "poll_type": 0, "src": 1, "imei": "{imei}"}
        pid = _tim_khoa(self._goi_dich(thread, "group", "/api/poll/create", tham), "poll_id")
        if not pid:
            raise cau.SendUnconfirmed("khong_co_poll_id")
        return pid

    def poll_get(self, poll_id):
        d = self._ket_qua("group", "/api/poll/detail", {"poll_id": str(poll_id), "imei": "{imei}"})
        p = _du_lieu(d)
        return {"question": p.get("question", ""), "closed": bool(p.get("closed")),
                "options": [{"content": o.get("content", ""), "votes": o.get("votes", 0)} for o in p.get("options") or [] if isinstance(o, dict)]}

    def poll_lock(self, poll_id):
        self._ket_qua("group", "/api/poll/end", {"poll_id": str(poll_id), "imei": "{imei}"})

    def group_add(self, thread, uids):
        self._goi_dich(thread, "group", "/api/group/invite/v2", {"grid": str(thread), "members": [str(u) for u in uids],
                                                                 "memberTypes": [-1] * len(uids), "imei": "{imei}", "clientLang": "vi"})

    def group_remove(self, thread, uids):
        self._goi_dich(thread, "group", "/api/group/kickout", {"grid": str(thread), "members": [str(u) for u in uids], "imei": "{imei}"})

    def group_rename(self, thread, ten):
        self._goi_dich(thread, "group", "/api/group/updateinfo", {"grid": str(thread), "gname": str(ten), "imei": "{imei}"})

    def note_create(self, thread, chu, ghim):
        tham = {"grid": str(thread), "type": 0, "color": -16777216, "emoji": "", "startTime": -1, "duration": -1,
                "params": json.dumps({"title": str(chu)}, ensure_ascii=False), "repeat": 0, "src": 1, "imei": "{imei}", "pinAct": 1 if ghim else 0}
        d = _du_lieu(self._goi_dich(thread, "group_board", "/api/board/topic/createv2", tham))
        return str(d["id"]) if d.get("id") not in (None, "") else _tim_khoa(d, "topicId")  # topic_id để sửa/bỏ ghim về sau

    def note_edit(self, thread, topic_id, chu, ghim):
        tham = {"grid": str(thread), "type": 0, "color": -16777216, "emoji": "", "startTime": -1, "duration": -1,
                "params": json.dumps({"title": str(chu)}, ensure_ascii=False), "topicId": str(topic_id), "repeat": 0,
                "imei": "{imei}", "pinAct": 1 if ghim else 2}
        self._goi_dich(thread, "group_board", "/api/board/topic/updatev2", tham)

    def note_list(self, thread):
        """Ghi chú của nhóm (board_type 0, 20 mục đầu) theo zca-js getListBoard; chỉ lấy boardType 1 (Note)."""
        d = _du_lieu(self._goi_dich(thread, "group_board", "/api/board/list",
                                    {"group_id": str(thread), "board_type": 0, "page": 1, "count": 20, "last_id": 0, "last_type": 0, "imei": "{imei}"},
                                    lay=True))
        ra = []
        for it in d.get("items") or []:
            x = it.get("data") if isinstance(it, dict) else None
            if not isinstance(x, dict) or it.get("boardType") != 1:
                continue
            p = x.get("params")
            if isinstance(p, str):
                try:
                    p = json.loads(p)
                except ValueError:
                    p = {}
            g = next((x[k] for k in ("pinned", "isPinned", "pin") if k in x), None)  # ponytail: tên cờ ghim chưa đo thật, thiếu thì None
            ra.append({"topic_id": str(x.get("id", "")), "title": str((p or {}).get("title", "")),
                       "da_ghim": bool(g) if g is not None else None})
        return ra

    def pin_conversation(self, thread, la_nhom, ghim):
        self._goi_dich(thread, "conversation", "/api/pinconvers/updatev2",
                       {"actionType": 1 if ghim else 2, "conversations": [("g" if la_nhom else "u") + str(thread)]})

    def find_user(self, phone):
        p = "".join(c for c in str(phone) if c.isdigit())
        p = "84" + p[1:] if p.startswith("0") else p
        d = _du_lieu(self._ket_qua("friend", "/api/friend/profile/get",
                                   {"phone": p, "avatar_size": 120, "language": "vi", "imei": "{imei}", "reqSrc": 40}, lay=True))
        uid = d.get("uid") or d.get("userId")
        if not uid:
            return None
        return {"id": str(uid), "displayName": str(d.get("display_name") or d.get("displayName") or d.get("zalo_name") or ""),
                "avatar": str(d.get("avatar") or "")}

    def friend_request(self, uid, msg):
        u = str(uid)
        if self.hong or not dau_hieu.CHI_SO.fullmatch(u):
            raise cau.UnsafeSendError("khong_xac_minh_duoc_dich")
        self._ket_qua("friend", "/api/friend/sendreq", {"toid": u, "msg": str(msg), "reqsrc": 30, "imei": "{imei}", "language": "vi",
                                                         "srcParams": json.dumps({"uidTo": u})})

    def members(self, uids):
        ra = []
        for i in range(0, len(uids), 100):
            tham = {"friend_pversion_map": [u if u.endswith("_0") else u + "_0" for u in uids[i:i + 100]]}
            d = _du_lieu(self._ket_qua("profile", "/api/social/group/members", tham, lay=True))
            for u, p in ((d.get("profiles") if isinstance(d.get("profiles"), dict) else d) or {}).items():
                if isinstance(p, dict) and (p.get("displayName") or p.get("zaloName") or p.get("avatar")):
                    ra.append({"id": str(p.get("id") or u).removesuffix("_0"), "displayName": str(p.get("displayName") or ""),
                               "zaloName": str(p.get("zaloName") or ""), "avatar": str(p.get("avatar") or "")})
        return ra

    def get_bot_profile(self):
        try:
            r = self.lenh("me")
            uid, ten = str(r.get("uid") or ""), str(r.get("ten") or "")
            return uid, ten or (self._ten_tu_ho_so() if uid else "")
        except Exception as e:  # noqa: BLE001
            log.warning("lay ho so bot loi %s", type(e).__name__)
            return "", ""

    def _ten_tu_ho_so(self):
        """getLoginInfo có thể không kèm tên hiển thị: hỏi hồ sơ tài khoản (GET me-v2)."""
        try:
            r = self.goi("profile", "/api/social/profile/me-v2")
            p = (((r.get("du_lieu") or {}).get("data") or {}).get("profile")) or {}
            return str(p.get("display_name") or p.get("displayName") or p.get("zalo_name") or "")[:80]
        except Exception:  # noqa: BLE001
            return ""

    def list_groups(self):
        """[(id, tên)] nhóm (chỉ đọc) qua getlg/getmg-v2."""
        try:
            lg = self.lenh("goi", dict(host=self.hosts()["group"][0], duong="/api/group/getlg/v4"))
            ids = list((((lg.get("du_lieu") or {}).get("data") or {}).get("gridVerMap") or {}))
            ra = []
            for i in range(0, len(ids), 50):
                tham = {"gridVerMap": json.dumps({x: 0 for x in ids[i:i + 50]})}
                mg = self.goi("group", "/api/group/getmg-v2", tham)
                for gid, g in ((((mg.get("du_lieu") or {}).get("data") or {}).get("gridInfoMap")) or {}).items():
                    ra.append((str(gid), str(g.get("name") or "")))
            return ra
        except Exception as e:  # noqa: BLE001
            log.warning("dong bo nhom loi %s", type(e).__name__)
            return []

    # ---- tình trạng
    def phien(self, uid_da_biet=""):
        """dang_nhap | dang_xuat | doi_nick. doi_nick: uid trong tab khác uid đã biết của bot."""
        try:
            co_app = self.page.locator(dau_hieu.APP_GOC).count() > 0
            trang = dau_hieu.trang_dang_nhap(self.page.url, co_app)
            if trang == "dang_nhap":
                uid = self.page.evaluate(dau_hieu.JS_UID_BOT)
                return "doi_nick" if uid_da_biet and uid and str(uid) != str(uid_da_biet) else "dang_nhap"
            return "dang_xuat" if trang == "qr" else None
        except Exception:  # noqa: BLE001
            return None

    def ket_noi(self, gio_ws=60):
        """song | mat. mat khi Chrome đóng, tab không còn ở chat.zalo.me, hoặc không còn WebSocket zalo.me quá gio_ws giây."""
        if not self.alive() or (urlparse(str(self.page.url)).hostname or "") != "chat.zalo.me":
            return "mat"
        if self.ws_mo > 0:
            self._ws_mat_tu = None
            return "song"
        self._ws_mat_tu = getattr(self, "_ws_mat_tu", None) or self.dong_ho()
        return "mat" if self.dong_ho() - self._ws_mat_tu >= gio_ws else "song"

    def health(self):
        return {"ket_noi": self.ket_noi(), "phien": self.phien() or "dang_nhap", "lan_tai_trang": self.lan_tai_trang,
                "lan_lay_dang_nhap": self.phan_hoi_cuoi.get("lan_lay_dang_nhap", 0)}
