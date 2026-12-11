"""Đợt 19: thư mục tuỳ biến <dữ liệu>/tuy-bien/ cho trợ lý ô chat web toàn quyền máy.

- tuy-bien/web/<tệp>: trang quản lý phục vụ tệp này TRƯỚC bản gốc (chỉ các đường trong TINH, chặn .. và liên kết ra ngoài).
- Chụp trước mỗi lô web có fm: tuy-bien/ (trừ luu-tru) và luat/ (trừ luu-tru) vào tuy-bien/luu-tru/<giờ>-<lô>/, giữ 30 bản mới nhất.
- Lô làm khác bản chụp thì có 1 dòng thay_doi loại tuy_bien; Hoàn tác về đúng bản chụp, đã đổi tiếp thì từ chối (so băm).
- Không chụp cơ sở dữ liệu."""

import hashlib
import os
import shutil
import tempfile
import time
from pathlib import Path

GIU = 30
LUU_TRU = "luu-tru"


def goc(thu_muc):
    return Path(thu_muc) / "tuy-bien"


def web(thu_muc):
    return goc(thu_muc) / "web"


def tep_tuy_bien(thu_muc, ten):
    """Đường tệp tuỳ biến cho tên tệp gốc trong TINH (vd "app.js", "vendor/xterm.js"), hoặc None nếu không có / ra ngoài thư mục."""
    if not thu_muc:
        return None
    try:
        d = web(thu_muc)
        if not d.is_dir():
            return None
        p = (d / ten)
        if ".." in Path(ten).parts or p.is_symlink():
            return None
        r = p.resolve(strict=True)
        r.relative_to(d.resolve())
        return r if r.is_file() else None
    except (OSError, ValueError):
        return None


def doc_tinh(thu_muc, goc_dir, ten):
    """Nội dung phục vụ cho một tệp tĩnh: bản tuỳ biến nếu có, không thì bản gốc."""
    p = tep_tuy_bien(thu_muc, ten)
    return (p or (Path(goc_dir) / ten)).read_bytes()


def _cay(g, bo_luu_tru):
    """Các tệp (đường tương đối) dưới g; bỏ thư mục luu-tru ở cấp đầu. Không đi theo liên kết thư mục."""
    g = Path(g)
    ra = []
    if not g.is_dir():
        return ra
    for r, ds, fs in os.walk(g, followlinks=False):
        if bo_luu_tru and Path(r) == g:
            ds[:] = [d for d in ds if d != LUU_TRU]
        ds.sort()
        for f in sorted(fs):
            ra.append(os.path.relpath(os.path.join(r, f), g))
    return ra


def bam(thu_muc):
    """Băm tuy-bien/ (trừ luu-tru) + luat/ (trừ luu-tru): tên tệp + nội dung (liên kết thì băm đích)."""
    h = hashlib.sha256()
    for nhan, d in (("tuy-bien", goc(thu_muc)), ("luat", Path(thu_muc) / "luat")):
        for rel in _cay(d, True):
            p = Path(d) / rel
            h.update(f"{nhan}/{rel}\0".encode())
            try:
                h.update(os.readlink(p).encode() if p.is_symlink() else p.read_bytes())
            except OSError:
                h.update(b"?")
            h.update(b"\0")
    return h.hexdigest()


def _chep(nguon, dich):
    nguon = Path(nguon)
    for rel in _cay(nguon, True):
        s, d = nguon / rel, Path(dich) / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_symlink():
            try:
                os.symlink(os.readlink(s), d)
            except OSError:  # Windows không có quyền tạo liên kết: bỏ qua, băm vẫn so theo đích
                pass
        else:
            shutil.copy2(s, d)


def chup(thu_muc, lo):
    """Chụp trước lô: trả (tên bản chụp, băm trước). Giữ GIU bản mới nhất."""
    luu = goc(thu_muc) / LUU_TRU
    luu.mkdir(parents=True, exist_ok=True)
    ten = f"{time.strftime('%Y%m%d-%H%M%S')}-{lo}"
    d = luu / ten
    n = 2
    while d.exists():
        d = luu / f"{ten}-{n}"
        n += 1
    for nhan, nguon in (("tuy-bien", goc(thu_muc)), ("luat", Path(thu_muc) / "luat")):
        (d / nhan).mkdir(parents=True, exist_ok=True)
        _chep(nguon, d / nhan)
    for cu in sorted((x for x in luu.iterdir() if x.is_dir()), key=lambda x: x.name)[:-GIU]:
        shutil.rmtree(cu, ignore_errors=True)
    return d.name, bam(thu_muc)


