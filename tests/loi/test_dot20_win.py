"""Đợt 20, phần máy Windows (26074): W1 chuẩn bị bản mới, W2 đổi bản, W3 quay về. Máy chủ GitHub giả cục bộ qua ZALOBOT_GH_TAI;
lệnh con (venv, pip, kiem-cai) dùng `chay` giả. Phần chạy thật (bot, lối tắt, Job) đo ở tools/do_doi_ban.py."""

import hashlib
import io
import json
import os
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.helpers import tam
from zalobot.loi import cap_nhat, doi_ban
from zalobot.loi.cap_nhat import LoiCapNhat

BAN = "0.11.5"
TIEN_TO = "https://github.com/AnthonyNguyen-lab/zalobot/releases/download/v%s/" % BAN


def dung_zip(ban=BAN, them=None, thieu=()):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ten, nd in {"run.py": "print('x')\n", "zalobot/__init__.py": '__version__ = "%s"\n' % ban,
                        "requirements.lock": "# trong\n", **(them or {})}.items():
            ten not in thieu and z.writestr(ten, nd)
    return b.getvalue()


class MayGia:
    """GitHub giả: /AnthonyNguyen-lab/zalobot/releases/download/v<ban>/<tệp>, có chuyển hướng /chuyen/<tệp> sang host khác."""

    def __init__(self, tep):
        self.tep, self.da_goi = tep, []
        gia = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                gia.da_goi.append(self.path)
                p = self.path
                if "/chuyen/" in p:
                    self.send_response(302)
                    self.send_header("Location", "https://objects.githubusercontent.com/" + p.split("/chuyen/")[1])
                    return self.end_headers()
                if p.startswith("/@objects.githubusercontent.com/"):
                    p = "/" + p[len("/@objects.githubusercontent.com/"):]
                nd = gia.tep.get(p.split("/")[-1])
                if nd is None:
                    self.send_response(404)
                    return self.end_headers()
                self.send_response(200)
                self.send_header("Content-Length", str(len(nd)))
                self.end_headers()
                self.wfile.write(nd)

        self.s = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d/" % self.s.server_address[1]

    def dong(self):
        self.s.shutdown()


def moi_truong(monkeypatch, zip_b=None, sha_chu=None, ban=BAN, chuyen_huong=False):
    z = zip_b if zip_b is not None else dung_zip(ban)
    ten = "ZaloBot-%s.zip" % ban
    sha = sha_chu if sha_chu is not None else "%s  %s\n" % (hashlib.sha256(z).hexdigest(), ten)
    may = MayGia({ten: z, ten + ".sha256": sha.encode()})
    monkeypatch.setenv("ZALOBOT_BO_KIEM", "1")
    monkeypatch.setenv(doi_ban.GH_TAI, may.url)
    tt = cap_nhat.doc_release({"tag_name": "v" + ban, "body": "", "assets": [
        {"name": ten, "browser_download_url": TIEN_TO.replace(BAN, ban) + ten},
        {"name": ten + ".sha256", "browser_download_url": TIEN_TO.replace(BAN, ban) + ten + ".sha256"}]})
    return may, tt


def cha_gia():
    cha = tam() / "cha"
    (cha / "app" / "zalobot").mkdir(parents=True)
    (cha / "app" / "run.py").write_text("goc\n")
    (cha / "app" / "zalobot" / "__init__.py").write_text('__version__ = "0.10.9"\n')
    return cha


def anh_chup(thu_muc):
    return {str(p.relative_to(thu_muc)): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(thu_muc).rglob("*") if p.is_file()}


class ChayGia:
    """Thay subprocess.run: venv tạo thư mục, pip và kiem-cai trả mã theo cấu hình."""

    def __init__(self, pip=0, kiem=0, kiem_chu="PASS python\nPASS cong_web\n"):
        self.pip, self.kiem, self.kiem_chu, self.goi = pip, kiem, kiem_chu, []

    def __call__(self, argv, **k):
        self.goi.append([str(x) for x in argv])
        if argv[1:3] == ["-m", "venv"]:
            (Path(argv[3]) / "Scripts").mkdir(parents=True)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "pip" in argv:
            return SimpleNamespace(returncode=self.pip, stdout="", stderr="ERROR: khong co mang" if self.pip else "")
        return SimpleNamespace(returncode=self.kiem, stdout=self.kiem_chu, stderr="")


