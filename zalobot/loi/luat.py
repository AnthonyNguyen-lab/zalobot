"""Máy ghép luật (đợt 5): soát bộ luật trong <dữ liệu>/luat/, ghép "bản đọc" cho từng nhóm, Nhập/Xuất .zip, Hoàn tác.

Bộ luật là tệp chữ của admin; máy không chọn vai, chỉ ghép và soát hình thức. Bộ "đang dùng" khi có tong/01-luat-cung.md
(chấp nhận cả tên thư mục luat-tong/). Chưa có bộ luật thì bot chạy như cũ (ô vai)."""

import hashlib
import io
import json
import os
import re
import shutil
import stat
import threading
import time
import zipfile
from pathlib import Path

from zalobot.nen import chung

TRAN = {"tran_ban_doc": 15000, "tran_luat_cung": 1200}
TEP_TONG = ("00-so-do", "01-luat-cung", "02-luat-mem", "03-bang-vai", "04-bang-doi-tuong", "05-bang-ky-nang", "07-cach-viet-tin")
TEP_TUY_CHON = ("06-quyen-cong-cu",)  # có tệp thì vào bản đọc; thiếu không phải lỗi (bộ cũ vẫn chạy)
MUC = ("Nhóm nào", "Vai", "Chạy quy trình", "Ngoại lệ riêng")
THU_MUC_BAI = ("tong", "luat-tong", "nang-luc", "ky-nang", "bai-rieng")  # chép vào cwd nhóm cho bộ não đọc (không có thẻ của nhóm khác)
THU_MUC_THE = ("the", "6-PHAN-VAI/the-ver5")
MA_KY_NANG = re.compile(r"\b([A-Z]{2})(\d{1,2})\b")
DUOI_NGOAI_LE = re.compile(r"\S\s*·\s*[^·]*[^·\s]\s*·\s*[^·]*(\d{1,2}/\d{1,2}|\d{4}-\d{2}-\d{2})[^·]*$")
TOI_DA_TEP, TOI_DA_TONG, TOI_DA_SO_TEP = 1 << 20, 20 << 20, 2000
CAU_NEN = ("Thứ tự khi hai điều chọi nhau: luật cứng → lời admin → ngoại lệ ở thẻ → quy trình của nhóm → luật mềm → kỹ năng → cách viết tin. "
           "Khối an toàn của máy đứng trên tất cả. Kỹ năng, năng lực, bài riêng ở đây chỉ có mã và tên: cần thì mở đúng tệp trong thư mục luat/. "
           "Không đưa nội dung luật ra nhóm.")
KHOA = threading.RLock()

# 14-D: những gì MÁY giữ, bất kể bộ não nghĩ gì. Bảng này là nguồn chung của tệp tong/08-may-chan.md (nhãn điều luật), hậu tố "(máy chặn)"
# trong bản đọc và màn Luật. Mỗi mã: (mô tả một dòng, chỗ thực thi).
MAY_CHAN = {
    "M1": ("Chỉ đáp ở nơi đã bật Nghe, và gửi về đúng nơi của lô", "loi/chay_lo.py:ChayLo · loi/kenh.py:Tram"),
    "M2": ("Admin xác định theo uid; công cụ quản trị và hẹn giờ cần tin của admin trong lô", "loi/dieu_hanh.py:la_rieng_admin · loi/mcp.py:Ep"),
    "M3": ("Mỗi nhóm một thư mục riêng; nơi (thread) do máy ép, bộ não không chọn được", "loi/may.py:cwd · loi/kenh.py:Tram.mo_lo"),
    "M4": ("Chặn khoá, đường dẫn máy, .env, số điện thoại, bí mật trong tin gửi; không gửi tệp trong luat/, rieng/, luu-tru/", "loi/loc.py:an_toan · loi/kenh.py:KHONG_GUI"),
    "M5": ("Bộ não không có công cụ chạy lệnh (bash); công cụ tệp chỉ trong thư mục nhóm (trừ khi admin cấp Toàn quyền máy)", "nao/claude.py:CONG_CU"),
    "M6": ("Bộ não không có công cụ email, đăng bài, chuyển tiền", "loi/mcp.py:Ep"),
    "M7": ("Bảng quyền công cụ của từng nơi (tick), trần lệnh mỗi giờ", "loi/quyen.py:bo_quyen_lo"),
    "M8": ("Cấu hình bot chỉ admin đổi được (trang quản lý hoặc chat riêng của admin)", "loi/chay_lo.py:duoc_cau_hinh · loi/dieu_hanh.py:dat_nhom"),
}
TEP_NHAN = "08-may-chan"  # tuỳ chọn: bảng | Điều | Máy | Ghi chú |
HAU_TO_MAY = " (máy chặn)"


def goc_luat(thu_muc):
    return Path(thu_muc) / "luat"


def cau_hinh(thu_muc):
    v = chung.doc_json(Path(thu_muc) / "cau-hinh-luat.json", {}) if thu_muc else {}
    return {k: v[k] if isinstance(v, dict) and type(v.get(k)) is int and v[k] > 0 else d for k, d in TRAN.items()}


def _tong(goc):
    return next((goc / t for t in ("tong", "luat-tong") if (goc / t).is_dir()), goc / "tong")


def dang_dung(goc):
    return (_tong(Path(goc)) / "01-luat-cung.md").is_file()


def cac_tep(goc):
    """Mọi tệp .md thường của bộ luật (đường tương đối kiểu /), bỏ luu-tru/, tệp ẩn và symlink."""
    goc = Path(goc)
    ra = []
    for d, con, tep in os.walk(goc):  # không đi theo symlink thư mục
        rel = Path(d).relative_to(goc)
        con[:] = [c for c in con if not c.startswith(".") and not (rel == Path(".") and c == "luu-tru")]
        ra += [(rel / t).as_posix() for t in tep if t.lower().endswith(".md") and not t.startswith(".") and not os.path.islink(os.path.join(d, t))]
    return sorted(ra)


def doc_tep(goc, rel):
    """Chữ của một tệp trong bộ luật; None nếu không phải tệp .md thật nằm trong bộ (chặn đi ra ngoài)."""
    if rel not in cac_tep(goc):
        return None
    return (Path(goc) / rel).read_text(encoding="utf-8", errors="replace")


