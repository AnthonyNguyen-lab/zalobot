"""Tự cập nhật (đợt 20), phần C1: đọc Release, so bản, đối sha256.

Hàm thuần: không gọi mạng, không đọc đĩa (trừ doi_sha băm một tệp có sẵn). Mọi chỗ gọi mạng nhận
tham số `mo` ở các phần sau, để bộ kiểm truyền hàm giả.

Luật: URL tải chỉ lấy từ `assets[]` của Release và phải đúng tiền tố repo + đúng tag. TUYỆT ĐỐI
không đọc URL từ `body` (ghi chú phát hành chỉ để HIỂN THỊ).
"""

import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
import urllib.request
from urllib.parse import urlsplit

REPO = "AnthonyNguyen-lab/zalobot"
TIEN_TO = "https://github.com/AnthonyNguyen-lab/zalobot/releases/download/"
HOST_TAI = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")

MAU_BAN = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
MAU_SHA = re.compile(r"^([0-9a-fA-F]{64})(?:  | \*)(.+)$")
KHUC = 1 << 20
TOI_DA_SHA = 1024
TOI_DA_GHI_CHU = 20000


class LoiCapNhat(Exception):
    """Lỗi cập nhật: chữ tiếng Việt, ngắn, không chứa đường đầy đủ của người dùng."""


def so_ban(s):
    """'0.12.0' hoặc 'v0.12.0' -> (0, 12, 0). Sai dạng ('v1.2', '0.12.0-rc') -> None."""
    if not isinstance(s, str):
        return None
    m = MAU_BAN.match(s.strip())
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def moi_hon(a, b):
    """a mới hơn b theo bộ số. Một bên sai dạng thì False (không so chuỗi)."""
    x, y = so_ban(a), so_ban(b)
    return bool(x and y and x > y)


def url_hop_le(url, ban):
    """Đúng tiền tố repo + tag `ban`, sau đó chỉ MỘT tên tệp (không / ? # ..)."""
    if not isinstance(url, str) or not isinstance(ban, str) or not ban:
        return False
    dau = TIEN_TO + "v" + ban + "/"
    if not url.startswith(dau):
        return False
    ten = url[len(dau):]
    if not ten or ".." in ten:
        return False
    return not any(c in ten for c in "/\\?#")


def host_tai_hop_le(url):
    """https và host (hạ chữ thường) thuộc HOST_TAI. Soát mỗi lần chuyển hướng."""
    try:
        u = urlsplit(str(url))
    except ValueError:
        return False
    return u.scheme == "https" and (u.hostname or "").lower() in HOST_TAI


def doc_release(d):
    """JSON của /repos/{REPO}/releases/latest -> {ban, ghi_chu, zip, sha, ten_zip}, hoặc None nếu tag sai dạng."""
    if not isinstance(d, dict):
        return None
    so = so_ban(d.get("tag_name"))
    if not so:
        return None
    ban = "%d.%d.%d" % so
    ten_zip = "ZaloBot-" + ban + ".zip"
    ra = {"ban": ban, "ghi_chu": str(d.get("body") or "")[:TOI_DA_GHI_CHU], "zip": None, "sha": None,
          "ten_zip": ten_zip}
    for a in d.get("assets") or []:
        if not isinstance(a, dict):
            continue
        ten, url = a.get("name"), a.get("browser_download_url")
        if ten in (ten_zip, ten_zip + ".sha256") and url_hop_le(url, ban):
            ra["zip" if ten == ten_zip else "sha"] = url
    return ra


def doc_sha(chu, ten_zip):
    """Nội dung tệp .sha256 -> hex chữ thường. Dòng đầu phải là '<64 hex>  <tên>' (hoặc ' *<tên>') đúng tên zip."""
    if isinstance(chu, str):
        chu = chu.encode("utf-8", "replace")
    if len(chu) > TOI_DA_SHA:
        raise LoiCapNhat("tệp sha256 quá lớn")
    try:
        dong = chu.decode("utf-8")
    except UnicodeDecodeError:
        raise LoiCapNhat("tệp sha256 không đọc được") from None
    dong = (dong.split("\n") or [""])[0].rstrip("\r").strip()
    m = MAU_SHA.match(dong)
    if not m or m.group(2) != ten_zip:
        raise LoiCapNhat("tệp sha256 không khớp tên tệp cài")
    return m.group(1).lower()


def doi_sha(duong, hex_mong):
    """Băm tệp theo khúc 1 MB rồi so bằng hmac.compare_digest. Lệch thì LoiCapNhat."""
    h = hashlib.sha256()
    with open(duong, "rb") as f:
        while True:
            k = f.read(KHUC)
            if not k:
                break
            h.update(k)
    if not hmac.compare_digest(h.hexdigest(), str(hex_mong).strip().lower()):
        raise LoiCapNhat("sha256 không khớp")

# --- C2: Giải zip an toàn ---

