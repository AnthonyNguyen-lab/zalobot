"""Kênh nội bộ giữa bot và công cụ MCP: mac = UNIX socket trong thư mục 700; Windows = named pipe tự tạo, không TCP.
Khung: 4 byte độ dài big-endian n (kiểm trước khi đọc thân, n <= 1 MB) rồi n byte JSON object có "the". Không dùng pickle."""

import hmac
import json
import os
import socket
import struct
import threading
import time

TOI_DA = 1 << 20
SAI_TOI_DA = 5
PIPE_ACCESS_DUPLEX, FILE_FLAG_FIRST_PIPE_INSTANCE = 0x3, 0x00080000
PIPE_TYPE_BYTE, PIPE_READMODE_BYTE, PIPE_WAIT, PIPE_REJECT_REMOTE_CLIENTS = 0x0, 0x0, 0x0, 0x8
SDDL_CHI_NGUOI_DUNG = "D:P(A;;GA;;;%s)"  # DACL: một mục cho SID hiện tại, không ai khác


def doc_khung(du, the):
    """du: byte nhận được của MỘT khung đầu kết nối. Trả (nhan, du_lieu|None)."""
    if len(du) < 4:
        return False, None
    n = struct.unpack(">I", du[:4])[0]
    if n > TOI_DA or len(du) != 4 + n:
        return False, None
    try:
        o = json.loads(du[4:].decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False, None
    if not isinstance(o, dict) or not isinstance(o.get("the"), str) or not hmac.compare_digest(o["the"].encode(), the.encode()):
        return False, None
    return True, {k: v for k, v in o.items() if k != "the"}


class Kenh:
    """Giữ đếm khung sai: sau SAI_TOI_DA lần sai, mọi khung sau bị từ chối (kể cả khung đúng)."""

    def __init__(self, the):
        self.the, self.sai, self.khoa = the, 0, False

    def nhan(self, du):
        if self.khoa:
            return False, None
        ok, dl = doc_khung(du, self.the)
        if not ok:
            self.sai += 1
            self.khoa = self.sai >= SAI_TOI_DA
        return ok, dl


def doc_het(conn, n):
    b = b""
    while len(b) < n:
        c = conn.recv(n - len(b))
        if not c:
            break
        b += c
    return b


def doc_tu_socket(conn, the_kenh):
    """Đọc độ dài trước, từ chối > 1 MB trước khi cấp bộ nhớ cho thân."""
    dau = doc_het(conn, 4)
    if len(dau) < 4 or struct.unpack(">I", dau)[0] > TOI_DA:
        return False, None
    return the_kenh.nhan(dau + doc_het(conn, struct.unpack(">I", dau)[0]))


def tao_may_chu_mac(thu_muc, ten="kenh.sock"):
    """UNIX socket: thư mục quyền 700 (nên là thư mục riêng của bot), socket 600."""
    os.makedirs(thu_muc, mode=0o700, exist_ok=True)
    os.chmod(thu_muc, 0o700)
    duong = os.path.join(thu_muc, ten)
    if os.path.exists(duong):
        os.unlink(duong)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(duong)
    os.chmod(duong, 0o600)
    s.listen(4)
    return s, duong


def tao_pipe_windows(api, sid, ten):
    """Tạo named pipe: DACL chỉ SID hiện tại, FIRST_PIPE_INSTANCE (có pipe trùng tên thì dừng), từ chối máy khác.
    api: kernel32 + advapi32 thật hoặc lớp giả. Trả handle."""
    sd = api.ConvertStringSecurityDescriptorToSecurityDescriptorW(SDDL_CHI_NGUOI_DUNG % sid)
    h = api.CreateNamedPipeW(
        "\\\\.\\pipe\\" + ten,
        PIPE_ACCESS_DUPLEX | FILE_FLAG_FIRST_PIPE_INSTANCE,
        PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
        1, TOI_DA, TOI_DA, 0, sd,
    )
    if h in (None, 0, -1):
        raise OSError("không tạo được pipe (đã có pipe trùng tên?), dừng")
    return h


class _Ong:
    """Bọc một HANDLE pipe thành đối tượng có recv(n) để dùng chung doc_tu_socket (cùng khung, cùng giới hạn 1 MB, cùng khoá sau 5 lần sai)."""

    def __init__(self, api, h):
        self.api, self.h = api, h

    def recv(self, n):
        return self.api.ReadFile(self.h, n)


class DungPipe(threading.Event):
    """set() thức luồng đang chờ ConnectNamedPipe bằng cách tự nối vào pipe một lần."""

    def __init__(self, duong):
        super().__init__()
        self.duong = duong

    def set(self):
        super().set()
        try:
            open(self.duong, "r+b", buffering=0).close()
        except OSError:
            pass


def phuc_vu_pipe(api, h, the, xu_ly, dung):
    """Vòng nhận cho Windows: một pipe, lần lượt từng kết nối (ponytail: nối tuần tự, một kết nối treo giữ chỗ; chỉ cùng người dùng nối được)."""
    kenh, ong = Kenh(the), _Ong(api, h)
    while not dung.is_set():
        if not api.ConnectNamedPipe(h):
            dung.wait(0.05)  # không quay vòng đốt CPU nếu handle hỏng
            continue
        if dung.is_set():
            break
        try:
            ok, dl = doc_tu_socket(ong, kenh)
            api.WriteFile(h, (json.dumps(xu_ly(dl) if ok else {"loi": "tu_choi"}) + "\n").encode())
        finally:
            api.DisconnectNamedPipe(h)
    api.CloseHandle(h)


def tao_may_chu_windows(api=None, ten=None):
    """Pipe tên ngẫu nhiên, DACL chỉ SID hiện tại. Trả (handle, đường pipe, api). Tên trùng thì OSError: bot dừng, không đổi tên."""
    import secrets

    from zalobot.nen import windows

    api = api or windows.kernel32()
    ten = ten or "zb-" + secrets.token_hex(8)
    return tao_pipe_windows(api, api.sid_hien_tai(), ten), "\\\\.\\pipe\\" + ten, api


def chay_nen_windows(api, h, duong, the, xu_ly):
    dung = DungPipe(duong)
    t = threading.Thread(target=phuc_vu_pipe, args=(api, h, the, xu_ly, dung), daemon=True)
    t.start()
    return dung, t


def phuc_vu(sock, the, xu_ly, dung):
    """Vòng nhận cho mac: mỗi kết nối một khung đầu rồi trả lời một dòng JSON. dung: threading.Event."""
    kenh = Kenh(the)
    sock.settimeout(0.5)
    while not dung.is_set():
        try:
            conn, _ = sock.accept()
        except (TimeoutError, OSError):
            continue
        with conn:
            conn.settimeout(5)
            try:
                ok, dl = doc_tu_socket(conn, kenh)
                conn.sendall((json.dumps(xu_ly(dl) if ok else {"loi": "tu_choi"}) + "\n").encode())
            except OSError:
                pass


def chay_nen(sock, the, xu_ly):
    dung = threading.Event()
    t = threading.Thread(target=phuc_vu, args=(sock, the, xu_ly, dung), daemon=True)
    t.start()
    return dung, t


def mo_pipe(duong, giay=30):
    """Mở đầu client của pipe. Pipe một kết nối một lúc: bận hay chưa sẵn sàng thì thử lại tới hết hạn.
    Đã đo trên Windows: ERROR_PIPE_BUSY (231) tới Python dạng OSError errno 22 (winerror có thể None), chưa sẵn sàng là errno 2."""
    han = time.monotonic() + giay
    while True:
        try:
            return open(duong, "r+b", buffering=0)
        except OSError as e:
            if (e.errno not in (2, 22) and getattr(e, "winerror", None) not in (2, 231)) or time.monotonic() > han:
                raise
            time.sleep(0.05)


def goi(duong, the, dl, giay=30):
    """Phía server MCP: gửi một khung tới bot, nhận một dòng JSON. mac = UNIX socket; Windows = named pipe mở như tệp."""
    khung = json.dumps({"the": the, **dl}).encode("utf-8")
    khung = struct.pack(">I", len(khung)) + khung
    if os.name == "nt":
        with mo_pipe(duong, giay) as f:
            f.write(khung)
            return f.readline()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(giay)
        s.connect(duong)
        s.sendall(khung)
        buf = b""
        while not buf.endswith(b"\n"):
            c = s.recv(65536)
            if not c:
                break
            buf += c
    return buf
