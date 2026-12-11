import threading
from pathlib import Path
from types import SimpleNamespace

from zalobot.loi import media
from zalobot.loi.db import DB
from zalobot.loi.dieu_hanh import DieuHanh


def test_hop_le_https_moi_ten_mien_con_http_bi_chan():
    assert media.hop_le("https://fg40.dlfl.vn/a.pdf")
    assert not media.hop_le("http://fg40.dlfl.vn/a.pdf")
    assert not media.hop_le("file:///etc/hosts")


def test_tai_bi_tu_choi_van_ghi_nhat_ky(tmp_path):
    db = DB(str(tmp_path / "t.db"))
    d = SimpleNamespace(
        lay_tep=lambda link, f: media.lay_that(link, f),
        may=SimpleNamespace(cwd=lambda t: Path(tmp_path)),
        db=db,
        dong_ho=lambda: 0, dang_tai={})
    ev = threading.Event()
    DieuHanh.tai_tep(d, {"msg_id": "m1", "thread": "t", "lien_ket": "http://x.vn/a.pdf", "kieu_tep": "tep"}, ev)
    assert [r[0] for r in db.cac_hang("SELECT loai FROM su_kien")] == ["tai_tep_loi"] and ev.is_set()