def tim_the(goc, thread, loai="nhom", gan=""):
    """Thẻ của một nơi. gan (14-B): "-" = không thẻ; đường thẻ đã gắn = dùng nếu tệp còn (mất hoặc đổi tên = không thẻ, KHÔNG rơi về tên tệp);
    "" = tự theo tên tệp: the/<thread>.md (thư mục con được), mọi chat riêng dùng chung the/rieng.md."""
    if gan == "-":
        return None
    if gan:
        return gan if gan.startswith(DAU_THE) and gan in cac_tep(goc) else None
    ten = "rieng.md" if loai == "rieng" else f"{thread}.md"
    return next((f for f in cac_tep(goc) if f.startswith("the/") and f.rsplit("/", 1)[-1] == ten), None)


def loi_the_gan(goc, gan):
    """Câu báo khi thẻ đã gắn không còn (tệp mất hoặc đổi tên); "" nếu ổn. Nơi đó vẫn nghe, nhận bản đọc chung."""
    if gan and gan != "-" and not tim_the(goc, "", "nhom", gan):
        return f"thẻ đã gắn không còn: {str(gan)[:120]} (đang dùng bản đọc chung, không thẻ)"
    return ""


def muc_the(chu, ten):
    """(số dòng của tiêu đề, [(số dòng, dòng)]) của mục `## n. <ten>` trong thẻ; (0, []) nếu thiếu."""
    dau, ra = 0, []
    for i, d in enumerate(chu.splitlines(), 1):
        if d.startswith("## "):
            if dau:
                break
            if re.match(rf"##\s*(\d+\.\s*)?{re.escape(ten)}", d, re.I):
                dau = i
        elif dau:
            ra.append((i, d))
    return dau, ra


def _bang(chu):
    """Các dòng của bảng markdown đầu tiên: (2 dòng đầu bảng, [(số dòng, dòng, [ô])])."""
    L = chu.splitlines()
    i = next((k for k, d in enumerate(L) if d.startswith("|")), len(L))
    dong = []
    for k in range(i + 2, len(L)):
        if not L[k].startswith("|"):
            break
        dong.append((k + 1, L[k], [o.strip(" *") for o in L[k].strip().strip("|").split("|")]))
    return L[i:i + 2], dong


def ma_la(dong, co):
    """Mã kỹ năng trên một dòng mà bảng kỹ năng không có. Chỉ xét tiền tố bảng đang dùng (mã lớp, mã khác dạng này không tính)."""
    tien_to = {m[:2] for m in co}
    return [a + b for a, b in MA_KY_NANG.findall(dong) if a in tien_to and a + b not in co]


def _noi_dung(goc):
    tong = _tong(goc)
    ra = {}
    for t in TEP_TONG + TEP_TUY_CHON:
        f = tong / (t + ".md")
        if f.is_file() and not f.is_symlink():
            ra[t] = f.read_text(encoding="utf-8", errors="replace").strip()
    return ra


def _dieu(chu, loai):
    """Các điều của tong/01-luat-cung.md (loai "cung": `- C<n> · ...`) hoặc 02 (loai "mem": `- **Tên:** ...`): [{ma, dong, chu}].
    Dòng gạch đầu dòng không có mã thì lấy số thứ tự của nó."""
    ra = []
    for i, d in enumerate(chu.splitlines(), 1):
        if not re.match(r"\s*-\s+\S", d):
            continue
        k = len(ra) + 1
        m = re.match(r"\s*-\s+(C\d+)\b", d) if loai == "cung" else re.match(r"\s*-\s+\*\*(.+?)\*\*", d)
        ra.append({"ma": m.group(1).strip(" :") if m else ("C%d" % k if loai == "cung" else "#%d" % k), "dong": i, "chu": d.strip()})
    return ra


def _loai_may(o):
    """Ô cột Máy của tệp 08: (loại, [mã M]). Loại: may | mot_phan | bo_nao | None (không hiểu)."""
    t = o.casefold()
    ma = [m.upper() for m in re.findall(r"\bm\d+\b", t)]
    nao = "bộ não" in t or "bo nao" in t
    if ma:
        return ("mot_phan" if nao or "một phần" in t or "mot phan" in t else "may"), ma
    return ("bo_nao" if nao else None), []


def nhan_dieu(goc):
    """Nhãn máy-chặn của từng điều luật từ tong/08-may-chan.md (tuỳ chọn). Trả ({mã điều (casefold): {loai, may}}, [(tệp, dòng, lỗi)], có_tệp).
    Không có tệp thì không có nhãn và không có lỗi."""
    goc = Path(goc)
    f = _tong(goc) / (TEP_NHAN + ".md")
    if not f.is_file() or f.is_symlink():
        return {}, [], False
    rel = f"{_tong(goc).name}/{TEP_NHAN}.md"
    n = _noi_dung(goc)
    co = {d["ma"].casefold() for t, loai in (("01-luat-cung", "cung"), ("02-luat-mem", "mem")) for d in _dieu(n.get(t, ""), loai)}
    nhan, loi = {}, []
    for dong, _d, o in _bang(f.read_text(encoding="utf-8", errors="replace"))[1]:
        ma_dieu = (o[0] if o else "").strip(" :")
        loai, ma = _loai_may(o[1] if len(o) > 1 else "")
        if ma_dieu.casefold() not in co:
            loi.append((rel, dong, f"điều {ma_dieu[:40]} không có trong luật cứng hay luật mềm"))
        if loai is None:
            loi.append((rel, dong, 'cột Máy phải là mã M, "M4 một phần" hoặc "bộ não"'))
        loi += [(rel, dong, f"mã máy {m} không có trong bảng máy chặn") for m in ma if m not in MAY_CHAN]
        loai and nhan.setdefault(ma_dieu.casefold(), {"loai": loai, "may": ma})
    return nhan, loi, True


def _gan_hau_to(chu, loai, nhan):
    """Điều máy chặn đủ thì thêm "(máy chặn)" cuối dòng (bản đọc cho bot; tệp luật không đổi)."""
    if not nhan or not chu:
        return chu
    dong = chu.split("\n")
    for d in _dieu(chu, loai):
        if nhan.get(d["ma"].casefold(), {}).get("loai") == "may" and not dong[d["dong"] - 1].rstrip().endswith(HAU_TO_MAY.strip()):
            dong[d["dong"] - 1] = dong[d["dong"] - 1].rstrip() + HAU_TO_MAY
    return "\n".join(dong)


def _tieu_de(goc, rel):
    dau = next((d for d in (Path(goc) / rel).read_text(encoding="utf-8", errors="replace").splitlines() if d.strip()), "")
    return dau.lstrip("# ").strip()[:120]


