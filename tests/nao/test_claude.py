import json
import os
import stat
import sys

import pytest

from tests.helpers import tam
from zalobot.nao import claude
from zalobot.nao.giao_dien import LoVao

CHAN = ("luu-tru/**", "rieng/**", "nhan/**")


def argv(quyen, session=None, **k):
    return claude.lenh_claude(quyen, session, k.get("model", "haiku"), "/c", "/m.json", "/h.md", env={"ZALOBOT_CLAUDE": "/x/claude"})


def sau(a, co):
    i = a.index(co) + 1
    j = i
    while j < len(a) and not a[j].startswith("--"):
        j += 1
    return a[i:j]


def test_d2_lenh_claude_co_du_co_va_khong_co_co_cam():
    a = argv(["tl"])
    assert a[0] == "/x/claude" and sau(a, "--setting-sources") == [""] and "--restricted" in a
    assert "--strict-mcp-config" in a and "--no-chrome" in a and sau(a, "--permission-mode") == ["dontAsk"]
    for cam in ("--bare", "--dangerously-skip-permissions", "--safe-mode", "bypassPermissions"):
        assert cam not in a
    assert sau(a, "--tools") == ["Read,Glob,Grep"]


def test_d2_lenh_claude_resume_hay_session_id_moi():
    assert sau(argv(["tl"], "S1"), "--resume") == ["S1"] and "--session-id" not in argv(["tl"], "S1")
    a = argv(["tl"])
    assert "--resume" not in a and len(sau(a, "--session-id")[0]) == 36


def test_d2_lenh_claude_quyen_so_them_ghi_va_chi_so_moi_co_edit():
    a, b = argv(["tl"]), argv(["tl", "so"])
    assert "Write,Edit" in sau(b, "--tools")[0] and "Edit" not in sau(a, "--tools")[0]
    assert not [x for x in sau(a, "--allowedTools") if x.startswith("Edit(")]
    assert "Edit(./so/**)" in sau(b, "--allowedTools") and "Edit(./viec-do.md)" in sau(b, "--allowedTools")


def test_d2_lenh_claude_chan_doc_thu_muc_ngoai_quyen_5_mau_moi_thu_muc():
    a = sau(argv(["tl"]), "--disallowedTools")
    for g in ("so/**", "ghi-chu/**", "gui-ra/**", "viec-do.md") + CHAN:
        for t in ("Read", "Grep", "Edit"):
            assert f"{t}(./{g})" in a
    assert not [x for x in a if x.startswith(("Glob(", "Write("))]  # 15-9: hết dòng "Deny rule Glob/Write never matches"
    assert not [x for x in a if "tai-lieu" in x]
    assert "Read(./tai-lieu/**)" in sau(argv(["tl"]), "--allowedTools")  # 15-6: bot đọc được tai-lieu/ khi có quyền Trả lời
    b = sau(argv(["so"]), "--disallowedTools")
    assert any("tai-lieu" in x for x in b) and not any("(./so/" in x for x in b)


def test_d2_lenh_claude_cong_cu_mcp_theo_quyen():
    ct = lambda q: [x for x in sau(argv(q), "--allowedTools") if x.startswith("mcp__")]
    assert ct([]) == ["mcp__zalo__reply"]
    assert "mcp__zalo__send" in ct(["tl"]) and "mcp__zalo__messages" not in ct(["tl"])
    assert "mcp__zalo__messages" in ct(["tl", "tc"]) and "mcp__zalo__send" not in ct(["tc"])


@pytest.mark.parametrize("so,ma,het,loai,session", [
    ('{"type":"result","result":"ok","session_id":"S"}', 0, False, "ok", "S"),
    ('rac\n{"type":"result","result":"ok","session_id":"S2"}\n', 0, False, "ok", "S2"),
    ('{"type":"result","result":"ok"}', 0, False, "ok", None),
    ('{"type":"result","result":"x","is_error":true}', 1, False, "loi", None),
    ('{"type":"result" hong', 0, False, "loi", None),
    ('{"type":"result","result":"Not logged in","is_error":true}', 1, False, "dang_nhap", None),
    ('{"type":"result","result":"Usage limit reached","is_error":true}', 1, False, "han_muc", None),
    ('', 1, False, "loi", None),
    ('{"type":"result","result":"ok","session_id":"S"}', 0, True, "timeout", None),
])
def test_d2_14_doc_ket_qua_nao(so, ma, het, loai, session):
    kq = claude.doc_ket_qua_nao(so, "Warning settings.json x4", ma, het)
    assert kq[0] == loai and kq[1] == session


def test_d2_14_loai_mat_session_tu_stderr():
    assert claude.doc_ket_qua_nao("", "No conversation found with session ID", 1, False)[0] == "mat_session"


CLAUDE_GIA = '''import json, os, sys
out = os.environ["GIA_RA"]
open(out + ".argv", "w").write(json.dumps(sys.argv[1:]))
open(out + ".stdin", "w").write(sys.stdin.read())
open(out + ".cwd", "w").write(os.getcwd())
for i in range(4):
    sys.stderr.write("Warning: settings.json bad line %d\\n" % i)
print("dong rac truoc json")
print(json.dumps({{"type": "result", "result": "TRA LOI", "session_id": "SESS", "duration_ms": 7, "duration_api_ms": 5,
  "modelUsage": {{"claude-haiku-5-5": {{}}}}, "permission_denials": [{{"tool_name": "Bash", "tool_input": {{"command": "NOIDUNG"}}}}]}}))
sys.exit({ma})
'''


