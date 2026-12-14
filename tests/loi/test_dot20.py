"""Đợt 20: tự cập nhật từ GitHub Release. C1 = đọc Release, so bản, đối sha256 (hàm thuần, không mạng)."""

import hashlib

import pytest

from zalobot.loi.cap_nhat import (HOST_TAI, REPO, TIEN_TO, LoiCapNhat, doc_release, doc_sha, doi_sha,
                                  host_tai_hop_le, moi_hon, so_ban, url_hop_le)

BAN = "0.12.0"
TEN_ZIP = "ZaloBot-0.12.0.zip"
URL_ZIP = TIEN_TO + "v0.12.0/" + TEN_ZIP
URL_SHA = URL_ZIP + ".sha256"
HEX = "ab" * 32


def release(tag="v0.12.0", assets=None, body=""):
    """Khung JSON giống /repos/{REPO}/releases/latest."""
    if assets is None:
        assets = [{"name": TEN_ZIP, "browser_download_url": URL_ZIP},
                  {"name": TEN_ZIP + ".sha256", "browser_download_url": URL_SHA}]
    return {"tag_name": tag, "body": body, "assets": assets}


def asset(ten, url):
    return {"name": ten, "browser_download_url": url}


# --- so_ban ---------------------------------------------------------------

def test_20_1_so_ban_nhan_hai_dang_va_tra_none_khi_sai():
    assert so_ban("0.12.0") == (0, 12, 0)
    assert so_ban("v0.12.0") == (0, 12, 0)
    assert so_ban("01.2.3") == (1, 2, 3)  # số 0 dẫn đầu vẫn nhận
    assert so_ban("v1.2") is None
    assert so_ban("0.12.0-rc") is None
    assert so_ban("") is None and so_ban(None) is None and so_ban(110) is None


# --- moi_hon --------------------------------------------------------------

def test_20_1_moi_hon_so_theo_bo_khong_so_chuoi():
    assert moi_hon("0.12.0", "0.10.3") is True
    assert moi_hon("0.10.10", "0.10.9") is True  # so chuỗi thì sai
    assert moi_hon("v0.12.0", "0.10.3") is True
    assert moi_hon("0.12.0", "0.12.0") is False
    assert moi_hon("0.10.3", "0.12.0") is False
    assert moi_hon("0.11", "0.10.3") is False  # một bên sai dạng
    assert moi_hon("0.12.0", "mới nhất") is False


# --- url_hop_le -----------------------------------------------------------

def test_20_1_url_hop_le_dung_tien_to_va_mot_ten_tep():
    assert url_hop_le(URL_ZIP, BAN) is True
    assert url_hop_le(URL_SHA, BAN) is True
    assert url_hop_le(TIEN_TO + "v0.10.3/" + TEN_ZIP, BAN) is False  # sai tag
    assert url_hop_le("https://github.com/KHAC/zalobot/releases/download/v0.12.0/" + TEN_ZIP, BAN) is False
    assert url_hop_le(URL_ZIP + "?x=1", BAN) is False
    assert url_hop_le(URL_ZIP + "#phu", BAN) is False
    assert url_hop_le(TIEN_TO + "v0.12.0/thu-muc/" + TEN_ZIP, BAN) is False
    assert url_hop_le(TIEN_TO + "v0.12.0/..%2f" + TEN_ZIP, BAN) is False
    assert url_hop_le(TIEN_TO + "v0.12.0/", BAN) is False
    assert url_hop_le(URL_ZIP, "0.11") is False


# --- host_tai_hop_le ------------------------------------------------------

def test_20_1_host_tai_hop_le_chi_https_va_dung_nha():
    assert host_tai_hop_le("http://github.com/x") is False
    assert host_tai_hop_le("https://evil.com/x") is False
    assert host_tai_hop_le("https://objects.githubusercontent.com/x") is True
    assert host_tai_hop_le("https://GitHub.com/x") is True  # hạ chữ thường
    assert host_tai_hop_le("https://release-assets.githubusercontent.com/x") is True
    assert host_tai_hop_le("") is False
    assert set(HOST_TAI) == {"github.com", "objects.githubusercontent.com",
                             "release-assets.githubusercontent.com"}


# --- doc_release ----------------------------------------------------------