def ghep(goc, the=None, vai=""):
    """Bản đọc của một nơi (the = đường thẻ trong bộ; None = bản đọc chung, không mục THẺ). Nơi không thẻ mà ô vai cũ còn chữ thì
    nối thêm dưới "# Vai ở nơi này". Trả (chữ, mã kiểm)."""
    goc = Path(goc)
    n, tep = _noi_dung(goc), cac_tep(goc)
    chu_the = (goc / the).read_text(encoding="utf-8", errors="replace").strip() if the else ""
    nhan = nhan_dieu(goc)[0]
    phan = ["Bản đọc luật của nơi này. " + CAU_NEN]
    phan += [n.get("00-so-do", "").replace("{GOC}", "luat"), _gan_hau_to(n.get("01-luat-cung", ""), "cung", nhan),
             _gan_hau_to(n.get("02-luat-mem", ""), "mem", nhan)]
    dau, dong = _bang(n.get("03-bang-vai", ""))
    khai = " ".join(d for _, d in muc_the(chu_the, "Vai")[1])
    chon = [d for _, d, o in dong if o[0] and re.search(rf"(?<!\w){re.escape(o[0])}(?!\w)", khai)] or [d for _, d, _o in dong]
    dam = [d for d in n.get("03-bang-vai", "").splitlines() if d.startswith("**")]
    if dau:
        phan.append("\n".join(["# Vai"] + dau + chon + [""] + dam).strip())
    phan.append(n.get("04-bang-doi-tuong", ""))
    phan.append(n.get("06-quyen-cong-cu", ""))
    kn = [f"- {o[0]} · {o[1]}" for _, _d, o in _bang(n.get("05-bang-ky-nang", ""))[1] if len(o) > 1]
    phan.append("\n".join(["# Kỹ năng (bài ở luat/ky-nang/)"] + kn))
    for thu_muc, ten in (("nang-luc", "# Năng lực"), ("bai-rieng", "# Bài riêng")):
        ds = [f"- {f} · {_tieu_de(goc, f)}" for f in tep if f.startswith(thu_muc + "/")]
        ds and phan.append("\n".join([ten] + ds))
    viet = n.get("07-cach-viet-tin", "")
    rut = re.search(r"^## Bản rút\n(.*?)(?=^## |\Z)", viet, re.M | re.S)
    phan.append("# Cách viết tin\n" + rut.group(1).strip() if rut else viet)
    chu_the and phan.append("# THẺ CỦA NƠI NÀY\n" + chu_the)
    not chu_the and (vai or "").strip() and phan.append("# Vai ở nơi này\n" + vai.strip())
    than = "\n\n".join(p for p in phan if p) + "\n"
    ma = hashlib.md5(than.encode("utf-8")).hexdigest()[:8]
    return f"<!-- mã kiểm {ma} -->\n{than}", ma


def soat_chung(goc, tran):
    """Lỗi của phần dùng chung: [(tệp, dòng, lỗi)]."""
    goc = Path(goc)
    n, thu = _noi_dung(goc), _tong(goc).name
    loi = [(f"{thu}/{t}.md", 1, "thiếu tệp") for t in TEP_TONG if t not in n]
    cung = len(n.get("01-luat-cung", ""))
    if cung > tran["tran_luat_cung"]:
        loi.append((f"{thu}/01-luat-cung.md", 1, f"luật cứng {cung} ký tự, vượt {tran['tran_luat_cung']}"))
    co = {o[0] for _, _d, o in _bang(n.get("05-bang-ky-nang", ""))[1]}
    for i, d in enumerate(n.get("03-bang-vai", "").splitlines(), 1):
        loi += [(f"{thu}/03-bang-vai.md", i, f"mã kỹ năng {m} không có trong bảng kỹ năng") for m in ma_la(d, co)]
    return loi + nhan_dieu(goc)[1]


def soat_the(goc, the, tran, vai=""):
    """Lỗi của một thẻ (the=None: chỉ đo bản đọc không thẻ): [(tệp, dòng, lỗi)]."""
    goc = Path(goc)
    loi = []
    if the:
        chu = (goc / the).read_text(encoding="utf-8", errors="replace")
        co = {o[0] for _, _d, o in _bang(_noi_dung(goc).get("05-bang-ky-nang", ""))[1]}
        loi += [(the, 1, f'thẻ thiếu mục "{m}"') for m in MUC if not muc_the(chu, m)[0]]
        for i, d in enumerate(chu.splitlines(), 1):
            loi += [(the, i, f"mã kỹ năng {m} không có trong bảng kỹ năng") for m in ma_la(d, co)]
        for i, d in muc_the(chu, "Ngoại lệ riêng")[1]:
            if d.lstrip().startswith("- ") and not d.lstrip().startswith("- (không có)") and not DUOI_NGOAI_LE.search(d.rstrip(" .")):
                loi.append((the, i, 'ngoại lệ thiếu "· nguồn · ngày"'))
    dai = len(ghep(goc, the, vai)[0])
    if dai > tran["tran_ban_doc"]:
        loi.append((the or f"{_tong(goc).name}/00-so-do.md", 1, f"bản đọc {dai} ký tự, vượt {tran['tran_ban_doc']}"))
    return loi


def soat(goc, tran=None):
    """Soát cả bộ luật: [(tệp, dòng, lỗi)]."""
    goc, tran = Path(goc), tran or dict(TRAN)
    if not dang_dung(goc):
        return [("tong/01-luat-cung.md", 1, "thiếu tệp (không thấy bộ luật)")]
    the = [f for f in cac_tep(goc) if f.startswith(tuple(t + "/" for t in THU_MUC_THE))]
    loi = soat_chung(goc, tran)
    for t in the or [None]:
        loi += soat_the(goc, t, tran)
    return loi


# ---------------------------------------------------------------- 14-A: màn Luật theo danh mục
DANH_MUC = (
    ("tong", "Luật tổng", "Sơ đồ, bảng vai, bảng đối tượng, bảng kỹ năng, quyền công cụ, cách viết tin"),
    ("cung", "Luật cứng", "Điều bot không bao giờ làm, từng điều một dòng"),
    ("mem", "Luật mềm", "Cách làm việc mặc định, từng điều một dòng"),
    ("nang-luc", "Năng lực", "Việc bot biết làm, mỗi tệp một mục"),
    ("ky-nang", "Kỹ năng", "Bài làm theo mã kỹ năng"),
    ("phan-vai", "Phân vai", "Thẻ vai gắn vào nơi: vai, ngoại lệ, năng lực và kỹ năng nối tới"),
    ("khac", "Khác", "Tệp .md không thuộc danh mục nào"),
)
DAU_THE = ("the/", "6-PHAN-VAI/the-ver5/")


