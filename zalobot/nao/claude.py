"""Bộ não Claude: mỗi lô một lần `claude -p`, tắt cả cây sau lô. stderr chỉ để phân loại lỗi, không bao giờ đi ra ngoài."""

import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path, PurePath
from types import SimpleNamespace

from zalobot.nao.giao_dien import BoNao, KetQua, LoVao
from zalobot.nen import chung

DOC = {"tl": ("tai-lieu/", "media/"), "so": ("so/", "ghi-chu/", "gui-ra/", "viec-do.md")}
GHI = ("so/", "ghi-chu/", "gui-ra/", "viec-do.md")
LUON_CHAN = ("luu-tru/", "rieng/", "nhan/")
NGUONG_KHOI = 4000
CONG_CU = {"tl": ("send", "react", "undo"), "tc": ("messages",), "bc": ("poll_create", "poll_get", "poll_lock"), "hs": ("group_members_info",), "nh": ("hen_tao", "hen_xem", "hen_xoa"),
           "qt": ("group_add_members", "group_remove_members", "change_group_name", "create_note", "edit_note", "note_list", "pin_conversation_set"),
           "ts": ("find_user",), "kb": ("friend_send_request",),
           "cau_hinh": ("cau_hinh_xem", "nhom_dat", "luat_ghi", "the_tao", "model_mac_dinh", "hoan_tac")}
LOI_DANG_NHAP = ("not logged in", "please run /login", "invalid api key", "oauth token has expired")
LOI_HAN_MUC = ("usage limit", "limit reached", "hết hạn mức", "credit balance is too low")


def _mau(g):
    return g if g.endswith(".md") else g + "**"


def lenh(env=None):
    return (env or os.environ).get("ZALOBOT_CLAUDE") or chung.lenh_claude() or "claude"


def chon_model_dung(mu, dat):
    """Khoá modelUsage ứng với model của lô: phiên --resume cộng dồn nên khoá đầu có thể là model cũ.
    Ưu tiên khoá chứa tên model đã đặt (--model ăn thật), không có thì khoá nhiều output token nhất."""
    if not isinstance(mu, dict) or not mu:
        return None
    ra = lambda k: (mu[k].get("outputTokens") or 0) if isinstance(mu[k], dict) else 0
    khop = [k for k in mu if dat and str(dat).lower() in str(k).lower()]
    return max(khop or mu, key=ra)


def gon_model_usage(mu):
    """Bản thô để chấm: chỉ tên khoá + các số (token, chi phí), không chuỗi nào khác."""
    if not isinstance(mu, dict):
        return None
    return {str(k)[:60]: {a: b for a, b in v.items() if isinstance(b, (int, float)) and not isinstance(b, bool)}
            for k, v in mu.items() if isinstance(v, dict)}


def lenh_claude(quyen, session, model, cwd, mcp_config, he_thong, lo_vao=None, moi=None, env=None, tuong_tac=False, fm=False):
    """Dựng argv. Truyền đủ mọi cờ ở MỖI lô (resume không khôi phục cờ quyền).
    tuong_tac: phiên mở trên web, cùng cờ quyền, bỏ -p và --output-format."""
    quyen = set(quyen)
    doc = [g for m in ("tl", "so") if m in quyen for g in DOC[m]]
    cam = [g for g in sum(DOC.values(), ()) + LUON_CHAN if g not in doc]
    ghi = [g for g in GHI if "so" in quyen]
    tools = "Read,Glob,Grep" + (",Write,Edit" if "so" in quyen else "")
    a = [lenh(env)] + ([] if tuong_tac else ["-p", "--output-format", "json"])
    a += ["--resume", session] if session else ["--session-id", moi or str(uuid.uuid4())]
    a += ["--model", model, "--system-prompt-file", he_thong, "--system-prompt-snapshot", "off", "--setting-sources", ""]
    a += ["--strict-mcp-config", "--mcp-config", mcp_config, "--disable-slash-commands", "--no-chrome"]
    a += ["--permission-mode", "bypassPermissions"] if fm else ["--permission-mode", "dontAsk", "--restricted", "--tools", tools]
    if cam and not fm:
        a += ["--disallowedTools"] + [f"{t}(./{_mau(g)})" for g in cam for t in ("Read", "Grep", "Edit")]  # claude chỉ khớp deny theo Read/Edit cho đường dẫn (Read phủ cả Glob/Grep, Edit phủ cả Write): thêm Glob/Write chỉ sinh dòng "Deny rule never matches"
    cho = [f"{t}(./{_mau(g)})" for g in doc for t in ("Read", "Glob", "Grep")] + [f"Edit(./{_mau(g)})" for g in ghi]
    cho += [f"mcp__zalo__{c}" for m in ("tl", "tc", "bc", "hs", "nh", "qt", "ts", "kb", "cau_hinh") if m in quyen for c in CONG_CU[m]] + ["mcp__zalo__reply"]
    if os.path.isdir(os.path.join(cwd, "luat")):  # bài luật máy chép cho nơi này: chỉ đọc, không phụ thuộc quyền đã tick
        cho += [f"{t}(./luat/**)" for t in ("Read", "Glob", "Grep")]
    if lo_vao:
        cho.append(f"Read(./{lo_vao})")
    return a + ["--allowedTools"] + cho