def thu(cha, tt, chay, bao=None):
    return doi_ban.chuan_bi(tt, cha, "python-goc", chay, bao or (lambda b: None))


def kiem_tra_giu_ban_cu(cha, truoc, chay=None):
    assert anh_chup(cha / "app") == truoc  # thư mục cài cũ không đổi byte nào
    assert not list(cha.glob(".zalobot-tai-*"))  # tệp tải đã xoá
    d = doi_ban.doc_trang_thai(cha)
    assert d["lan_cuoi"]["ket_qua"] == "truot" and d["lan_cuoi"]["loi"]
    assert d["hien_tai"] is None  # chưa đổi bản


def test_20_w1_du_duong_den_kiem_cai_pass(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha, buoc, chay = cha_gia(), [], ChayGia()
    truoc = anh_chup(cha / "app")
    moi = thu(cha, tt, chay, buoc.append)
    assert moi == cha / ("ZaloBot-" + BAN) and (moi / "run.py").exists() and (moi / ".venv").is_dir()
    assert buoc == ["tải sha256", "tải zip", "đối sha256", "giải zip", "tạo môi trường python", "cài thư viện", "kiểm cài đặt"]
    assert chay.goi[0][:3] == ["python-goc", "-m", "venv"]  # python gốc của bot đang chạy
    assert chay.goi[1][1:3] == ["-m", "pip"] and "requirements.lock" in chay.goi[1]
    assert chay.goi[2][-2:] == ["--kiem-cai", "tat-ca"]
    assert anh_chup(cha / "app") == truoc and not list(cha.glob(".zalobot-tai-*"))
    assert not (cha / "zalobot-ban.json").exists()  # chuẩn bị chưa đổi gì


def test_20_w1_chuyen_huong_khi_tai_soat_host(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    d = tam() / "t.zip"
    # tải qua chuyển hướng tới host GitHub hợp lệ: được; host lạ: bị chặn
    tt2 = "https://github.com/AnthonyNguyen-lab/zalobot/chuyen/ZaloBot-%s.zip" % BAN
    assert doi_ban.tai(tt2, d, 1 << 20) > 0 and d.read_bytes() == may.tep["ZaloBot-%s.zip" % BAN]
    with pytest.raises(LoiCapNhat):
        doi_ban.tai("http://github.com/x", tam() / "u", 10)  # http: không phải https
    with pytest.raises(LoiCapNhat):
        doi_ban.tai("https://evil.example/x", tam() / "u", 10)


def test_20_w1_tai_qua_gioi_han_thi_dung(monkeypatch):
    may, tt = moi_truong(monkeypatch, zip_b=dung_zip(them={"big.bin": "x" * 5000}))
    d = tam() / "t.zip"
    with pytest.raises(LoiCapNhat, match="quá lớn"):
        doi_ban.tai(tt["zip"], d, 100)
    assert not d.exists()


def test_20_w1_sha_lech(monkeypatch):
    may, tt = moi_truong(monkeypatch, sha_chu="%s  ZaloBot-%s.zip\n" % ("0" * 64, BAN))
    cha = cha_gia()
    truoc = anh_chup(cha / "app")
    with pytest.raises(LoiCapNhat, match="sha256"):
        thu(cha, tt, ChayGia())
    kiem_tra_giu_ban_cu(cha, truoc)
    assert not (cha / ("ZaloBot-" + BAN)).exists()


def test_20_w1_zip_co_duong_thoat(monkeypatch):
    may, tt = moi_truong(monkeypatch, zip_b=dung_zip(them={"../thoat.txt": "x"}))
    cha = cha_gia()
    truoc = anh_chup(cha / "app")
    with pytest.raises(LoiCapNhat):
        thu(cha, tt, ChayGia())
    kiem_tra_giu_ban_cu(cha, truoc)
    assert not (cha.parent / "thoat.txt").exists() and not (cha / "thoat.txt").exists()


def test_20_w1_pip_truot_doi_thanh_hong_chi_giu_mot(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha = cha_gia()
    (cha / "ZaloBot-0.0.1-hong-20200101-000000").mkdir()  # -hong cũ: chỉ giữ cái mới nhất
    truoc = anh_chup(cha / "app")
    with pytest.raises(LoiCapNhat, match="pip"):
        thu(cha, tt, ChayGia(pip=1))
    kiem_tra_giu_ban_cu(cha, truoc)
    hong = list(cha.glob("ZaloBot-*-hong-*"))
    assert len(hong) == 1 and hong[0].name.startswith("ZaloBot-%s-hong-" % BAN) and not (cha / ("ZaloBot-" + BAN)).exists()


def test_20_w1_kiem_cai_truot(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha = cha_gia()
    truoc = anh_chup(cha / "app")
    with pytest.raises(LoiCapNhat, match="kiem-cai"):
        thu(cha, tt, ChayGia(kiem=0, kiem_chu="PASS python\nTRUOT cong_web bi_chiem\n"))  # mã 0 nhưng có dòng TRUOT vẫn là trượt
    kiem_tra_giu_ban_cu(cha, truoc)
    assert len(list(cha.glob("ZaloBot-*-hong-*"))) == 1


def test_20_w1_cha_khong_ghi_duoc(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha = tam() / "khong-co" / "cha"  # thư mục cha không tồn tại: không tạo được thư mục tải
    with pytest.raises(LoiCapNhat, match="không ghi được"):
        thu(cha, tt, ChayGia())
    with pytest.raises(LoiCapNhat, match="không ghi được"):
        doi_ban.ghi_trang_thai(cha, {"hien_tai": "x"})
    assert not cha.exists()


def test_20_w1_trang_thai_ghi_roi_doc():
    cha = cha_gia()
    assert doi_ban.doc_trang_thai(cha) == {"hien_tai": None, "truoc": None, "lan_cuoi": None}
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "ZaloBot-1", "truoc": "app", "lan_cuoi": {"ban": "1", "ket_qua": "dat", "loi": "", "gio": "g"}})
    d = doi_ban.doc_trang_thai(cha)
    assert d["hien_tai"] == "ZaloBot-1" and d["truoc"] == "app" and d["lan_cuoi"]["ket_qua"] == "dat"
    assert not list(cha.glob("*.tmp"))


def test_20_w1_cha_cai_la_cha_thu_muc_chua_run_py():
    assert (doi_ban.cha_cai() / doi_ban.thu_muc_cai().name / "run.py").exists() and doi_ban.thu_muc_cai().parent == doi_ban.cha_cai()


def test_20_w1_thieu_asset_khong_tai_gi():
    tt = cap_nhat.doc_release({"tag_name": "v" + BAN, "assets": []})
    cha = cha_gia()
    with pytest.raises(LoiCapNhat, match="thiếu"):
        thu(cha, tt, ChayGia())
    assert doi_ban.doc_trang_thai(cha)["lan_cuoi"]["ket_qua"] == "truot"


# ---- web: POST/GET /api/cap-nhat (luồng nền, 409 khi đang chạy) ----

def test_20_w1_cap_nhat_luong_nen_va_409(monkeypatch):
    cha = cha_gia()
    cho, xong = threading.Event(), threading.Event()
    goi = []

    def lay():
        cho.wait(10)
        raise LoiCapNhat("khong co mang")

    cn = doi_ban.CapNhat(cha=cha, lay=lay, chuyen=lambda *a: goi.append(a))
    assert cn.cap_nhat()[0] == 200
    assert cn.xem()["dang_chay"] is True
    assert cn.cap_nhat()[0] == 409  # đang chạy mà bấm nữa
    cho.set()
    cn.luong.join(10)
    x = cn.xem()
    assert x["dang_chay"] is False and x["loi"] == "khong co mang" and goi == []
    assert set(x) >= {"dang_chay", "buoc", "loi", "hien_tai", "truoc"}


def test_20_w1_cap_nhat_bang_ban_cu_hon_thi_tu_choi(monkeypatch):
    cha = cha_gia()
    cn = doi_ban.CapNhat(cha=cha, lay=lambda: {"ban": "0.0.1", "zip": "x", "sha": "y", "ten_zip": "z"}, chuyen=lambda *a: 1 / 0)
    cn.cap_nhat()
    cn.luong.join(10)
    assert "mới nhất" in cn.xem()["loi"]


# ---- W2: tiến trình đổi bản (lệnh con giả; phần Job/khởi động thật đo ở tools/do_doi_ban.py) ----

def ban_gia(cha, ten, ver):
    d = cha / ten
    (d / "zalobot").mkdir(parents=True, exist_ok=True)
    (d / "run.py").write_text("x\n")
    (d / "zalobot" / "__init__.py").write_text('__version__ = "%s"\n' % ver)
    return d


class ChayDoiBan:
    """Lệnh con giả cho chay_doi_ban: ghi lại mọi lệnh; --bat-nen của thư mục `hong` trả 1."""

    def __init__(self, hong=(), song=None):
        self.goi, self.hong, self.song = [], set(hong), song if song is not None else []

    def __call__(self, argv, **k):
        thu_muc, lenh = Path(argv[1]).parent.name, argv[2]
        self.goi.append((thu_muc, lenh))
        if lenh == "--bat-nen" and thu_muc not in self.hong:
            self.song.append(thu_muc)
        return SimpleNamespace(returncode=1 if lenh == "--bat-nen" and thu_muc in self.hong else 0, stdout="", stderr="")


@pytest.fixture
def mt(monkeypatch):
    du_lieu = tam() / "du-lieu"
    du_lieu.mkdir()
    monkeypatch.setenv("ZALOBOT_DU_LIEU", str(du_lieu))
    monkeypatch.setattr(doi_ban, "pid_song", lambda pid: False)
    cha = tam() / "cha"
    cha.mkdir()
    return cha


def dang_chay_theo(monkeypatch, song):
    monkeypatch.setattr(doi_ban.chung, "dang_chay", lambda d: bool(song))


def test_20_w2_doi_dat_len_ghi_trang_thai_xoa_ban_truoc_cu(mt, monkeypatch):
    cha = mt
    cu, moi, rat_cu = ban_gia(cha, "ZaloBot-0.11.5", "0.11.5"), ban_gia(cha, "ZaloBot-0.11.6", "0.11.6"), ban_gia(cha, "ZaloBot-0.10.9", "0.10.9")
    doi_ban.ghi_trang_thai(cha, {"hien_tai": cu.name, "truoc": rat_cu.name, "lan_cuoi": None})
    song = []
    dang_chay_theo(monkeypatch, song)
    chay = ChayDoiBan(song=song)
    assert doi_ban.chay_doi_ban(111, cu, moi, "len", chay=chay, cho=lambda s: None) == 0
    assert [x[1] for x in chay.goi] == ["--bat-nen", "--tao-loi-tat"] and all(x[0] == moi.name for x in chay.goi)
    d = doi_ban.doc_trang_thai(cha)
    assert (d["hien_tai"], d["truoc"]) == (moi.name, cu.name) and d["lan_cuoi"]["ket_qua"] == "dat" and d["lan_cuoi"]["ban"] == "0.11.6"
    assert not rat_cu.exists() and cu.exists() and moi.exists()  # chỉ giữ 1 bản cũ


def test_20_w2_xoa_ban_cu_chi_khi_an_toan(mt):
    cha = mt
    ngoai = tam() / "ngoai"
    ban_gia(ngoai.parent, "ngoai", "0.0.1")
    thieu = cha / "thieu-run"
    thieu.mkdir()
    giu = ban_gia(cha, "ZaloBot-giu", "1")
    ok = ban_gia(cha, "ZaloBot-ok", "1")
    for ten in ("../" + ngoai.name, str(ngoai), "thieu-run", "", None, "..", "ZaloBot-giu", "ZaloBot-khong-co"):
        assert doi_ban.xoa_ban_truoc_cu(cha, ten, giu=("ZaloBot-giu",)) is False
    assert giu.exists() and ngoai.exists() and thieu.exists()
    assert doi_ban.xoa_ban_truoc_cu(cha, "ZaloBot-ok", giu=()) is True and not ok.exists()


def test_20_w2_quay_ve_khong_xoa_ban_nao(mt, monkeypatch):
    cha = mt
    cu, truoc = ban_gia(cha, "ZaloBot-0.11.6", "0.11.6"), ban_gia(cha, "ZaloBot-0.11.5", "0.11.5")
    doi_ban.ghi_trang_thai(cha, {"hien_tai": cu.name, "truoc": truoc.name, "lan_cuoi": None})
    song = []
    dang_chay_theo(monkeypatch, song)
    assert doi_ban.chay_doi_ban(1, cu, truoc, "ve", chay=ChayDoiBan(song=song), cho=lambda s: None) == 0
    d = doi_ban.doc_trang_thai(cha)
    assert (d["hien_tai"], d["truoc"]) == (truoc.name, cu.name) and cu.exists() and truoc.exists()  # đổi chỗ, không xoá


def test_20_w2_ban_moi_khong_bat_duoc_bat_lai_ban_cu_giu_loi_tat(mt, monkeypatch):
    cha = mt
    cu, moi = ban_gia(cha, "app", "0.11.5"), ban_gia(cha, "ZaloBot-0.11.6", "0.11.6")
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "app", "truoc": None, "lan_cuoi": None})
    song = []
    dang_chay_theo(monkeypatch, song)
    chay = ChayDoiBan(hong={moi.name}, song=song)
    assert doi_ban.chay_doi_ban(1, cu, moi, "len", chay=chay, cho=lambda s: None) == 1
    assert chay.goi == [(moi.name, "--bat-nen"), (moi.name, "--tat"), ("app", "--bat-nen")]  # bật mới trượt -> dọn mới -> bật lại cũ
    assert not any(x[1] == "--tao-loi-tat" for x in chay.goi)  # lối tắt giữ cũ
    d = doi_ban.doc_trang_thai(cha)
    assert d["hien_tai"] == "app" and d["truoc"] is None and d["lan_cuoi"]["ket_qua"] == "truot" and cu.exists() and moi.exists()


def test_20_w2_ban_cu_khong_tat_trong_60_giay_khong_dong_gi(mt, monkeypatch):
    cha = mt
    cu, moi = ban_gia(cha, "app", "0.11.5"), ban_gia(cha, "ZaloBot-0.11.6", "0.11.6")
    monkeypatch.setattr(doi_ban, "pid_song", lambda pid: True)
    t = [0.0]
    chay = ChayDoiBan()
    kq = doi_ban.chay_doi_ban(1, cu, moi, "len", chay=chay, cho=lambda s: t.__setitem__(0, t[0] + 20), gio=lambda: t[0])
    assert kq == 1 and chay.goi == [] and doi_ban.doc_trang_thai(cha)["lan_cuoi"]["ket_qua"] == "truot"


def test_20_w2_tham_so_sai_khong_chay_gi(mt):
    cha = mt
    cu = ban_gia(cha, "app", "1")
    chay = ChayDoiBan()
    assert doi_ban.chay_doi_ban(1, cu, tam() / "ngoai-cha", "len", chay=chay, cho=lambda s: None) == 1
    assert doi_ban.chay_doi_ban(1, cu, ban_gia(cha, "ZaloBot-x", "2"), "xoa", chay=chay, cho=lambda s: None) == 1 and chay.goi == []


def test_20_w2_chuyen_ban_tat_bot_chi_khi_tien_trinh_doi_ban_song(mt):
    class P:
        def __init__(self, ma):
            self.ma, self.pid = ma, 4242

        def poll(self):
            return self.ma

    tat = []
    app = SimpleNamespace(dung_bot=lambda: tat.append(1))
    doi_ban.time.sleep, goc = (lambda s: None), doi_ban.time.sleep
    try:
        doi_ban.chuyen_ban(app, "len", Path("m"), "1", sinh=lambda *a: P(None))
        assert tat == [1]
        with pytest.raises(LoiCapNhat, match="thoát ngay"):
            doi_ban.chuyen_ban(app, "len", Path("m"), "1", sinh=lambda *a: P(1))
        assert tat == [1]  # bot không bị tắt khi tiến trình đổi bản chết ngay
        with pytest.raises(LoiCapNhat, match="giữ nguyên"):
            doi_ban.chuyen_ban(app, "len", Path("m"), "1", sinh=lambda *a: (_ for _ in ()).throw(LoiCapNhat("không tách được, bot giữ nguyên")))
        assert tat == [1]
    finally:
        doi_ban.time.sleep = goc


# ---- W3: quay về bản trước ----

def test_20_w3_quay_ve_khong_co_truoc_thi_409():
    cha = cha_gia()
    goi = []
    cn = doi_ban.CapNhat(cha=cha, chuyen=lambda *a: goi.append(a))
    assert cn.quay_ve()[0] == 409 and goi == []
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "app", "truoc": "ZaloBot-mat", "lan_cuoi": None})  # có tên nhưng thư mục mất
    assert cn.quay_ve()[0] == 409 and goi == []