def test_20_1_doc_release_du_truong():
    r = doc_release(release(body="x" * 30000))
    assert r == {"ban": BAN, "ghi_chu": "x" * 20000, "zip": URL_ZIP, "sha": URL_SHA, "ten_zip": TEN_ZIP}


def test_20_1_doc_release_tag_sai_dang_tra_none():
    assert doc_release(release(tag="v0.11")) is None
    assert doc_release(release(tag="")) is None
    assert doc_release({"assets": []}) is None
    assert doc_release([]) is None


def test_20_1_doc_release_asset_repo_khac_thi_khong_co_zip():
    la = "https://github.com/KHAC/zalobot/releases/download/v0.12.0/" + TEN_ZIP
    r = doc_release(release(assets=[asset(TEN_ZIP, la), asset(TEN_ZIP + ".sha256", la + ".sha256")]))
    assert r["ban"] == BAN and r["zip"] is None and r["sha"] is None


def test_20_1_doc_release_asset_dung_repo_nhung_sai_tag():
    cu = TIEN_TO + "v0.10.3/" + TEN_ZIP
    r = doc_release(release(assets=[asset(TEN_ZIP, cu), asset(TEN_ZIP + ".sha256", cu + ".sha256")]))
    assert r["zip"] is None and r["sha"] is None


def test_20_1_doc_release_url_co_tham_so_thi_bo():
    r = doc_release(release(assets=[asset(TEN_ZIP, URL_ZIP + "?x=1"), asset(TEN_ZIP + ".sha256", URL_SHA)]))
    assert r["zip"] is None and r["sha"] == URL_SHA


def test_20_1_doc_release_khong_doc_url_tu_body():
    r = doc_release(release(assets=[], body="Tải tại " + URL_ZIP))
    assert r["zip"] is None and r["sha"] is None and URL_ZIP in r["ghi_chu"]  # body chỉ để hiển thị


def test_20_1_doc_release_ten_asset_lech_ban_thi_bo():
    cu = TIEN_TO + "v0.12.0/ZaloBot-0.10.3.zip"
    r = doc_release(release(assets=[asset("ZaloBot-0.10.3.zip", cu)]))
    assert r["zip"] is None


def test_20_1_doc_release_bo_qua_asset_di_dang():
    r = doc_release(release(assets=["chuoi", {"name": TEN_ZIP}, None,
                                 asset(TEN_ZIP, URL_ZIP), asset(TEN_ZIP + ".sha256", URL_SHA)]))
    assert r["zip"] == URL_ZIP and r["sha"] == URL_SHA


# --- doc_sha --------------------------------------------------------------

def test_20_1_doc_sha_dung():
    assert doc_sha(HEX + "  " + TEN_ZIP + "\n", TEN_ZIP) == HEX
    assert doc_sha((HEX.upper() + " *" + TEN_ZIP + "\r\n").encode(), TEN_ZIP) == HEX  # dạng nhị phân của sha256sum
    assert REPO == "AnthonyNguyen-lab/zalobot"


def test_20_1_doc_sha_ten_lech_thi_loi():
    with pytest.raises(LoiCapNhat):
        doc_sha(HEX + "  ZaloBot-0.10.3.zip\n", TEN_ZIP)
    with pytest.raises(LoiCapNhat):
        doc_sha(HEX + "  " + TEN_ZIP + ".sha256\n", TEN_ZIP)  # đúng tên nhưng sai đuôi


def test_20_1_doc_sha_sai_dang_thi_loi():
    with pytest.raises(LoiCapNhat):
        doc_sha(HEX[:63] + "  " + TEN_ZIP + "\n", TEN_ZIP)  # 63 hex
    with pytest.raises(LoiCapNhat):
        doc_sha(HEX + "   " + TEN_ZIP + "\n", TEN_ZIP)  # ba dấu cách
    with pytest.raises(LoiCapNhat):
        doc_sha("", TEN_ZIP)
    with pytest.raises(LoiCapNhat):
        doc_sha("\n" + HEX + "  " + TEN_ZIP, TEN_ZIP)  # dòng đầu rỗng


def test_20_1_doc_sha_tep_qua_1024_byte_thi_loi():
    with pytest.raises(LoiCapNhat):
        doc_sha(HEX + "  " + TEN_ZIP + "\n" + "x" * 1100, TEN_ZIP)
    # đúng 1024 byte thì vẫn nhận
    duoi = "x" * (1024 - len(HEX + "  " + TEN_ZIP + "\n"))
    assert doc_sha(HEX + "  " + TEN_ZIP + "\n" + duoi, TEN_ZIP) == HEX