def ghi_tin_cay(cwd, env=None):
    """Ghi hasTrustDialogAccepted cho thư mục nhóm vào ~/.claude.json (như AGS) để phiên không hiện hộp tin cậy. HOME lấy từ env."""
    f = Path((env or os.environ).get("HOME") or Path.home()) / ".claude.json"
    d = {}
    if f.exists():
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False  # tệp cấu hình claude hỏng: không đè
        if not isinstance(d, dict):
            return False
    pj = d.setdefault("projects", {})
    # Windows: claude tra khoá dạng gạch xuôi (ổ đĩa và gạch chéo xuôi) nên ghi cả dạng gạch ngược lẫn gạch xuôi (15-C, bằng chứng máy Windows đo thật 15-0)
    thuc = os.path.realpath(cwd)
    for k in {str(cwd), thuc, PurePath(cwd).as_posix(), PurePath(thuc).as_posix()}:
        x = pj.get(k)
        pj[k] = {**(x if isinstance(x, dict) else {}), "hasTrustDialogAccepted": True}
    chung.ghi_bi_mat(f, json.dumps(d, ensure_ascii=False, indent=2))
    return True


def _so(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def _d_ket_qua(stdout):
    ds = [x.strip() for x in str(stdout).splitlines() if x.strip()]
    for x in reversed(ds):
        try:
            o = json.loads(x)
        except (ValueError, RecursionError):  # JSON lồng quá sâu cũng không được làm sập lô
            continue
        if isinstance(o, dict) and o.get("type") == "result":
            return o
    try:
        o = json.loads(str(stdout))
    except (ValueError, RecursionError):
        return None
    return o if isinstance(o, dict) and o.get("type") == "result" else None


def doc_ket_qua_nao(stdout, stderr, ma_thoat, het_gio):
    """Trả (loai, session, chu). Chỉ đọc kết quả từ stdout; stderr chỉ để phân loại lỗi."""
    if het_gio:
        return "timeout", None, ""
    d = _d_ket_qua(stdout)
    if ma_thoat == 0 and d is not None and d.get("is_error") is not True:
        s = d.get("session_id")
        r = d.get("result")
        return "ok", s if isinstance(s, str) and s else None, r if isinstance(r, str) else ""
    t = " ".join([str(d.get("result", "")) if d else "", str(stdout), str(stderr)]).lower()
    for loai, ds in (("dang_nhap", LOI_DANG_NHAP), ("han_muc", LOI_HAN_MUC), ("mat_session", ("no conversation found",))):
        if any(x in t for x in ds):
            return loai, None, ""
    return "loi", None, ""


def moi_truong(env=None):
    return {k: v for k, v in (env or os.environ).items() if not k.startswith("CLAUDE_CODE") and k != "CLAUDECODE"}


def doc_tien_trinh(pid):
    """(giờ bắt đầu, argv (list), cwd) của tiến trình; None nếu không còn hoặc không đọc được.
    macOS đọc thẳng libproc/sysctl (không gọi ps/lsof: hộp cát cấm chạy chúng); nơi khác dùng ps."""
    if sys.platform == "darwin":
        return _doc_mac(pid)
    try:
        r = subprocess.run(["ps", "-o", "lstart=,command=", "-p", str(pid)], capture_output=True, timeout=10, text=True)
        dong = r.stdout.split()
        cwd = os.path.realpath(f"/proc/{pid}/cwd") if os.path.exists(f"/proc/{pid}/cwd") else ""
        # ponytail: ps không giữ ranh giới đối số (đường dẫn có khoảng trắng bị tách); mac, đường chính, đọc argv thật
        return (" ".join(dong[:5]), dong[5:], cwd) if not r.returncode and len(dong) >= 6 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _doc_mac(pid):
    import ctypes

    try:
        lp = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        bsd = ctypes.create_string_buffer(256)
        if lp.proc_pidinfo(pid, 3, 0, bsd, 256) < 136:  # PROC_PIDTBSDINFO: pbi_start_tvsec ở offset 120
            return None
        bd = str(int.from_bytes(bsd.raw[120:128], "little"))
        vn = ctypes.create_string_buffer(2400)
        cwd = ""
        if lp.proc_pidinfo(pid, 9, 0, vn, 2400) >= 1176:  # PROC_PIDVNODEPATHINFO: đường cwd sau 152 byte vnode_info
            cwd = vn.raw[152:1176].split(b"\0")[0].decode("utf-8", "replace")
        libc = ctypes.CDLL(None, use_errno=True)
        mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
        n = ctypes.c_size_t(1 << 16)
        buf = ctypes.create_string_buffer(n.value)
        if libc.sysctl(mib, 3, buf, ctypes.byref(n), None, 0) != 0:
            return None
        raw = buf.raw[:n.value]
        argc = int.from_bytes(raw[:4], "little")
        phan = raw[4:].split(b"\0")
        phan = [x for x in phan[1:] if x != b""][:argc]  # bỏ đường exec, lấy argc đối số
        return bd, [x.decode("utf-8", "replace") for x in phan], cwd
    except (OSError, ValueError, AttributeError):
        return None


def la_lenh_cua_bot(argv):
    """argv là claude hoặc run.py mcp (server MCP của bot). Theo argv thật: đường dẫn có khoảng trắng vẫn đúng."""
    return any(os.path.basename(x) == "claude" for x in argv[:2]) or (any(os.path.basename(x) == "run.py" for x in argv) and "mcp" in argv)


class Claude(BoNao):
    ten = "claude"
    kha_nang = frozenset({"resume", "mcp", "chan_thu_muc", "model"})

    def __init__(self, env=None, so_ghi=None):
        self.env, self._cho, self._ds, self.so_ghi = env, threading.Lock(), [], so_ghi  # so_ghi: tệp bản ghi tiến trình đang chạy

    def _ghi(self, p, them):
        """Bản ghi (pid, giờ bắt đầu) các tiến trình claude đang chạy, để lần khởi động sau quét mồ côi."""
        if not self.so_ghi:
            return
        with self._cho:
            try:
                ds = json.loads(Path(self.so_ghi).read_text())
            except (OSError, ValueError):
                ds = []
            ds = [x for x in ds if x["pid"] != p.pid]
            tt = doc_tien_trinh(p.pid) if them else None
            if tt:
                ds.append({"pid": p.pid, "bd": tt[0]})
            chung.ghi_bi_mat(Path(self.so_ghi), json.dumps(ds))

    def don_mo_coi(self, thu_muc_nhom):
        """Lúc khởi động: dừng cây tiến trình còn sót từ lần chạy trước. Chỉ giết khi khớp CẢ BA: dòng lệnh là claude hoặc
        run.py mcp, cwd dưới thư mục nhóm, giờ bắt đầu khớp bản ghi. Trả danh sách pid đã dừng."""
        if not self.so_ghi:
            return []
        try:
            ds = json.loads(Path(self.so_ghi).read_text())
        except (OSError, ValueError):
            return []
        goc, da = os.path.realpath(thu_muc_nhom), []
        for x in ds:
            tt = doc_tien_trinh(x["pid"])
            if tt and tt[0] == x["bd"] and la_lenh_cua_bot(tt[1]) and os.path.realpath(tt[2]).startswith(goc + os.sep):
                try:
                    chung.giet_nhom(x["pid"])
                    da.append(x["pid"])
                except OSError:
                    pass
        chung.ghi_bi_mat(Path(self.so_ghi), "[]")
        return da

    def chay_lo(self, lo: LoVao):
        khoi, lo_vao, tep = lo.khoi, None, None
        if len(khoi) > NGUONG_KHOI:
            lo_vao = f".lo-vao/{lo.ma_lo}.md"
            tep = Path(lo.cwd) / lo_vao
            chung.ghi_bi_mat(tep, khoi)
            khoi = f"Đọc tệp ./{lo_vao} rồi xử lý đúng như nội dung trong đó."
        argv = lenh_claude(lo.quyen, lo.session, lo.model, lo.cwd, lo.mcp_config, lo.he_thong, lo_vao, env=self.env, fm=lo.fm)
        moi = argv[argv.index("--session-id") + 1] if "--session-id" in argv else None
        t0, het, p = time.time(), False, None
        try:
            p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=lo.cwd,
                                 env=moi_truong(self.env), start_new_session=True)
            chung.gan_cay(p)
            p.cwd_lo = os.path.realpath(lo.cwd)
            with self._cho:
                self._ds.append(p)
            self._ghi(p, True)
            try:
                out, err = p.communicate(khoi.encode("utf-8"), timeout=lo.han_gio)
            except subprocess.TimeoutExpired:
                het = True
                lo.truoc_giet and lo.truoc_giet()  # hợp đồng 2.1: thẻ lô chết TRƯỚC, rồi mới dừng cả cây
                chung.dung_cay(p)
                out, err = p.communicate()
            ma = p.returncode
        except OSError:
            return KetQua(loai="loi", loi="khong_chay_duoc", giay=time.time() - t0)
        finally:
            if p:
                lo.truoc_giet and p.poll() is None and lo.truoc_giet()
                chung.dung_cay(p)
                with self._cho:
                    self._ds = [x for x in self._ds if x is not p]
                self._ghi(p, False)
            if tep:
                tep.unlink(missing_ok=True)
        loai, s, chu = doc_ket_qua_nao(out.decode("utf-8", "replace"), err.decode("utf-8", "replace"), ma, het)
        d = _d_ket_qua(out.decode("utf-8", "replace")) or {}
        if loai == "ok" and not s:
            s = moi or lo.session
        pd = d.get("permission_denials")
        tc = [{"cong_cu": str(x.get("tool_name", ""))} for x in (pd if isinstance(pd, list) else []) if isinstance(x, dict)]
        mu = d.get("modelUsage") if isinstance(d.get("modelUsage"), dict) else None  # JSON sai kiểu từ bộ não: bỏ qua, không ném
        return KetQua(loai=loai, session=s, ma_thoat=ma, giay=time.time() - t0, tu_choi=tc, chu=chu, loi="" if loai == "ok" else loai,
                      duration_ms=_so(d.get("duration_ms")), duration_api_ms=_so(d.get("duration_api_ms")),
                      model_dung=chon_model_dung(mu, lo.model), model_usage=gon_model_usage(mu))

    def mo_phien(self, lo: LoVao, khi_thoat=None, cot=120, hang=32):
        """Mở claude tương tác của nhóm trong PTY: cùng cờ quyền với lô, --resume session nhóm, thư mục nhóm đã được tin cậy."""
        if chung.may() == "windows":  # ConPTY gốc qua pywinpty; mac/Linux: pty của stdlib
            from zalobot.nen import phien_conpty as phien_pty
        else:
            from zalobot.nen import phien_pty

        ghi_tin_cay(lo.cwd, self.env)
        argv = lenh_claude(lo.quyen, lo.session, lo.model, lo.cwd, lo.mcp_config, lo.he_thong, env=self.env, tuong_tac=True)
        env = {**moi_truong(self.env), "TERM": "xterm-256color"}
        def xong(pid):
            self._ghi(SimpleNamespace(pid=pid), False)
            khi_thoat and khi_thoat()

        ph = phien_pty.Phien(argv, lo.cwd, env, cot, hang, khi_thoat=xong)
        self._ghi(ph.p, True)
        return ph

    def kiem_dang_nhap(self):
        try:
            r = subprocess.run([lenh(self.env), "auth", "status"], capture_output=True, timeout=30, env=moi_truong(self.env))
            return json.loads(r.stdout.decode("utf-8", "replace")).get("loggedIn") is True
        except (OSError, ValueError, subprocess.SubprocessError):
            return False

    def dung(self, cwd=None):
        goc = os.path.realpath(cwd) if cwd else None
        with self._cho:
            ds = [p for p in self._ds if goc is None or getattr(p, "cwd_lo", None) == goc]
            self._ds = [p for p in self._ds if p not in ds]
        for p in ds:
            chung.dung_cay(p)