def test_20_w3_quay_ve_goi_chuyen_chieu_ve_voi_ban_truoc():
    cha = cha_gia()
    truoc = ban_gia(cha, "ZaloBot-0.10.9", "0.10.9")
    (truoc / "run.py").write_text('if argv[0] == "--doi-ban": ...\n')
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "app", "truoc": truoc.name, "lan_cuoi": None})
    goi = []
    cn = doi_ban.CapNhat(cha=cha, chuyen=lambda chieu, moi, ban: goi.append((chieu, moi, ban)))
    assert cn.quay_ve()[0] == 200
    cn.luong.join(10)
    assert goi == [("ve", truoc, "0.10.9")] and cn.xem()["loi"] == ""


def test_20_w3_quay_ve_bi_chan_khi_ban_truoc_khong_biet_doi_ban():
    cha = cha_gia()
    truoc = ban_gia(cha, "ZaloBot-0.10.3", "0.10.3")  # run.py không có --doi-ban
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "app", "truoc": truoc.name, "lan_cuoi": None})
    cn = doi_ban.CapNhat(cha=cha, chuyen=lambda *a: 1 / 0)
    ma, kq = cn.quay_ve()
    assert ma == 409 and "bằng tay" in kq["loi"]


def test_20_w3_quay_ve_dang_chay_thi_409_lan_hai():
    cha = cha_gia()
    truoc = ban_gia(cha, "ZaloBot-0.10.9", "0.10.9")
    (truoc / "run.py").write_text("--doi-ban\n")
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "app", "truoc": truoc.name, "lan_cuoi": None})
    cho = threading.Event()
    cn = doi_ban.CapNhat(cha=cha, chuyen=lambda *a: cho.wait(10))
    assert cn.quay_ve()[0] == 200 and cn.quay_ve()[0] == 409 and cn.cap_nhat()[0] == 409
    cho.set()
    cn.luong.join(10)