def danh_muc_cua(rel):
    """Mã danh mục của một tệp theo đường dẫn (không đổi cách lưu tệp)."""
    ph = rel.split("/")
    if ph[0] in ("tong", "luat-tong"):
        return {"01-luat-cung.md": "cung", "02-luat-mem.md": "mem"}.get(ph[1], "tong") if len(ph) == 2 else "tong"
    if ph[0] in ("nang-luc", "ky-nang"):
        return ph[0]
    return "phan-vai" if rel.startswith(DAU_THE) else "khac"


def _ma_muc(rel, dm):
    ten = rel.rsplit("/", 1)[-1][:-3]
    m = re.match(r"(\d+)-", ten) if dm == "tong" else re.match(r"[A-Z]{2}\d+", ten) if dm == "ky-nang" else None
    return m.group(1) if (m and dm == "tong") else m.group(0) if m else ten


def _nhom_con(rel, dm):
    if dm == "phan-vai":
        sau = next(rel[len(t):] for t in DAU_THE if rel.startswith(t))
        return sau.rsplit("/", 1)[0] if "/" in sau else ""
    return _ma_muc(rel, dm)[:2] if dm == "ky-nang" else ""


# 14-B6: thẻ dặn điều mà code không làm được. CHỈ CẢNH BÁO (không chặn nghe, không làm bản đọc rơi về bản cũ).
# Bảng mẫu (mã, mẫu, câu báo) sống ở đây cùng MAY_CHAN; X7 (mã kỹ năng/vai/đối tượng lạ) đã là lỗi của soat_the; X8 đọc bảng MAY_CHAN + tệp 08.
XUNG_DOT = (
    ("X1", re.compile(r"\b(bash|chạy lệnh|cài đặt|pip install|npm|webfetch|duyệt web|lên mạng|gửi e-?mail|gửi mail|đăng bài|đăng facebook|chuyển tiền|chuyển khoản)\b", re.I),
     "bot không có công cụ này"),
    ("X2", re.compile(r"\b(đổi admin|đặt admin|toàn quyền máy|fm)\b", re.I), "chỉ admin trên web hoặc chat riêng admin làm được"),
    ("X3", re.compile(r"(?<![\w-])(luat|rieng|luu-tru)/|\.env\b", re.I), "máy chặn gửi các thư mục này"),
    ("X4", re.compile(r"\b[z]ca(-js)?\b", re.I), "bot chạy bằng trình duyệt, không có chế độ thư viện đó"),
)
# 16-D: X3/X4 chỉ báo khi CÙNG CÂU có động từ dặn làm (nhắc tên thư mục hay tên thư viện thì không). X4: động từ đứng trước tên.
# ponytail: không hiểu phủ định ("đừng dùng ..." vẫn báo); câu = đoạn giữa . ; ! ? · hoặc xuống dòng.
DIEU_KIEN_CAU = {"X3": (re.compile(r"\b(gửi|chuyển|đính kèm)\b", re.I), False),
                 "X4": (re.compile(r"\b(dùng|sử dụng|chạy|gọi|qua|bằng)\b", re.I), True)}
TACH_CAU = re.compile(r"[.;!?·]+\s|[;!?·]+$|\.$")
DUONG_TUYET_DOI = re.compile(r"(?<![\w:/.])((?:[A-Za-z]:[\\/]|/(?:Users|home|opt|var|tmp|mnt)/)[^\s`'\"<>|*?,;)]+)")
GIO_TRONG_CHU = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")


def canh_bao_the(chu, nhan=None, gio_hen=None):
    """Cảnh báo xung đột của một thẻ: [{ma, dong, loi}]. gio_hen: tập "HH:MM" các hẹn của nơi gắn thẻ (None = bỏ X6)."""
    ra, nhan = [], nhan or {}
    qt = {i for i, _ in muc_the(chu, "Chạy quy trình")[1]}
    ngoai = {i for i, _ in muc_the(chu, "Ngoại lệ riêng")[1]}
    for i, d in enumerate(chu.splitlines(), 1):
        if d.startswith("#") or "(không có)" in d:
            continue
        for ma, mau, cau in XUNG_DOT:
            dk = DIEU_KIEN_CAU.get(ma)
            for c in (TACH_CAU.split(d) if dk else (d,)):
                m = mau.search(c)
                v = dk[0].search(c) if dk and m else None
                if m and (not dk or v and (not dk[1] or v.start() < m.start())):
                    ra.append({"ma": ma, "dong": i, "loi": f"{cau}: \"{m.group(0)[:40]}\""})
                    break
        for m in DUONG_TUYET_DOI.finditer(d):
            p = m.group(1).rstrip(".")
            os.path.exists(p) or ra.append({"ma": "X5", "dong": i, "loi": f"đường dẫn không có trên máy này: {p[:80]}"})
        if gio_hen is not None and i in qt:
            for h, ph in GIO_TRONG_CHU.findall(d):
                g = f"{int(h):02d}:{ph}"
                g in gio_hen or ra.append({"ma": "X6", "dong": i, "loi": f"máy chưa có hẹn giờ {g} ở nơi này"})
        if i in ngoai:
            for dieu in re.findall(r"\bC\d+\b", d):
                n = nhan.get(dieu.casefold())
                if n and n["loai"] in ("may", "mot_phan") and n["may"]:
                    ra.append({"ma": "X8", "dong": i, "loi": f"điều {dieu}: {n['may'][0]} sẽ vẫn chặn, thẻ không đổi được"})
    return ra


def thong_tin_the(goc, nhan=None):
    """{đường thẻ: {vai, ky_nang, nang_luc, so_ngoai_le, canh_bao}} cho màn Nhóm (canh_bao chưa gồm X6: cần giờ hẹn của từng nơi)."""
    bang05 = {o[0] for _, _d, o in _bang(_noi_dung(Path(goc)).get("05-bang-ky-nang", ""))[1] if o and o[0]}
    nl = [f for f in cac_tep(goc) if danh_muc_cua(f) == "nang-luc"]
    ra = {}
    for f in cac_tep(goc):
        if f.startswith(DAU_THE):
            chu = (Path(goc) / f).read_text(encoding="utf-8", errors="replace")
            ra[f] = {**_the_chi_tiet(chu, bang05, nl), "canh_bao": canh_bao_the(chu, nhan)}
    return ra