TEN_WINDOWS_CAM = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
}

MAU_VERSION_ZIP = re.compile(r"__version__\s*=\s*[\x27\x22]([^\x27\x22]+)[\x27\x22]")


def _ten_hop_le_zip(ten):
    if not ten or not isinstance(ten, str):
        return False
    if ten.startswith("/") or ten.startswith("\\") or ":" in ten:
        return False
    phan = [p for p in re.split(r"[/\\]", ten) if p]
    if not phan or any(p == ".." for p in phan):
        return False
    for p in phan:
        p_up = p.upper()
        goc = p_up.split(".")[0]
        if goc in TEN_WINDOWS_CAM:
            return False
        if p.endswith(".") or p.endswith(" "):
            return False
        if any(ord(c) < 32 or ord(c) == 127 for c in p):
            return False
    return True


def giai_zip_an_toan(duong_zip, dich, ban):
    """Giải zip an toàn vào thư mục `dich` (chưa được tồn tại). Mọi lỗi đều thành LoiCapNhat."""
    import shutil
    import zipfile
    from pathlib import Path
    from secrets import token_hex

    duong_zip = Path(duong_zip)
    dich = Path(dich)
    if dich.exists():
        raise LoiCapNhat("thư mục đích đã tồn tại")

    if not duong_zip.exists() or duong_zip.stat().st_size > 50 * 1024 * 1024:
        raise LoiCapNhat("tệp zip không tồn tại hoặc quá 50MB")

    try:
        zf = zipfile.ZipFile(duong_zip, "r")
    except Exception:
        raise LoiCapNhat("tệp zip không đọc được") from None

    tam_dir = None
    try:
        infor = zf.infolist()
        if len(infor) > 5000:
            raise LoiCapNhat("quá nhiều mục trong zip")

        tong_size = sum(i.file_size for i in infor)
        if tong_size > 200 * 1024 * 1024:
            raise LoiCapNhat("tổng dung lượng giải nén quá 200MB")

        co_run = False
        co_init = False
        co_lock = False

        for i in infor:
            nom = i.filename
            if not _ten_hop_le_zip(nom):
                raise LoiCapNhat("tên mục trong zip không hợp lệ")

            if ((i.external_attr >> 16) & 0o170000) == 0o120000:
                raise LoiCapNhat("zip chứa symlink")

            if nom == "run.py":
                co_run = True
            elif nom == "zalobot/__init__.py":
                co_init = True
            elif nom == "requirements.lock":
                co_lock = True

        if not (co_run and co_init and co_lock):
            raise LoiCapNhat("zip thiếu tệp bắt buộc")

        tam_dir = dich.parent / (".zalobot-tai-" + token_hex(6))
        os.makedirs(tam_dir, exist_ok=True)
        goc_tam = tam_dir.resolve()

        for i in infor:
            nom = i.filename
            target_path = tam_dir / nom
            # Soát đường dẫn TRƯỚC khi tạo thư mục nào, không thì mục xấu tạo được thư mục ngoài đích.
            if not target_path.resolve().is_relative_to(goc_tam):
                raise LoiCapNhat("đường dẫn ngoài thư mục đích")
            target_path.parent.mkdir(parents=True, exist_ok=True)

            if i.is_dir():
                target_path.mkdir(exist_ok=True)
                continue

            da_ghi = 0
            with zf.open(i) as src, open(target_path, "wb") as dst:
                while True:
                    buf = src.read(KHUC)
                    if not buf:
                        break
                    da_ghi += len(buf)
                    if da_ghi > i.file_size:
                        raise LoiCapNhat("zip bom: vượt quá dung lượng khai báo")
                    dst.write(buf)

        init_path = tam_dir / "zalobot" / "__init__.py"
        init_txt = init_path.read_text(encoding="utf-8", errors="ignore")
        m_ver = MAU_VERSION_ZIP.search(init_txt)
        if not m_ver or m_ver.group(1).strip() != ban:
            raise LoiCapNhat("phiên bản trong zip không khớp")

        os.replace(tam_dir, dich)
        tam_dir = None  # đã đổi tên thành dich, đừng dọn nữa
        return dich

    except LoiCapNhat:
        raise
    except Exception as e:
        # Zip hỏng, CRC sai, lỗi đĩa… đều phải ra LoiCapNhat cho tầng trên, không để lọt lỗi thô.
        raise LoiCapNhat("zip hỏng: " + type(e).__name__) from None
    finally:
        zf.close()
        if tam_dir is not None:
            shutil.rmtree(tam_dir, ignore_errors=True)

# --- C3: kiểm bản mới (gọi GitHub Releases API) ---

API_MAC_DINH = "https://api.github.com"
NHIP_KIEM = 600      # giây: hai lần kiểm cách nhau ít nhất chừng này (trừ khi ép)
NHIP_NGAY = 86400    # giây: quá chừng này thì vòng chính tự kiểm
NHIP_LOI = 3600      # giây: mạng hỏng thì vòng nền thử lại tối đa 1 lần/giờ
TOI_DA_JSON = 1 << 20