# --- doi_sha --------------------------------------------------------------

def test_20_1_doi_sha_khop_va_lech(tmp_path):
    p = tmp_path / "ZaloBot-0.12.0.zip"
    du = b"ZaloBot" * 300000  # hơn 1 MB để chạy nhiều khúc
    p.write_bytes(du)
    doi_sha(p, hashlib.sha256(du).hexdigest())  # không ném
    doi_sha(p, hashlib.sha256(du).hexdigest().upper())  # hex hoa vẫn khớp

    hong = bytearray(du)
    hong[-1] ^= 0xFF  # lệch đúng 1 byte
    q = tmp_path / "hong.zip"
    q.write_bytes(bytes(hong))
    with pytest.raises(LoiCapNhat) as e:
        doi_sha(q, hashlib.sha256(du).hexdigest())
    assert str(e.value) == "sha256 không khớp"

# --- C2: Giải zip an toàn (test_20_2_) -------------------------------------

import zipfile
from zalobot.loi.cap_nhat import giai_zip_an_toan


def tao_zip_hop_le(tmp_path, ban="0.12.0", files=None):
    z_path = tmp_path / "test.zip"
    if files is None:
        files = {
            "run.py": b"print('run')",
            "zalobot/__init__.py": f'__version__ = "{ban}"'.encode(),
            "requirements.lock": b"pkg==1.0"
        }
    with zipfile.ZipFile(z_path, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return z_path


def test_20_2_giai_zip_thanh_cong(tmp_path):
    z_path = tao_zip_hop_le(tmp_path, "0.12.0")
    dich = tmp_path / "ZaloBot-0.12.0"
    res = giai_zip_an_toan(z_path, dich, "0.12.0")
    assert res == dich
    assert (dich / "run.py").exists()
    assert (dich / "zalobot/__init__.py").exists()
    assert (dich / "requirements.lock").exists()


def test_20_2_dich_da_ton_tai_thi_loi(tmp_path):
    z_path = tao_zip_hop_le(tmp_path, "0.12.0")
    dich = tmp_path / "ZaloBot-0.12.0"
    dich.mkdir()
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z_path, dich, "0.12.0")


@pytest.mark.parametrize("bad_name", [
    "../thoat.txt",
    "/abs.txt",
    "C:x.txt",
    "a/../../x.txt",
    "NUL",
    "con.txt",
    "a ",
    "a."
])
def test_20_2_tu_choi_ten_xau(tmp_path, bad_name):
    z_path = tmp_path / "bad.zip"
    with zipfile.ZipFile(z_path, "w") as zf:
        zf.writestr("run.py", b"")
        zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
        zf.writestr("requirements.lock", b"")
        zf.writestr(bad_name, b"data")
    
    dich = tmp_path / "dich"
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z_path, dich, "0.12.0")
    assert not dich.exists()


def test_20_2_tu_choi_thieu_tep_bat_buoc(tmp_path):
    z_path = tmp_path / "thieu.zip"
    with zipfile.ZipFile(z_path, "w") as zf:
        zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
        zf.writestr("requirements.lock", b"")
    dich = tmp_path / "dich"
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z_path, dich, "0.12.0")


def test_20_2_tu_choi_version_lech(tmp_path):
    z_path = tao_zip_hop_le(tmp_path, "0.10.3")
    dich = tmp_path / "dich"
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z_path, dich, "0.12.0")


def test_20_2_tu_choi_symlink(tmp_path):
    z_path = tmp_path / "sym.zip"
    with zipfile.ZipFile(z_path, "w") as zf:
        zf.writestr("run.py", b"")
        zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
        zf.writestr("requirements.lock", b"")
        info = zipfile.ZipInfo("symlink.txt")
        info.external_attr = 0o120000 << 16
        zf.writestr(info, b"target")
    dich = tmp_path / "dich"
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z_path, dich, "0.12.0")
    assert not dich.exists()


# --- C2b: lỗi lạ thành LoiCapNhat, không để lại mục nào ngoài đích -------------

BAD_NAMES = ["../thoat.txt", "/abs.txt", "C:x.txt", "a/../../x.txt", "../thoat/x.txt",
             "a\\..\\..\\x.txt", "NUL", "con.txt", "a ", "a."]


