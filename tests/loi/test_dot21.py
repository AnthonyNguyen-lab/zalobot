"""Đợt 21: dọn mã. A2 = index DB, A3 = Ep không phình bộ nhớ, NK-107 = zip-slip, A4 = git archive."""

from pathlib import Path

import pytest

from tests.helpers import tam
from tests.loi.test_dieu_hanh import BOT, NHOM, tao
from zalobot.loi import db as kho


def ten_index(db, bang):
    return {x["name"] for x in db.cac_hang("PRAGMA index_list(%s)" % bang)}


def test_21_a2_index_db_va_thread_biet():
    duong = tam() / "a.db"
    db = kho.DB(duong)
    assert {"ix_tin_thread"} <= ten_index(db, "tin")
    assert {"ix_so_gui_cli"} <= ten_index(db, "so_gui")
    assert {"ix_lo_trang_thai"} <= ten_index(db, "lo")
    db.c.close()

    # mở lại cùng tệp (DB cũ) không lỗi, index vẫn còn
    lai = kho.DB(duong)
    assert {"ix_tin_thread"} <= ten_index(lai, "tin")
    assert {"ix_so_gui_cli"} <= ten_index(lai, "so_gui")
    assert {"ix_lo_trang_thai"} <= ten_index(lai, "lo")
    lai.c.close()

    # thread_biet: nhiều tin cùng một thread vẫn chỉ một dòng
    dh, db, _, _ = tao()
    db.kv_dat("bot_uid", BOT)
    for i in range(3):
        db.luu_tin(dict(msg_id="m%d" % i, thread=NHOM, uid="300", ten="An", chu="x", gio=1, loai="nhom"), 0)
    ds = dh.thread_biet()
    assert ds.count(NHOM) == 1 and ds == sorted(set(ds))


# ---- A6: biến môi trường GitHub của bộ kiểm chỉ nhận khi có cờ ----

def test_21_a6_bien_gia_chi_nhan_khi_co_co(monkeypatch):
    from zalobot.loi import cap_nhat, doi_ban

    monkeypatch.delenv("ZALOBOT_BO_KIEM", raising=False)
    monkeypatch.setenv("ZALOBOT_GH_API", "http://127.0.0.1:9/api")
    monkeypatch.setenv(doi_ban.GH_TAI, "http://127.0.0.1:9/tai/")
    # 1. có GH_API nhưng KHÔNG có cờ -> vẫn là api.github.com
    assert cap_nhat._api_goc() == cap_nhat.API_MAC_DINH
    # 2. có GH_TAI nhưng KHÔNG có cờ -> URL tải giữ nguyên github.com
    url = cap_nhat.TIEN_TO + "v0.12.0/ZaloBot-0.12.0.zip"
    assert doi_ban._doi_dich(url) == url

    # 3. có cờ -> dùng đúng giá trị biến
    monkeypatch.setenv("ZALOBOT_BO_KIEM", "1")
    assert cap_nhat._api_goc() == "http://127.0.0.1:9/api"
    assert doi_ban._doi_dich(url) == "http://127.0.0.1:9/tai/AnthonyNguyen-lab/zalobot/releases/download/v0.12.0/ZaloBot-0.12.0.zip"


# ---- A3: Ep không phình bộ nhớ ----

def test_21_a3_doc_gui_tin_tay_sai_the_cat_theo_cua_so():
    from zalobot.loi import mcp

    e = mcp.Ep()
    e.them_lo(1, "A", ("tl", "tc"), "a" * 32, 0, 0.0)  # lô mở suốt 30 phút
    # 10 000 lời gọi messages rải trong 30 phút (mỗi 0,18 giây)
    gio = [0.18 * (i + 1) for i in range(10000)]
    for t in gio:
        e.goi(t, "a" * 32, "messages", {})
    assert e.rate_doc == 0  # đọc không trần: chỉ đo độ phình
    con_lai = sum(1 for s in gio if gio[-1] - s < mcp.GIAY_CUA_SO)
    assert len(e.doc) == con_lai and con_lai < 1000  # chỉ còn lời gọi trong 60 giây cuối

    # sai_the: 1000 lần thẻ lạ rải trong 30 phút, khoá kênh tan sau 120 giây
    t = 0.0
    for _ in range(1000):
        t += 1.8
        e.goi(t, "b" * 32, "send", {"message": "x"})
    assert len(e.sai_the) <= mcp.GIAY_CUA_SO


def test_21_a3_lo_dong_qua_600_giay_thi_don_nhung_van_bao_the_chet():
    from zalobot.loi import mcp

    e = mcp.Ep()
    e.them_lo(1, "A", ("tl", "tc"), "a" * 32, 0, 0.0)
    assert e.goi(1.0, "a" * 32, "messages", {}) == "ok"
    e.dong_lo(1, 10.0)
    assert e.goi(20.0, "a" * 32, "messages", {}) == "the_chet"   # vừa đóng: còn trong self.lo
    assert "a" * 32 in e.lo
    assert e.goi(700.0, "a" * 32, "messages", {}) == "the_chet"  # quá 600 giây: đã dọn
    assert "a" * 32 not in e.lo
    assert e.goi(701.0, "c" * 32, "messages", {}) == "the_sai"   # thẻ lạ vẫn the_sai

    # trần the_chet: vượt 1000 thì bỏ bớt mục cũ nhất
    for i in range(mcp.TRAN_THE_CHET + 5):
        the = "%032x" % i
        e.them_lo(100 + i, "A", ("tl",), the, 0, 0.0)
        e.dong_lo(100 + i, 0.0)
    e.goi(900.0, "f" * 32, "messages", {})
    assert len(e.the_chet) <= mcp.TRAN_THE_CHET