def bo_kiem():
    """Bộ kiểm phải BẬT CỜ này mới được đổi địa chỉ GitHub; thiếu cờ thì mọi biến ZALOBOT_GH_* bị bỏ qua."""
    return os.environ.get("ZALOBOT_BO_KIEM") == "1"


def _api_goc():
    if not bo_kiem():
        return API_MAC_DINH
    return (os.environ.get("ZALOBOT_GH_API") or API_MAC_DINH).rstrip("/")


def lay_release(mo=None, ban_hien=""):
    """GET releases/latest (chỉ đọc, không token) -> kết quả doc_release, hoặc ném LoiCapNhat.
    Chỗ DUY NHẤT gọi GitHub Releases API (KiemBan.kiem và CapNhat đều đi qua đây)."""
    mo = mo or urllib.request.urlopen
    url = _api_goc() + "/repos/" + REPO + "/releases/latest"
    req = urllib.request.Request(url, headers={"User-Agent": "ZaloBot/" + str(ban_hien or ""),
                                              "Accept": "application/vnd.github+json"})
    try:
        with mo(req, timeout=10) as r:
            than = r.read(TOI_DA_JSON + 1)
        if len(than) > TOI_DA_JSON:
            raise ValueError("qua lon")
        ra = doc_release(json.loads(than.decode("utf-8")))
    except (OSError, ValueError) as e:
        raise LoiCapNhat("không đọc được Release: %s" % type(e).__name__) from None
    if ra is None:
        raise LoiCapNhat("Release không đúng dạng")
    return ra


class KiemBan:
    """Hỏi GitHub Releases xem có bản mới. Không token, không tự cài gì."""

    def __init__(self, ban_hien, mo=None, dong_ho=time.time):
        self.ban_hien = str(ban_hien or "")
        self.mo = mo or urllib.request.urlopen
        self.dong_ho = dong_ho
        self.ket_qua = None   # dict lần kiểm gần nhất
        self.luc = None       # giây, lúc kiểm THÀNH CÔNG gần nhất
        self.lan_thu = None   # giây, lúc THỬ gần nhất (thành công hay lỗi đều tính)
        self._khoa = threading.Lock()

    def kiem(self, ep=False):
        """Trả {co_moi, ban, ghi_chu, cap_nhat_duoc, loi, luc}. Nhịp 600 giây; ep=True thì kiểm luôn."""
        with self._khoa:
            now = self.dong_ho()
            # Nhịp tính theo lần THỬ gần nhất: mất mạng thì cũng không gọi mạng liên tục
            if not ep and self.ket_qua is not None and self.lan_thu is not None and now - self.lan_thu < NHIP_KIEM:
                return self.ket_qua
            self.lan_thu = now
            ra = {"co_moi": False, "ban": None, "ghi_chu": "", "cap_nhat_duoc": False, "loi": None, "luc": int(now)}
            try:
                rel = lay_release(self.mo, self.ban_hien)
                if rel is None:
                    ra["loi"] = "Release không đúng dạng"
                    logging.getLogger("cap_nhat").info("kiem ban moi: release sai dang")
                else:
                    ra["ban"] = rel["ban"]
                    ra["ghi_chu"] = rel["ghi_chu"]
                    ra["cap_nhat_duoc"] = bool(rel["zip"] and rel["sha"])
                    ra["co_moi"] = moi_hon(rel["ban"], self.ban_hien)
                    self.luc = now
            except Exception as e:  # noqa: BLE001 - mạng hỏng, JSON hỏng: im lặng, chỉ ghi lỗi ngắn
                ra["loi"] = "không kiểm được bản mới: " + type(e).__name__
                logging.getLogger("cap_nhat").info("kiem ban moi loi %s", type(e).__name__)
            self.ket_qua = ra
            return ra

    def can_kiem_ngay(self):
        """Quá 24 giờ từ lần THÀNH CÔNG cuối VÀ quá NHIP_LOI từ lần THỬ cuối.
        Nhờ vế sau: mất mạng thì vòng nền thử lại tối đa 1 lần/giờ, không phải mỗi phút.
        Chưa kiểm lần nào thì True."""
        now = self.dong_ho()
        if self.lan_thu is None:
            return True
        if now - self.lan_thu < NHIP_LOI:
            return False
        return self.luc is None or (now - self.luc) >= NHIP_NGAY


_mot_kiem_ban = None


def kiem_ban_dung_chung():
    """Một KiemBan cho cả tiến trình: vòng nền và /api/ban-moi dùng chung nhịp 600 giây."""
    global _mot_kiem_ban
    if _mot_kiem_ban is None:
        from zalobot import __version__ as ver_hien
        _mot_kiem_ban = KiemBan(ver_hien)
    return _mot_kiem_ban