def _cay(goc):
    """Danh sách ĐỆ QUY mọi mục dưới goc (rỗng = sạch)."""
    import os
    ra = []
    for goc_dir, thu_muc, tep in os.walk(goc):
        for t in thu_muc:
            ra.append(os.path.relpath(os.path.join(goc_dir, t), goc))
        for f in tep:
            ra.append(os.path.relpath(os.path.join(goc_dir, f), goc))
    return sorted(ra)


def _zip_ten_xau(tmp_path, ten):
    import zipfile
    z = tmp_path / "xau.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("run.py", b"print(1)")
        zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
        zf.writestr("requirements.lock", b"")
        zf.writestr(ten, b"data")
    return z


@pytest.mark.parametrize("ten", BAD_NAMES)
def test_20_2_tu_choi_ten_xau_khong_de_lai_muc_nao(tmp_path, ten):
    """Từ chối tên xấu thì KHÔNG được để lại mục nào (kể cả thư mục) cạnh đích."""
    z = _zip_ten_xau(tmp_path, ten)
    truoc = _cay(tmp_path)
    dich = tmp_path / "ZaloBot-0.12.0"
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z, dich, "0.12.0")
    assert not dich.exists()
    assert _cay(tmp_path) == truoc  # chỉ còn đúng tệp zip lúc đầu, thư mục tạm đã dọn


def _sua_co_khai(z_path, ten, khai=10):
    """Sửa cỡ khai báo của MỘT mục trong zip: local header (offset 22) và central directory (offset 24)."""
    import struct
    ten_b = ten.encode()
    d = bytearray(z_path.read_bytes())
    da_sua = 0
    for i in range(len(d) - 30):
        if d[i:i + 4] == b"PK\x03\x04":  # local file header
            n = struct.unpack("<H", d[i + 26:i + 28])[0]
            if d[i + 30:i + 30 + n] == ten_b:
                struct.pack_into("<I", d, i + 22, khai)
                da_sua += 1
        elif d[i:i + 4] == b"PK\x01\x02":  # central directory header
            n = struct.unpack("<H", d[i + 28:i + 30])[0]
            if d[i + 46:i + 46 + n] == ten_b:
                struct.pack_into("<I", d, i + 24, khai)
                da_sua += 1
    assert da_sua == 2, da_sua
    z_path.write_bytes(bytes(d))


def test_20_2_zip_bom_co_khai_nho_hon_that(tmp_path):
    """zip khai file_size 10 nhưng thật 100000 byte -> LoiCapNhat, không để lại mục nào."""
    import zipfile
    z = tmp_path / "bom.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("run.py", b"print(1)")
        zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
        zf.writestr("requirements.lock", b"")
        zf.writestr("to.bin", b"A" * 100000)
    _sua_co_khai(z, "to.bin", 10)
    truoc = _cay(tmp_path)
    dich = tmp_path / "ZaloBot-0.12.0"
    with pytest.raises(LoiCapNhat) as e:
        giai_zip_an_toan(z, dich, "0.12.0")
    assert not dich.exists()
    assert _cay(tmp_path) == truoc  # chỉ còn tệp zip, thư mục tạm đã dọn
    assert "zip" in str(e.value)  # lỗi thô (BadZipFile/CRC) đã thành LoiCapNhat


def test_20_2_zip_hong_thanh_loi_cap_nhat(tmp_path):
    """Tệp không phải zip -> LoiCapNhat, không lọt BadZipFile thô."""
    z = tmp_path / "hong.zip"
    z.write_bytes(b"khong phai zip")
    dich = tmp_path / "dich"
    truoc = _cay(tmp_path)
    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z, dich, "0.12.0")
    assert not dich.exists()
    assert _cay(tmp_path) == truoc


def test_20_2_giai_xong_thu_muc_tam_khong_con(tmp_path):
    """Giải đạt thì thư mục tạm biến thành dich, không còn .zalobot-tai-* nào."""
    z = tao_zip_hop_le(tmp_path, "0.12.0")
    dich = tmp_path / "ZaloBot-0.12.0"
    giai_zip_an_toan(z, dich, "0.12.0")
    assert dich.is_dir()
    assert not [x for x in _cay(tmp_path) if x.startswith(".zalobot-tai-")]
