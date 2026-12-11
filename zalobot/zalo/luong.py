"""Đọc luồng WebSocket trang Zalo nhận: tách khung, giải mã AES-GCM/inflate, chuẩn hoá tin. Khoá phiên chỉ nằm trong RAM của
bộ đọc (thuộc tính riêng): không log, không DB, không STATUS. Lỗi giải mã chỉ ghi loại lỗi, không bao giờ nội dung."""

import base64
import binascii
import hashlib
import json
import logging
import os
import re
import time
import zlib
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import unquote

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from zalobot.zalo.dau_hieu import so_nguyen_chuoi, ws_hop_le

log = logging.getLogger("luong")
CMD_BAT_TAY, CMD_TIN_RIENG, CMD_TIN_NHOM = 1, 501, 521
CMD_LAY_RIENG, CMD_LAY_NHOM = 510, 511  # Zalo web đẩy lại tin cũ (sub=1) khi nối lại: lưu với lay_lai, không đi vào gom lô
DO_DAI_KHOA = (16, 24, 32)
TOI_DA_INFLATE = 8_000_000
HANG_DOI_TOI_DA = 5000


class LoiKhung(Exception):
    """__str__ chỉ có loại lỗi, không chứa dữ liệu."""

    def __init__(self, loai="khung"):
        super().__init__(loai)
        self.loai = loai

    def __str__(self):
        return f"{type(self).__name__}({self.loai})"


class QuaLon(LoiKhung):
    pass


class ChuaCoKhoa(LoiKhung):
    pass


@dataclass
class Khung:
    cmd: int
    sub: int
    than: dict = field(repr=False)
    dai: int = 0


def _json_obj(raw):
    try:
        o = json.loads(raw)
    except Exception:  # noqa: BLE001
        raise LoiKhung("json") from None
    if not isinstance(o, dict):
        raise LoiKhung("json_dang")
    return o


def tach_khung(payload, khi_co_khoa=None):
    """str bắt đầu '{' -> JSON thẳng, cmd nằm trong JSON; str khác -> base64 -> byte; byte = 1 phiên bản + 2 cmd (LE) + 1 sub + JSON.
    Khoá 'key' bị RÚT khỏi thân ngay và trao cho khi_co_khoa."""
    if isinstance(payload, str):
        if payload.lstrip().startswith("{"):
            than = _json_obj(payload)
            cmd = than.get("cmd")
            if isinstance(cmd, int) and not isinstance(cmd, bool):
                fr = Khung(cmd, 0, than, len(payload))
            else:
                fr = Khung(CMD_BAT_TAY if ("cmd" not in than and "key" in than) else 0, 0, than, len(payload))
        else:
            try:
                return tach_khung(base64.b64decode(payload, validate=False), khi_co_khoa)
            except (binascii.Error, ValueError):
                raise LoiKhung("base64") from None
    elif isinstance(payload, (bytes, bytearray, memoryview)):
        b = bytes(payload)
        if len(b) < 5:
            raise LoiKhung("header_ngan")
        fr = Khung(int.from_bytes(b[1:3], "little"), b[3], _json_obj(b[4:]), len(b))
    else:
        raise LoiKhung("kieu")
    if "key" in fr.than:
        k = fr.than.pop("key")
        if khi_co_khoa is not None and fr.cmd == CMD_BAT_TAY:
            khi_co_khoa(k)
    return fr


def _b64(s):
    try:
        return base64.b64decode(unquote(s) if "%" in s else s, validate=False)
    except (binascii.Error, ValueError):
        raise LoiKhung("base64") from None


def _inflate(du, toi_da):
    """Nhận zlib, gzip hoặc deflate thô; đọc CÓ GIỚI HẠN (không giải hết rồi mới đo)."""
    for wbits in (zlib.MAX_WBITS | 32, -zlib.MAX_WBITS):
        d = zlib.decompressobj(wbits)
        try:
            out = d.decompress(du, toi_da + 1)
        except zlib.error:
            continue
        if len(out) > toi_da or d.unconsumed_tail:
            raise QuaLon("inflate")
        return out
    raise LoiKhung("inflate")