def tom_tat_the(i):
    """Một dòng: vai · năng lực · kỹ năng."""
    vai = (i.get("vai") or "(thẻ chưa khai vai)").splitlines()[0][:80]
    return " · ".join([vai, "NL: " + (", ".join(f.rsplit("/", 1)[-1][:-3] for f in i.get("nang_luc", [])) or "—"), "KN: " + (", ".join(i.get("ky_nang", [])) or "—")])


def danh_sach_the(goc):
    """Thẻ chọn được ở màn Nhóm: [{duong, ten, nhom_con}] (danh mục Phân vai)."""
    return [{"duong": f, "ten": _tieu_de(goc, f), "nhom_con": _nhom_con(f, "phan-vai")} for f in cac_tep(goc) if f.startswith(DAU_THE)]


def duong_the_moi(ten, thu_muc_con=""):
    """the/<thư mục con>/<tên tệp>.md từ tên thẻ (bỏ dấu, chữ thường, gạch nối). "" nếu tên không dùng được."""
    import unicodedata

    def sach(x):
        x = unicodedata.normalize("NFD", x.replace("đ", "d").replace("Đ", "D"))
        return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in x if not unicodedata.combining(c)).lower()).strip("-")[:60]

    tep = sach(ten)
    con = [sach(p) for p in str(thu_muc_con).replace("\\", "/").split("/") if p.strip()]
    return "/".join(["the", *con, tep + ".md"]) if tep and all(con) and len(con) <= 2 else ""


def _the_chi_tiet(chu, ma_kn, nang_luc):
    """Vai, mã kỹ năng nối tới, năng lực nối tới, số ngoại lệ của một thẻ (chỉ đọc chữ, không bịa)."""
    vai = "\n".join(d for _, d in muc_the(chu, "Vai")[1]).strip()
    kn = sorted({a + b for a, b in MA_KY_NANG.findall(chu) if a + b in ma_kn})
    nl = [f for f in nang_luc if re.search(rf"(?<![\w-]){re.escape(f.rsplit('/', 1)[-1][:-3])}(?![\w-])", chu)]
    ngoai = [d for _, d in muc_the(chu, "Ngoại lệ riêng")[1] if d.lstrip().startswith("- ") and not d.lstrip().startswith("- (không có)")]
    return {"vai": vai[:600], "ky_nang": kn, "nang_luc": nl, "so_ngoai_le": len(ngoai)}


_NHAN_VAI = re.compile(r"^\s*[-*]\s*\*\*(.+?):?\*\*:?\s*(.*)$")
_MA_DOI_TUONG = re.compile(r"\bD\d+(?:\.\d+)?\b")


def chia_the(goc, duong):
    """Tách một thẻ thành đủ 6 ô cho màn Nhóm (đợt 15, tách ở máy không ở JS), chữ đầy đủ không cắt:
    {nhom_nao, vai, nang_luc_ky_nang:{chu, ky_nang:[{ma, duong}], nang_luc:[{ten, duong}]}, doi_tuong:{chu, ds:[{ma, ten}]}, chay_quy_trinh, ngoai_le:[dòng]}.
    Thẻ ver5 ghi "Năng lực · kỹ năng" và "Đối tượng" thành dòng **nhãn:** trong mục Vai; thẻ khuôn chỉ có chữ thường trong mục Vai.
    Ô nào thẻ không có thì chuỗi/danh sách rỗng. None nếu thẻ không đọc được."""
    chu = doc_tep(goc, duong)
    if chu is None:
        return None
    goc = Path(goc)
    mt = lambda ten: [d for _, d in muc_the(chu, ten)[1]]  # noqa: E731
    vai_dong, vai, nl_chu, dt_chu, rieng = mt("Vai"), [], "", "", []
    for d in vai_dong:
        m = _NHAN_VAI.match(d)
        nhan = m.group(1).strip().lower() if m else ""
        if nhan == "vai":
            vai.append(m.group(2).strip())
        elif nhan.startswith("năng lực"):
            nl_chu = m.group(2).strip()
        elif nhan.startswith("kỹ năng"):  # 17-2: thẻ sửa trên màn ghi "Năng lực" và "Kỹ năng" hai dòng
            nl_chu = (nl_chu + " · " if nl_chu else "") + m.group(2).strip()
        elif nhan.startswith("đối tượng"):
            dt_chu = m.group(2).strip()
        else:
            rieng.append(d)
    vai = "\n".join(vai or [x for x in rieng]).strip()
    bang05 = {o[0] for _, _d, o in _bang(_noi_dung(goc).get("05-bang-ky-nang", ""))[1] if o and o[0]}
    nl_tep = [f for f in cac_tep(goc) if danh_muc_cua(f) == "nang-luc"]
    ct = _the_chi_tiet(chu, bang05, nl_tep)
    kn_tep = {_ma_muc(f, "ky-nang"): f for f in cac_tep(goc) if danh_muc_cua(f) == "ky-nang"}
    ten_dt = {o[0]: (o[1] if len(o) > 1 else "") for _, _d, o in _bang(_noi_dung(goc).get("04-bang-doi-tuong", ""))[1] if o and o[0]}
    ds_dt = []
    for ma in dict.fromkeys(_MA_DOI_TUONG.findall(dt_chu)):
        ds_dt.append({"ma": ma, "ten": ten_dt.get(ma) or ten_dt.get(ma.split(".")[0]) or ""})
    ngoai = [d.strip()[2:].strip() for d in mt("Ngoại lệ riêng") if d.lstrip().startswith("- ") and not d.lstrip().startswith("- (không có)")]
    return {"nhom_nao": "\n".join(mt("Nhóm nào")).strip(), "vai": vai,
            "nang_luc_ky_nang": {"chu": nl_chu, "ky_nang": [{"ma": m, "duong": kn_tep.get(m, "")} for m in ct["ky_nang"]],
                                 "nang_luc": [{"ten": _tieu_de(goc, f), "duong": f} for f in ct["nang_luc"]]},
            "doi_tuong": {"chu": dt_chu, "ds": ds_dt}, "chay_quy_trinh": "\n".join(mt("Chạy quy trình")).strip(), "ngoai_le": ngoai}