def _doi_cho(dich, moi, lui, da_doi):
    """Dời nội dung hiện tại của `dich` (trừ luu-tru) sang `lui`, rồi dời `moi` vào `dich`.
    Ghi mỗi bước đã làm vào `da_doi` để lần ngược khi lỗi giữa chừng."""
    for x in sorted(Path(dich).iterdir()):
        if x.name == LUU_TRU:
            continue
        os.replace(x, Path(lui) / x.name)
        da_doi.append((x, Path(lui) / x.name))
    for x in sorted(Path(moi).iterdir()):
        os.replace(x, Path(dich) / x.name)
        da_doi.append((Path(dich) / x.name, Path(moi) / x.name))


def _lui_lai(da_doi):
    """Dời ngược những gì _doi_cho đã dời. Trả True nếu dời ngược TRỌN, False nếu còn cái không dời được
    (dữ liệu cũ của cái đó vẫn nằm trong thư mục tạm, KHÔNG được xoá)."""
    tron = True
    for cu, tam_ in reversed(da_doi):
        try:
            os.replace(tam_, cu)
        except OSError:
            tron = False
    return tron


def ve_ban_chup(thu_muc, ten):
    """Về đúng bản chụp `ten`. Trả "" hoặc lỗi.

    Chép ĐỦ 2 phần của bản chụp vào thư mục tạm CÙNG Ổ trước, rồi mới hoán đổi từng phần: lỗi giữa chừng
    thì dữ liệu đang dùng vẫn nguyên (bước chép hỏng) hoặc được dời ngược (bước hoán đổi hỏng).
    Dời ngược không trọn thì GIỮ thư mục tạm và nói tên nó trong lỗi: dữ liệu cũ còn ở đó, xoá là mất."""
    d = goc(thu_muc) / LUU_TRU / ten
    if not ten or "/" in ten or "\\" in ten or ".." in ten or not d.is_dir():
        return "bản chụp không còn"
    tam_ = None
    try:
        tam_ = Path(tempfile.mkdtemp(prefix=".hoan-tac-", dir=thu_muc))
        moi = {}
        for nhan in ("tuy-bien", "luat"):
            (tam_ / nhan).mkdir(parents=True, exist_ok=True)
            _chep(d / nhan, tam_ / nhan)
            moi[nhan] = tam_ / nhan
        da_doi = []
        try:
            for nhan, dich in (("tuy-bien", goc(thu_muc)), ("luat", Path(thu_muc) / "luat")):
                dich.mkdir(parents=True, exist_ok=True)
                (tam_ / ("lui-" + nhan)).mkdir(parents=True, exist_ok=True)
                _doi_cho(dich, moi[nhan], tam_ / ("lui-" + nhan), da_doi)
        except OSError as e:
            if not _lui_lai(da_doi):  # dời ngược không trọn: dữ liệu cũ còn trong tam_, KHÔNG xoá
                giu, tam_ = tam_, None
                return "không hoán đổi được bản chụp: %s; dữ liệu cũ còn ở %s" % (e, giu)
            return "không hoán đổi được bản chụp: %s" % e
        return ""
    except OSError as e:
        return "không chép được bản chụp: %s" % e
    finally:
        if tam_ is not None:
            shutil.rmtree(tam_, ignore_errors=True)


def khoi_phuc(thu_muc):
    """run.py --khoi-phuc: dời tuy-bien/web/ sang tuy-bien/luu-tru/<giờ>-khoi-phuc/web (không xoá). Trả danh sách tệp đã dời (tương đối)."""
    w = web(thu_muc)
    if not w.is_dir() or not any(w.iterdir()):
        return []
    ds = _cay(w, False)
    dich = goc(thu_muc) / LUU_TRU / f"{time.strftime('%Y%m%d-%H%M%S')}-khoi-phuc"
    n = 2
    while dich.exists():
        dich = goc(thu_muc) / LUU_TRU / f"{time.strftime('%Y%m%d-%H%M%S')}-khoi-phuc-{n}"
        n += 1
    dich.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(w), str(dich / "web"))
    return ds