def giai_ma(than, khoa, toi_da=TOI_DA_INFLATE):
    """encrypt 0 thường · 1 base64+inflate · 2 base64+AES-GCM+inflate · 3 base64+AES-GCM (16 byte iv, 16 byte aad, bản mã+thẻ)."""
    enc, data = than.get("encrypt", 0), than.get("data")
    if enc == 0:
        if isinstance(data, dict):
            return data
        if isinstance(data, str):
            return _json_obj(data)
        raise LoiKhung("data")
    if not isinstance(data, str):
        raise LoiKhung("data")
    if enc == 1:
        return _json_obj(_inflate(_b64(data), toi_da))
    if enc not in (2, 3):
        raise LoiKhung("encrypt")
    if khoa is None:
        raise ChuaCoKhoa("chua_co_khoa")
    raw = _b64(data)
    if len(raw) < 33:
        raise LoiKhung("ngan")
    try:
        ro = AESGCM(bytes(khoa)).decrypt(bytes(raw[:16]), bytes(raw[32:]), bytes(raw[16:32]))
    except Exception:  # noqa: BLE001
        raise LoiKhung("giai_ma") from None
    return _json_obj(_inflate(ro, toi_da) if enc == 2 else ro)


@dataclass
class Tin:
    thread: str
    msg_id: str
    cli_msg_id: str
    uid: str
    ten: str
    la_nick_bot: bool
    chu: str = field(repr=False)
    gio: int  # mili giây
    loai: str  # nhom | rieng
    lay_lai: bool = False  # tin cũ Zalo đẩy lại (510/511): lưu bù, không gom lô, không trả lời
    nhan_dien: str = ""  # uid0 | bot_uid | "": tin của nick bot nhận ra theo uidFrom "0" hay theo bot_uid
    lien_ket: str = field(default="", repr=False)  # link CDN của ảnh/tệp/voice/video (content dạng object có href)
    ten_tep: str = field(default="", repr=False)
    kieu_tep: str = ""  # anh | tep | voice | video
    khung: str = field(default="", repr=False)  # khung Zalo gốc (JSON) cho bảng tin_tho

    def dict(self):
        return dict(thread=self.thread, msg_id=self.msg_id, cli_msg_id=self.cli_msg_id, uid=self.uid, ten=self.ten,
                    la_nick_bot=self.la_nick_bot, chu=self.chu, gio=self.gio, loai=self.loai)

    def day_du(self):
        return {**self.dict(), "nhan_dien": self.nhan_dien, "lay_lai": self.lay_lai, "lien_ket": self.lien_ket,
                "ten_tep": self.ten_tep, "kieu_tep": self.kieu_tep, "khung": self.khung}


GIU_CHUOI = {"msgType", "cmd", "status", "st", "at", "ttl", "notify", "action", "actionId", "type"}  # trường kỹ thuật: giữ giá trị chữ
LA_ID = re.compile(r"(^|[a-z_])ids?$|^uid|^id[A-Z]|^uin$", re.I)


def che_khung(o, khoa=""):
    """Bản che của một khung đã giải mã để so khung bằng mắt: giữ tên khoá (mọi cấp, kể cả content dạng object), số và bool;
    chuỗi chỉ giữ ở trường kỹ thuật (GIU_CHUOI); id/uid -> băm ngắn; mọi chuỗi khác (chữ tin, tên, link) -> độ dài."""
    if isinstance(o, dict):
        return {k: che_khung(v, str(k)) for k, v in o.items()}
    if isinstance(o, list):
        return [che_khung(x, khoa) for x in o]
    if LA_ID.search(khoa) and o is not None:
        return hashlib.sha256(str(o).encode()).hexdigest()[:8]
    if isinstance(o, str) and khoa not in GIU_CHUOI:
        return "<%d ky tu>" % len(o)
    return o


KIEU_TEP = (("photo", "anh"), ("voice", "voice"), ("video", "video"), ("file", "tep"))


def dinh_kem(noi_dung, loai_tin):
    """Content dạng object của tin đính kèm -> (kiểu, link, tên tệp); không phải ảnh/tệp/voice/video hoặc không có link http(s) -> ("", "", "")."""
    if not isinstance(noi_dung, dict):
        return "", "", ""
    link = next((noi_dung[k] for k in ("href", "normalUrl", "hdUrl") if isinstance(noi_dung.get(k), str)), "")
    kieu = next((v for k, v in KIEU_TEP if k in str(loai_tin).lower()), "")
    if not kieu or not link.startswith(("https://", "http://")) or len(link) > 2000:
        return "", "", ""
    ten = noi_dung.get("title")
    return kieu, link, ten[:200] if isinstance(ten, str) else ""