def tao_sh(d, ten, py_ma):
    """Tệp chạy giả: shebang không chịu dấu cách trong đường python, nên bọc bằng sh."""
    (d / (ten + ".py")).write_text(py_ma)
    p = d / ten
    p.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{d / (ten + ".py")}" "$@"\n')
    p.chmod(0o755)
    return p


def tao_gia(d, ma=0):
    return tao_sh(d, "claude-gia", CLAUDE_GIA.format(ma=ma))


def chay(khoi, ma=0, quyen=("tl",), han=20):
    d = tam()
    cwd = d / "nhom"
    cwd.mkdir()
    env = {**os.environ, "ZALOBOT_CLAUDE": str(tao_gia(d, ma)), "GIA_RA": str(d / "ra")}
    bo = claude.Claude(env=env)
    kq = bo.chay_lo(LoVao(khoi=khoi, cwd=str(cwd), quyen=quyen, model="haiku", mcp_config="/m", he_thong="/h", han_gio=han, ma_lo="LO1"))
    return kq, d, cwd


def test_d2_14_chay_nao_gia_stderr_khong_lot_vao_ket_qua():
    kq, d, _ = chay("xin chao")
    assert (kq.loai, kq.session, kq.chu) == ("ok", "SESS", "TRA LOI")
    assert "Warning" not in json.dumps(kq.__dict__) and "settings.json" not in json.dumps(kq.__dict__)
    assert kq.tu_choi == [{"cong_cu": "Bash"}] and "NOIDUNG" not in json.dumps(kq.__dict__)
    assert kq.model_dung == "claude-haiku-5-5" and kq.duration_ms == 7


def test_d2_khoi_qua_stdin_khong_trong_argv():
    kq, d, _ = chay("NOI DUNG KHOI TIN")
    assert (d / "ra.stdin").read_text() == "NOI DUNG KHOI TIN"
    assert "KHOI TIN" not in (d / "ra.argv").read_text()


def test_d2_khoi_dai_ghi_ra_tep_lo_vao_quyen_600_va_xoa_sau_luot(monkeypatch):
    khoi = "x" * 4001
    seen = {}
    goc = claude.chung.ghi_bi_mat

    def ghi(p, nd, *a, **k):
        r = goc(p, nd, *a, **k)
        seen["mode"] = stat.S_IMODE(os.stat(p).st_mode)
        seen["nd"] = open(p).read()
        return r

    monkeypatch.setattr(claude.chung, "ghi_bi_mat", ghi)
    kq, d, cwd = chay(khoi)
    assert seen["nd"] == khoi and seen["mode"] == 0o600
    assert not (cwd / ".lo-vao" / "LO1.md").exists()
    assert "x" * 50 not in (d / "ra.argv").read_text() and "x" * 50 not in (d / "ra.stdin").read_text()
    assert "Read(./.lo-vao/LO1.md)" in json.loads((d / "ra.argv").read_text())


def test_d2_chay_lo_ma_thoat_khac_0_la_loi_khong_lo_chu():
    kq, _, _ = chay("a", ma=1)
    assert kq.loai == "loi" and kq.chu == "" and kq.ma_thoat == 1


def test_d2_chay_lo_het_gio_la_timeout_va_dung_cay(tmp_path):
    d = tam()
    p = tao_sh(d, "cham", "import time\ntime.sleep(60)\n")
    bo = claude.Claude(env={**os.environ, "ZALOBOT_CLAUDE": str(p)})
    kq = bo.chay_lo(LoVao(khoi="a", cwd=str(d), quyen=("tl",), model="haiku", mcp_config="/m", he_thong="/h", han_gio=1, ma_lo="L"))
    assert kq.loai == "timeout" and kq.giay < 10 and not bo._ds


def test_d2_moi_truong_bo_bien_claude_code_giu_home():
    e = claude.moi_truong({"HOME": "/h", "CLAUDECODE": "1", "CLAUDE_CODE_X": "1", "PATH": "/p"})
    assert e == {"HOME": "/h", "PATH": "/p"}


def test_d2_model_dung_chon_khoa_theo_model_dat_khong_lay_khoa_dau():
    mu = {"claude-sonnet-5-5": {"outputTokens": 900}, "claude-haiku-5-5": {"outputTokens": 12, "costUSD": 0.1, "x": "chu"}}
    assert claude.chon_model_dung(mu, "haiku") == "claude-haiku-5-5"
    assert claude.chon_model_dung(mu, "opus") == "claude-sonnet-5-5"  # không khớp: nhiều output nhất
    assert claude.chon_model_dung({}, "haiku") is None and claude.chon_model_dung(None, "haiku") is None
    assert claude.gon_model_usage(mu)["claude-haiku-5-5"] == {"outputTokens": 12, "costUSD": 0.1}


@pytest.mark.parametrize("kieu", [{}, {"fm": True}, {"tuong_tac": True}])
def test_claude_md_o_thu_muc_nhom_khong_duoc_nap_o_moi_kieu_chay(kieu):
    """--setting-sources rỗng là thứ chặn claude tự đọc CLAUDE.md của cwd (đo thật: canary phần 5). fm không có --restricted."""
    a = claude.lenh_claude(["tl"], None, "haiku", "/c", "/m.json", "/h.md", env={"ZALOBOT_CLAUDE": "/x/claude"}, **kieu)
    assert sau(a, "--setting-sources") == [""] and "--add-dir" not in a