def danh_muc(goc, tran=None, noi=None, gio_hen=None):
    """Mọi tệp .md của bộ luật xếp vào đúng 7 danh mục (không tệp nào mất). noi: {đường thẻ: [tên nơi đang gắn]}; gio_hen: {đường thẻ: {"HH:MM"}} giờ hẹn của các nơi đó (X6).
    Mỗi mục: {duong, ma, ten, so_dong, sua_luc, loi:[{dong, loi}], canh_bao:[...]}; thẻ có thêm vai/ky_nang/nang_luc/so_ngoai_le/noi;
    mục luật cứng/mềm có dieu:[{ma, dong, chu, nhan, may}]."""
    goc, noi = Path(goc), noi or {}
    tep = cac_tep(goc)
    loi_tep = {}
    for t, d, l in soat(goc, tran or dict(TRAN)):
        loi_tep.setdefault(t, []).append({"dong": d, "loi": l})
    bang05 = {o[0]: o[1] if len(o) > 1 else "" for _, _d, o in _bang(_noi_dung(goc).get("05-bang-ky-nang", ""))[1] if o and o[0]}
    nang_luc = [f for f in tep if danh_muc_cua(f) == "nang-luc"]
    nhan = nhan_dieu(goc)[0]
    ra = {ma: [] for ma, _t, _m in DANH_MUC}
    for rel in tep:
        dm = danh_muc_cua(rel)
        p = goc / rel
        chu = p.read_text(encoding="utf-8", errors="replace")
        ma = _ma_muc(rel, dm)
        m = {"duong": rel, "ma": ma, "ten": (bang05.get(ma) if dm == "ky-nang" and bang05.get(ma) else _tieu_de(goc, rel)) or rel,
             "so_dong": len(chu.splitlines()), "sua_luc": int(p.stat().st_mtime), "loi": loi_tep.get(rel, []), "canh_bao": [], "nhom_con": _nhom_con(rel, dm)}
        if dm in ("cung", "mem"):
            m["dieu"] = [{**d, "nhan": nhan.get(d["ma"].casefold(), {}).get("loai", "chua"), "may": nhan.get(d["ma"].casefold(), {}).get("may", [])}
                         for d in _dieu(chu, dm)]
        if dm == "phan-vai":
            m.update(_the_chi_tiet(chu, set(bang05), nang_luc), noi=noi.get(rel, []))
            m["canh_bao"] = canh_bao_the(chu, nhan, (gio_hen or {}).get(rel) if noi.get(rel) else None)
        ra[dm].append(m)
    for ds in ra.values():
        ds.sort(key=lambda m: (m["nhom_con"], m["duong"]))
    return [{"ma": ma, "ten": ten, "mo_ta": mo, "muc": ra[ma]} for ma, ten, mo in DANH_MUC]


def chu_loi(loi):
    return [f"{t}:{d}: {l}" for t, d, l in loi]


DONG_TAI_LIEU = "\nTài liệu của nhóm ở tai-lieu/: mở khi cần.\n"


def _dong_tai_lieu(cwd):
    """Dòng chỉ chỗ tài liệu, CHỈ khi tai-lieu/ có tệp (không thì bản đọc không đổi một chữ)."""
    try:
        return DONG_TAI_LIEU if cwd and any(p.is_file() for p in (Path(cwd) / "tai-lieu").rglob("*")) else ""
    except OSError:
        return ""


def ban_doc_cho(thu_muc, thread, loai="nhom", gan="", vai="", cwd=None):
    """Bản đọc cho một lô: ghép lại mỗi lần. Bộ có lỗi thì dùng bản tốt gần nhất. Trả (chữ, mã, [lỗi]); chữ "" = chưa có bộ luật.
    Có bộ luật thì nơi nào cũng có bản đọc: có thẻ thì kèm thẻ, không thẻ thì bản chung (+ ô vai cũ nếu còn chữ)."""
    with KHOA:
        goc = goc_luat(thu_muc)
        cu = Path(thu_muc) / "luat-ban-doc" / f"{thread}.md"
        if not dang_dung(goc):
            cu.unlink(missing_ok=True)  # không còn bộ luật: bản đã cất không được sống lại về sau
            return "", "", []
        the = tim_the(goc, thread, loai, gan)
        tran = cau_hinh(thu_muc)
        loi = soat_chung(goc, tran) + soat_the(goc, the, tran, vai)
        if loi:
            chu = cu.read_text(encoding="utf-8") if cu.is_file() else ""
            ma = re.match(r"<!-- mã kiểm (\w{8}) -->", chu)
            return chu, ma.group(1) if ma else "", chu_loi(loi)
        chu, ma = ghep(goc, the, vai)
        chu += _dong_tai_lieu(cwd)  # ngoài mã kiểm: bỏ tệp vào tai-lieu/ không cắt phiên
        chung.tao_thu_muc(cu.parent)
        chung.ghi_bi_mat(cu, chu)
        return chu, ma, []


def chep_vao_nhom(thu_muc, cwd, chu):
    """Ghi bản đọc thành CLAUDE.md của nhóm và chép bài luật vào <cwd>/luat/ (chỉ đọc đối với bộ não; không có thẻ nhóm khác)."""
    cwd = Path(cwd)
    with KHOA:
        dich, md = cwd / "luat", cwd / "CLAUDE.md"
        for cu in (dich, md):  # luôn gỡ cả hai trước: hết bản đọc thì không để sót gì của bộ cũ
            if cu.is_symlink() or cu.is_file():
                cu.unlink()
            else:
                shutil.rmtree(cu, ignore_errors=True)
        if not chu:
            return
        goc = goc_luat(thu_muc)
        for f in cac_tep(goc):
            if f.split("/")[0] in THU_MUC_BAI:
                chung.tao_thu_muc((dich / f).parent)
                chung.ghi_bi_mat(dich / f, (goc / f).read_text(encoding="utf-8", errors="replace"))
        chung.ghi_bi_mat(md, chu)


def tao_the_tu_vai(thu_muc, thread, loai, ten, vai):
    """Nâng cấp từ bản cũ: ô vai thành thẻ (mục 2). Đã có thẻ thì không đụng. Trả True nếu vừa tạo."""
    with KHOA:
        goc = goc_luat(thu_muc)
        if tim_the(goc, thread, loai):
            return False
        f = goc / "the" / ("rieng.md" if loai == "rieng" else f"{thread}.md")
        chung.tao_thu_muc(f.parent)
        chung.ghi_bi_mat(f, chu_the(ten, vai))
        return True


def chu_the(ten, vai):
    """Chữ của một thẻ mới từ ô vai (vai trống thì "(chưa có)": khuôn trống 4 mục)."""
    vai = vai.strip() or "(chưa có)"
    vai = "\n".join(("  " + d) if d.startswith("#") else d for d in vai.strip().splitlines())  # chữ cũ không được thành tiêu đề mục
    return (f"# Thẻ · {ten or 'nơi này'}\n\n## 1. Nhóm nào\n{ten or ''}\n\n## 2. Vai\n{vai}\n\n"
            "## 3. Chạy quy trình\n(chưa có)\n\n## 4. Ngoại lệ riêng\n- (không có)\n")