def the_loai(t):
    return "[" + (re.sub(r"[^a-z0-9._-]", "", str(t if t is not None else "").lower())[:32] or "tep") + "]"


class BoDoc:
    """Bộ đọc khung thật. Khoá phiên (self._khoa) chỉ ở RAM; handshake sau thay khoá trước."""

    def __init__(self, bot_uid="", toi_da=TOI_DA_INFLATE, dong_ho=time.time):
        self.bot_uid, self.toi_da, self.dong_ho = str(bot_uid or ""), toi_da, dong_ho
        self._khoa = None
        self.cho = deque(maxlen=HANG_DOI_TOI_DA)  # khung thô chờ xử lý (móc Playwright chỉ append)
        self.tin = deque()
        self.dem = dict(khung=0, tin=0, lay_lai=0, loi_giai_ma=0, qua_lon=0, chua_khoa=0, thieu_id=0, bat_tay=0, chuoi_loi=0)
        self.dem_cmd = {}  # "cmd:sub" -> số khung (chỉ đếm, không giữ nội dung): đo xem Zalo web có đẩy tin cũ (510/511) lúc nối lại không
        self.khung_cuoi = None
        self.file_xong = {}  # fileId -> link tệp do Zalo báo (khung 601 act_type file_done): gửi tệp qua tab chờ khung này

    def __repr__(self):
        return f"BoDoc(co_khoa={self._khoa is not None}, khung={self.dem['khung']}, tin={self.dem['tin']})"

    __str__ = __repr__

    def co_khoa(self):
        return self._khoa is not None

    def _nhan_khoa(self, k):
        try:
            kb = base64.b64decode(k, validate=False) if isinstance(k, str) else b""
        except (binascii.Error, ValueError):
            kb = b""
        if len(kb) not in DO_DAI_KHOA:
            raise LoiKhung("do_dai_khoa")
        self._khoa = bytes(kb)

    def them(self, payload):
        """Từ móc Playwright: bắt tay xử lý ngay (khoá phải có trước khung tin), còn lại xếp hàng."""
        try:
            if tach_khung(payload).cmd == CMD_BAT_TAY:
                return self.xu_ly(payload)
        except LoiKhung:
            pass
        self.cho.append(payload)

    def rut(self, gioi_han=None):
        n = 0
        while self.cho and (gioi_han is None or n < gioi_han):
            self.xu_ly(self.cho.popleft())
            n += 1
        return n

    def xu_ly(self, payload):
        self.dem["khung"] += 1
        self.khung_cuoi = self.dong_ho()
        try:
            fr = tach_khung(payload, self._nhan_khoa)
        except LoiKhung as e:
            self.dem["loi_giai_ma"] += 1
            log.warning("khung lỗi: %s", e)
            return
        k = f"{fr.cmd}:{fr.sub}"
        self.dem_cmd[k] = self.dem_cmd.get(k, 0) + 1
        if fr.cmd == CMD_BAT_TAY:
            self.dem["bat_tay"] += 1
            return
        if fr.cmd == 601 and fr.sub == 0:
            return self._file_xong(fr)
        lay = fr.cmd in (CMD_LAY_RIENG, CMD_LAY_NHOM) and fr.sub == 1
        if fr.cmd not in (CMD_TIN_RIENG, CMD_TIN_NHOM) and not lay:
            return
        nhom = fr.cmd in (CMD_TIN_NHOM, CMD_LAY_NHOM)
        ten_ds = "groupMsgs" if nhom else "msgs"
        try:
            data = giai_ma(fr.than, self._khoa, self.toi_da)
            self._chan_doan(fr, data)
            trong = data.get("data") if isinstance(data.get("data"), dict) else data
            ds = trong.get(ten_ds) or data.get(ten_ds) or []
            if not isinstance(ds, list):
                raise LoiKhung("msgs")
        except ChuaCoKhoa:
            self.dem["chua_khoa"] += 1
            return
        except QuaLon:
            self.dem["qua_lon"] += 1
            return
        except LoiKhung as e:
            self.dem["loi_giai_ma"] += 1
            log.warning("khung lỗi: %s", e)
            return
        for it in ds:
            t = self.chuan_hoa(it, nhom)
            if t:
                t.lay_lai = lay
                self.dem["lay_lai" if lay else "tin"] += 1
                self.tin.append(t)

    def _file_xong(self, fr):
        try:
            data = giai_ma(fr.than, self._khoa, self.toi_da)
            trong = data.get("data") if isinstance(data.get("data"), dict) else data
            for c in trong.get("controls") or []:
                nd = c.get("content") if isinstance(c, dict) else None
                if isinstance(nd, dict) and nd.get("act_type") == "file_done" and isinstance(nd.get("data"), dict):
                    self.file_xong[str(nd.get("fileId"))] = str(nd["data"].get("url") or "")
        except (LoiKhung, AttributeError):
            pass

    def _chan_doan(self, fr, data):
        """Cờ chẩn đoán, MẶC ĐỊNH TẮT: đặt ZALOBOT_CHAN_KHUNG=<tệp> thì ghi khung 501/521/510/511 đã che (che_khung),
        để so khung tin thường với tin chuyển tiếp."""
        duong = os.environ.get("ZALOBOT_CHAN_KHUNG")
        if duong:
            try:
                with os.fdopen(os.open(duong, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as f:
                    f.write(json.dumps({"cmd": fr.cmd, "sub": fr.sub, "data": che_khung(data)}, ensure_ascii=False) + "\n")
            except OSError:
                pass

    def chuan_hoa(self, it, nhom):
        if not isinstance(it, dict):
            return None
        d = it.get("data") if isinstance(it.get("data"), dict) else it
        mid = d.get("msgId") or d.get("cliMsgId") or d.get("globalMsgId")
        tu, den = so_nguyen_chuoi(d.get("uidFrom")), so_nguyen_chuoi(d.get("idTo"))
        if not mid:
            self.dem["thieu_id"] += 1
            return None
        if tu is None or den is None:
            self.dem["chuoi_loi"] += 1
            return None
        la_bot = tu == "0" or (bool(self.bot_uid) and tu == self.bot_uid)
        noi_dung = d.get("content")
        try:
            gio = int(d.get("ts") or 0)
        except (TypeError, ValueError):
            gio = 0
        ten = d.get("dName")
        kieu, link, ten_tep = dinh_kem(noi_dung, d.get("msgType"))
        return Tin(
            thread=den if (nhom or la_bot) else tu,
            msg_id=str(mid),
            cli_msg_id=str(d.get("cliMsgId") or ""),
            uid=self.bot_uid if tu == "0" else tu,
            ten=str(ten) if ten else "",
            la_nick_bot=la_bot,
            chu=noi_dung if isinstance(noi_dung, str) else the_loai(d.get("msgType")),
            gio=gio,
            loai="nhom" if nhom else "rieng",
            nhan_dien="uid0" if tu == "0" else "bot_uid" if la_bot else "",
            lien_ket=link, ten_tep=ten_tep, kieu_tep=kieu,
            khung=json.dumps(d, ensure_ascii=False, default=str),
        )

    def lay_tin(self, n=None):
        out = []
        while self.tin and (n is None or len(out) < n):
            out.append(self.tin.popleft())
        return out

    def suc_khoe(self, dang_nhap_luc=None, gio_im=600, gio_khong_khoa=60):
        """(ok, mã): '', thieu_khoa, giai_ma_hong, im. Không phải căn cứ để mở lại Chrome (chỉ ket_noi=mat mới mở lại)."""
        bay_gio = self.dong_ho()
        if self._khoa is None and dang_nhap_luc is not None and bay_gio - dang_nhap_luc >= gio_khong_khoa:
            return False, "thieu_khoa"
        return True, ""


def moc_websocket(bo_doc):
    """Hàm cho page.on('websocket'): chỉ gắn móc cho URL *.zalo.me; không mở, không gửi gì."""

    def khi_ws(ws):
        if ws_hop_le(getattr(ws, "url", "")):
            ws.on("framereceived", lambda payload: bo_doc.them(payload))

    return khi_ws


def doc_khung_thu(bot_uid, khung):
    """Dùng cho ca hộp đen chuan_hoa_khung: nạp danh sách {"chu"} hoặc {"byte_b64"}, trả danh sách tin (dict)."""
    r = BoDoc(bot_uid)
    for k in khung:
        if "byte_b64" in k:
            try:
                payload = base64.b64decode(k["byte_b64"], validate=False)
            except (binascii.Error, ValueError):
                continue
        else:
            payload = k.get("chu")
        r.xu_ly(payload)
    return [t.dict() for t in r.lay_tin()]