# ---- cập nhật LẠI lên đúng số bản đang là "bản trước": không được phá bản trước ----

def cha_co_truoc(ban_cu=BAN):
    cha = cha_gia()
    truoc = ban_gia(cha, "ZaloBot-" + ban_cu, ban_cu)
    (truoc / "ghi-dau.txt").write_text("bản trước thật")
    doi_ban.ghi_trang_thai(cha, {"hien_tai": "app", "truoc": truoc.name, "lan_cuoi": None})
    return cha, truoc


def test_20_w3_cap_nhat_lai_khong_dom_duoc_ban_truoc_thi_giu_nguyen_khong_tao_hong(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha, truoc = cha_co_truoc()

    def hong(*a, **k):
        raise LoiCapNhat("không dời được thư mục (đang bị chương trình khác giữ): PermissionError")

    monkeypatch.setattr(doi_ban, "_doi_cho_co_thu_lai", hong)
    with pytest.raises(LoiCapNhat, match="không dời được"):
        thu(cha, tt, ChayGia())
    assert (truoc / "ghi-dau.txt").read_text(encoding="utf-8") == "bản trước thật" and not list(cha.glob("ZaloBot-*-hong-*"))
    assert not list(cha.glob(".zalobot-*"))


def test_20_w3_cap_nhat_lai_that_bai_giua_chung_tra_ban_truoc_ve_cho_cu(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha, truoc = cha_co_truoc()
    with pytest.raises(LoiCapNhat, match="pip"):
        thu(cha, tt, ChayGia(pip=1))
    assert (truoc / "ghi-dau.txt").exists()  # bản trước còn đúng chỗ, đúng nội dung
    assert len(list(cha.glob("ZaloBot-*-hong-*"))) == 1 and not list(cha.glob(".zalobot-*"))


def test_20_w3_cap_nhat_lai_thanh_cong_thay_ban_trước_bang_ban_moi(monkeypatch):
    may, tt = moi_truong(monkeypatch)
    cha, truoc = cha_co_truoc()
    moi = thu(cha, tt, ChayGia())
    assert moi == truoc and not (moi / "ghi-dau.txt").exists() and (moi / ".venv").is_dir() and not list(cha.glob(".zalobot-*"))