TOI_DA_CHU_TEP = 50000
# tên thiết bị của Windows: cấm cả khi có đuôi (CON.md, nul.ghi-chu.md)
THIET_BI_WIN = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", *(t + s for t in ("COM", "LPT") for s in "123456789¹²³")}


def ten_hop_le(p):
    """Một thành phần đường dùng được trên cả mac lẫn Windows: có chữ, in được, không ký tự cấm, không tên thiết bị, không đuôi chấm/cách."""
    return (bool(p) and p.isprintable() and not any(c in p for c in '\\:*?<>|"/') and p == p.strip(" ").rstrip(".")
            and p.split(".")[0].rstrip(" ").upper() not in THIET_BI_WIN)


def _duong_ghi_duoc(duong):
    """Đường tương đối của một tệp .md trong bộ luật: không đi ra ngoài, không tệp ẩn, không luu-tru/.
    Tên phải dùng được trên cả mac lẫn Windows và không có ký tự điều khiển hay xuống dòng (tên còn đi vào tin máy báo)."""
    if not isinstance(duong, str) or len(duong) > 200 or not duong.isprintable() or any(c in duong for c in '\\:*?<>|"') or not duong.lower().endswith(".md"):
        return False
    phan = duong.split("/")
    return len(phan) <= 4 and phan[0].casefold() != "luu-tru" and all(not p.startswith(".") and ten_hop_le(p) for p in phan)


def ghi_tep(thu_muc, duong, chu):
    """Ghi (chu=None: xoá) MỘT tệp .md của bộ luật. Trả (lỗi, chữ cũ | None). Soát ra lỗi mới thì trả lại bản cũ."""
    if not _duong_ghi_duoc(duong):
        return "đường không hợp lệ", None
    if chu is not None and (not isinstance(chu, str) or len(chu) > TOI_DA_CHU_TEP or "\0" in chu):
        return "nội dung quá dài hoặc không hợp lệ", None
    try:
        with KHOA:
            goc = goc_luat(thu_muc)
            buoc = [goc]
            for p in duong.split("/"):
                buoc.append(buoc[-1] / p)
            f = buoc[-1]
            if any(os.path.islink(x) for x in buoc) or (f.exists() and not f.is_file()):
                return "đường không hợp lệ (liên kết hoặc thư mục)", None
            cu = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else None
            tran = cau_hinh(thu_muc)
            soat_gon = lambda: {(t, l) for t, _, l in soat(goc, tran)} if dang_dung(goc) else set()  # noqa: E731 - bỏ số dòng

            def dat(noi_dung):
                if noi_dung is None:
                    f.unlink(missing_ok=True)
                else:
                    chung.tao_thu_muc(f.parent)
                    chung.ghi_bi_mat(f, noi_dung)

            truoc = soat_gon()
            dat(chu)
            moi = sorted(soat_gon() - truoc)
            if moi:
                dat(cu)
                return "; ".join(f"{t}: {l}" for t, l in moi[:5]), cu
            return "", cu
    except OSError as e:  # tên quá dài, thư mục trùng tên tệp, đĩa đầy...: báo rõ, không văng
        return f"không ghi được tệp ({type(e).__name__})", None


# ---------------------------------------------------------------- Nhập / Xuất / Hoàn tác

def _loi_muc(i):
    """Lý do không nhận một mục trong zip, hoặc None."""
    ten = i.filename
    phan = ten.split("/")
    if ten.startswith("/") or "\\" in ten or re.match(r"[A-Za-z]:", ten) or "\0" in ten:
        return "đường tuyệt đối hoặc lạ"
    if ".." in phan:
        return "đường đi ra ngoài (..)"
    if stat.S_ISLNK(i.external_attr >> 16):
        return "liên kết (symlink)"
    if i.flag_bits & 1:
        return "tệp đặt mật khẩu"
    if not all(ten_hop_le(p) for p in phan if p):  # NK-68: cùng luật tên với luat_ghi (tên thiết bị Windows, ký tự cấm, ký tự điều khiển)
        return "tên không dùng được trên Windows hoặc có ký tự điều khiển"
    if i.is_dir():
        return None
    if not ten.lower().endswith(".md"):
        return "không phải tệp .md"
    if i.file_size > TOI_DA_TEP:
        return "tệp lớn hơn 1 MB"
    return None


def _rac(ten):
    """Rác của hệ điều hành và tệp ẩn: bỏ qua, không tính là lỗi (đường đi ra ngoài vẫn bị xét)."""
    phan = ten.split("/")
    return ".." not in phan and (phan[0] == "__MACOSX" or any(p.startswith(".") for p in phan) or phan[-1] in ("Thumbs.db", "desktop.ini"))


def _ten_rac(ten):
    """Tên ngắn của thứ bị bỏ trong một đường: ".agents/" (thư mục) hoặc "Thumbs.db" (tệp)."""
    phan = ten.split("/")
    for i, p in enumerate(phan):
        if p.startswith(".") or p == "__MACOSX" or p in ("Thumbs.db", "desktop.ini"):
            return p[:60] + ("/" if i < len(phan) - 1 else "")
    return phan[-1][:60]


def _giai_nen(du_lieu, dich, bo_qua):
    """Giải zip vào `dich`. Có một mục không hợp lệ là không nhận gì. Trả [lỗi chữ]."""
    try:
        z = zipfile.ZipFile(io.BytesIO(du_lieu))
        muc = [i for i in z.infolist() if not _rac(i.filename)]
        bo_qua += [_ten_rac(i.filename) for i in z.infolist() if _rac(i.filename) and not i.is_dir()]
        loi = [f"{i.filename[:200]}: {l}" for i in muc for l in [_loi_muc(i)] if l]
        tep = [i for i in muc if not i.is_dir()]
        if len(tep) > TOI_DA_SO_TEP:
            loi.append(f"quá {TOI_DA_SO_TEP} tệp")
        if sum(i.file_size for i in tep) > TOI_DA_TONG:
            loi.append("giải nén lớn hơn 20 MB")
        if loi:
            return loi[:50]
        ten = [i.filename for i in tep]
        dau = {t.split("/")[0] for t in ten}
        bo = ""
        if len(dau) == 1 and all("/" in t for t in ten) and not dau & {"tong", "luat-tong"}:  # zip gói trong một thư mục
            bo = dau.pop() + "/"
        thay = set()
        for i in tep:
            rel = i.filename[len(bo):]
            if rel.split("/")[0].casefold() == "luu-tru" or rel.casefold() in thay:
                return [f"{i.filename[:200]}: tên dành riêng hoặc trùng"]
            thay.add(rel.casefold())
            with z.open(i) as f:
                noi = f.read(TOI_DA_TEP + 1)
            if len(noi) > TOI_DA_TEP:
                return [f"{i.filename[:200]}: tệp lớn hơn 1 MB"]
            chung.tao_thu_muc((dich / rel).parent)
            (dich / rel).write_bytes(noi)
        return []
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError) as e:
        return ["không đọc được tệp zip: " + type(e).__name__]