# ---- NK-107: test riêng cho từng lớp chặn zip-slip ----

def test_21_nk107_ten_hop_le_zip():
    from zalobot.loi.cap_nhat import _ten_hop_le_zip

    for ten in ["../x", "/abs", "C:x", "..\\x", "a/../../x", "NUL", "con.txt"]:
        assert _ten_hop_le_zip(ten) is False, ten
    assert _ten_hop_le_zip("zalobot/a.py") is True


def test_21_nk107_lop_resolve_chan_symlink_co_san(tmp_path, monkeypatch):
    """Lớp resolve: thư mục tạm đã có symlink `a` trỏ RA NGOÀI thì mục `a/b.txt` phải bị chặn.

    `giai_zip_an_toan` luôn giải vào thư mục tạm MỚI (tên ngẫu nhiên), nên bình thường không gặp symlink
    có sẵn. Ở đây ta ghim tên bằng cách vá `secrets.token_hex` để dựng đúng tình huống đó.
    """
    import secrets
    import zipfile

    from zalobot.loi.cap_nhat import LoiCapNhat, giai_zip_an_toan

    monkeypatch.setattr(secrets, "token_hex", lambda n: "nk107test0001")
    goc = tmp_path / "goc"
    goc.mkdir()
    ngoai = tmp_path / "ngoai"
    ngoai.mkdir()
    tam_dir = goc / ".zalobot-tai-nk107test0001"
    tam_dir.mkdir()
    try:
        (tam_dir / "a").symlink_to(ngoai, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("máy không tạo được symlink")

    z = tmp_path / "x.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("run.py", b"print(1)")
        zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
        zf.writestr("requirements.lock", b"pkg==1.0")
        zf.writestr("a/b.txt", b"thoat ra ngoai")

    with pytest.raises(LoiCapNhat):
        giai_zip_an_toan(z, goc / "dich", "0.12.0")
    assert not (ngoai / "b.txt").exists()


def test_21_nk107_lop_ten_chan_trong_giai_zip(tmp_path, monkeypatch):
    """Lớp TÊN phải tự chặn được: zip chỉ có 1 mục mà lớp resolve KHÔNG thấy sai (đường dẫn tương đối
    bình thường) nhưng bị danh sách tên Windows cấm. Bỏ lớp tên đi thì test này trượt."""
    import zipfile

    from zalobot.loi import cap_nhat
    from zalobot.loi.cap_nhat import LoiCapNhat, giai_zip_an_toan

    def tao_zip(ten_muc):
        z = tmp_path / ("z-" + ten_muc.replace("/", "_") + ".zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("run.py", b"print(1)")
            zf.writestr("zalobot/__init__.py", b'__version__ = "0.12.0"')
            zf.writestr("requirements.lock", b"pkg==1.0")
            zf.writestr(ten_muc, b"noi dung")
        return z

    for ten_muc in ("con.txt", "zalobot/NUL"):
        z = tao_zip(ten_muc)
        dich = tmp_path / ("dich-" + ten_muc.replace("/", "_"))
        with pytest.raises(LoiCapNhat):
            giai_zip_an_toan(z, dich, "0.12.0")
        assert not dich.exists()

    # Đối chứng: đúng zip đó, chỉ vô hiệu lớp TÊN thì giải được -> chứng minh lớp tên mới là thứ chặn
    z = tao_zip("con.txt")
    monkeypatch.setattr(cap_nhat, "_ten_hop_le_zip", lambda ten: True)
    dich = tmp_path / "dich-doi-chung"
    assert giai_zip_an_toan(z, dich, "0.12.0") == dich
    assert (dich / "con.txt").read_bytes() == b"noi dung"


# ---- A4: không đưa tools đo vào zip phát hành ----

def test_21_a4_git_archive_khong_co_tools_do(tmp_path):
    import shutil
    import subprocess
    import tarfile

    if not shutil.which("git"):
        pytest.skip("máy không có git")
    goc_repo = Path(__file__).resolve().parents[2]
    ra = tmp_path / "x.tar"
    r = subprocess.run(["git", "archive", "--format=tar", "-o", str(ra), "HEAD"],
                       cwd=goc_repo, capture_output=True)
    assert r.returncode == 0, r.stderr
    with tarfile.open(ra) as tf:
        ten = set(tf.getnames())
    for x in ("tools/do_doi_ban.py", "tools/do_tat_bot.py", "tools/ve_bieu_tuong.py"):
        assert x not in ten, x
    assert "run.py" in ten and "zalobot/__init__.py" in ten


# ---- A9b: ghi loại lỗi khi không lấy được hồ sơ nhóm ----

def test_21_a9b_the_vai_ghi_log_loai_loi(caplog):
    import logging
    import types

    from zalobot.loi import the_vai

    def no(_thread):
        raise RuntimeError("Zalo chưa đăng nhập")

    app = types.SimpleNamespace(bot_uid="", ho_so_nhom=no)
    with caplog.at_level(logging.WARNING, logger="the_vai"):
        ra, map_ = the_vai.thanh_vien(app, "nhom-1")
    assert ra == [] and map_ == {}
    assert any("RuntimeError" in r.message and r.levelno == logging.WARNING for r in caplog.records)
