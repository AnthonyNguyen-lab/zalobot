"""Phiên tương tác trên Windows: ConPTY gốc qua pywinpty (cùng giao diện với phien_pty.Phien của mac).
Bộ đệm phát lại 512 KB, nhiều người xem nối lại theo vị trí byte. Không lọc byte: phím gõ đi thẳng vào PTY."""

import subprocess
import threading

DEM = 512 * 1024


def _spawn_that(argv, cwd, env, cot, hang):
    from winpty import PtyProcess  # pywinpty (requirements.lock, marker win32)

    return PtyProcess.spawn(list(argv), cwd=str(cwd), env={k: str(v) for k, v in (env or {}).items()}, dimensions=(int(hang), int(cot)))


def dung_cay_pid(pid, chay=None):
    """Giết cả cây theo pid (taskkill /T /F). PtyProcess không lộ handle nên không gán Job Object được; cả bot đã nằm trong job của bot."""
    chay = chay or subprocess.run
    chay(["taskkill", "/F", "/T", "/PID", str(int(pid))], check=False, capture_output=True, timeout=15)


class Phien:
    def __init__(self, argv, cwd, env, cot=120, hang=32, khi_thoat=None, dem=DEM, spawn=None, giet=None):
        self.cho, self.buf, self.goc, self.dong_roi, self.khi_thoat, self.dem = threading.Condition(), bytearray(), 0, False, khi_thoat, dem
        self._giet = giet or dung_cay_pid
        self.p = (spawn or _spawn_that)(argv, cwd, env, cot, hang)
        self.pid = self.p.pid
        threading.Thread(target=self._doc, daemon=True).start()

    def co(self, cot, hang):
        try:
            self.p.setwinsize(int(hang), int(cot))
        except (OSError, ValueError, EOFError):
            pass

    def _doc(self):
        try:
            while True:
                try:
                    d = self.p.read(65536)
                except (EOFError, OSError):
                    break
                if not d:
                    if not self.p.isalive():
                        break
                    continue
                d = d.encode("utf-8", "replace") if isinstance(d, str) else bytes(d)
                with self.cho:
                    self.buf += d
                    if len(self.buf) > self.dem:
                        n = len(self.buf) - self.dem
                        del self.buf[:n]
                        self.goc += n
                    self.cho.notify_all()
        finally:
            try:
                self._giet(self.pid)  # còn tiến trình cháu giữ ConPTY thì dọn cả cây
            except (OSError, subprocess.SubprocessError):
                pass
            with self.cho:
                self.dong_roi = True
                self.cho.notify_all()
            self.khi_thoat and self.khi_thoat(self.pid)

    def song(self):
        return not self.dong_roi

    def doc(self, tu=0, giay=15):
        """(byte từ vị trí tu, vị trí cuối, đã đóng). Chờ tối đa giay nếu chưa có byte mới."""
        with self.cho:
            if not self.dong_roi and tu >= self.goc + len(self.buf):
                self.cho.wait(giay)
            tu = max(tu, self.goc)
            return bytes(self.buf[tu - self.goc:]), self.goc + len(self.buf), self.dong_roi

    def ghi(self, d):
        if self.dong_roi:
            return False
        try:
            self.p.write(bytes(d).decode("utf-8", "replace"))
            return True
        except (OSError, EOFError):
            return False

    def dong(self, cho=5):
        """Tắt cả cây; trả True khi ConPTY đã đóng trong vòng cho giây."""
        try:
            self._giet(self.pid)
        except (OSError, subprocess.SubprocessError):
            pass
        with self.cho:
            self.cho.wait_for(lambda: self.dong_roi, cho)
        return self.dong_roi