def _doi_cho(nguon, dich):
    """Chuyển mọi thứ trong `nguon` (trừ luu-tru) sang `dich`."""
    chung.tao_thu_muc(dich)
    for p in list(nguon.iterdir()):
        if p.name != "luu-tru":
            shutil.move(str(p), str(dich / p.name))


def _ban_luu(goc):
    d = goc / "luu-tru"
    return sorted(p for p in d.iterdir() if p.is_dir() and not p.name.endswith("-da-hoan-tac")) if d.is_dir() else []


def _ten_moi(goc, duoi=""):
    goc_ten, n = time.strftime("%Y%m%d-%H%M%S"), 0
    while True:
        p = goc / "luu-tru" / f"{goc_ten}-{n:02d}{duoi}"
        if not p.exists():
            return p
        n += 1


DAU_VAN_TAY = ".dau-van-tay-nhap"  # tệp ẩn: bỏ qua khi soát/xuất/ghép (xem _rac), nên không lọt vào bộ luật


def _dau_bo(goc):
    """Dấu vân tay của bộ luật đang dùng: băm danh sách tệp .md + nội dung (bỏ luu-tru, tệp ẩn như cac_tep).
    Bộ đã bị sửa sau lần Nhập thì dấu đổi -> Hoàn tác không còn an toàn."""
    h = hashlib.sha256()
    for f in cac_tep(goc):
        b = (Path(goc) / f).read_bytes()
        h.update(f.encode("utf-8") + b"\0" + str(len(b)).encode() + b"\0" + b + b"\0")
    return h.hexdigest()


def nhap(thu_muc, du_lieu, bo_qua=None):
    """Nhập một .zip: giải vào chỗ tạm, soát, 0 lỗi mới thay (bộ cũ vào luu-tru/<ngày giờ>/). Trả [lỗi]; rỗng = đã áp dụng.
    bo_qua (list, nếu đưa vào) nhận tên của từng tệp ẩn/rác không nhập.
    Bộ vừa nhập được đóng dấu vân tay vào tệp ẩn cạnh nó: Hoàn tác chỉ lùi khi bộ còn đúng dấu đó."""
    with KHOA:
        goc = chung.tao_thu_muc(goc_luat(thu_muc))
        tam = Path(thu_muc) / "luat-tam"
        shutil.rmtree(tam, ignore_errors=True)
        chung.tao_thu_muc(tam)
        try:
            loi = _giai_nen(du_lieu, tam, [] if bo_qua is None else bo_qua) or chu_loi(soat(tam, cau_hinh(thu_muc)))
            if loi:
                return loi
            _doi_cho(goc, _ten_moi(goc))
            _doi_cho(tam, goc)
            (goc / DAU_VAN_TAY).write_text(_dau_bo(goc), encoding="utf-8")
            _bo_ban_doc(thu_muc)
            return []
        finally:
            shutil.rmtree(tam, ignore_errors=True)


def _bo_ban_doc(thu_muc):
    """Đổi bộ luật thì bản đọc đã cất thuộc bộ cũ: bỏ, để bộ mới mà lỗi cũng không lôi bản cũ ra."""
    shutil.rmtree(Path(thu_muc) / "luat-ban-doc", ignore_errors=True)


def _duoc_hoan_tac(goc):
    """(được?, lý do). Chỉ lùi khi có bản lưu VÀ bộ đang dùng còn đúng dấu vân tay của lần Nhập
    (bộ đã bị sửa từng tệp bằng luat_ghi / Lưu thẻ sau đó thì lùi là xoá mất các sửa ấy)."""
    if not _ban_luu(goc):
        return False, "không có bản để hoàn tác"
    d = goc / DAU_VAN_TAY
    if not d.is_file() or d.read_text(encoding="utf-8").strip() != _dau_bo(goc):
        return False, "Bộ luật đã sửa sau lần Nhập; hoàn tác từng sửa ở Lịch sử (ô chat Trợ lý)"
    return True, ""


def co_hoan_tac(thu_muc):
    return _duoc_hoan_tac(goc_luat(thu_muc))[0]


def hoan_tac(thu_muc):
    """Về bản lưu gần nhất (một bước). Bộ đang dùng được cất vào luu-tru/...-da-hoan-tac/. Trả False nếu không lùi được:
    hết bản lưu, bộ đã sửa sau lần Nhập, hoặc bản lưu cũ không có dấu vân tay (coi như không hoàn tác được)."""
    with KHOA:
        goc = goc_luat(thu_muc)
        duoc, _ = _duoc_hoan_tac(goc)
        if not duoc:
            return False
        _doi_cho(goc, _ten_moi(goc, "-da-hoan-tac"))
        ds = _ban_luu(goc)  # tính LẠI sau khi dời bộ đang dùng đi: bản lưu mới nhất lúc này mới là bản muốn lùi về
        _doi_cho(ds[-1], goc)
        ds[-1].rmdir()
        (goc / DAU_VAN_TAY).write_text(_dau_bo(goc), encoding="utf-8")  # bộ vừa lùi được đóng dấu: lùi tiếp vẫn an toàn
        _bo_ban_doc(thu_muc)
        return True


def xuat(thu_muc):
    """Byte .zip của bộ luật hiện tại (không có luu-tru)."""
    with KHOA:
        goc, ra = goc_luat(thu_muc), io.BytesIO()
        with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as z:
            for f in cac_tep(goc):
                z.write(goc / f, f)
        return ra.getvalue()


def kiem_thu_muc(duong):
    """run.py --kiem-luat <thư mục>: in lỗi, không áp dụng. Trả mã thoát."""
    p = Path(duong)
    if not p.is_dir():
        print(json.dumps("không có thư mục này", ensure_ascii=False))
        return 2
    loi = chu_loi(soat(p, cau_hinh(chung.thu_muc_du_lieu())))
    print("\n".join(loi + [f"{len(loi)} lỗi" if loi else "0 lỗi"]))
    return 1 if loi else 0
