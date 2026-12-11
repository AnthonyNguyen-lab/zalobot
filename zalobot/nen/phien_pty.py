"""Phiên tương tác: chạy một lệnh trong PTY (pty của stdlib), giữ bộ đệm phát lại 512 KB, nhiều người xem nối lại theo vị trí byte.
Chỉ mac/Linux (Windows chưa có). Không lọc byte: phím gõ đi thẳng vào PTY."""

import fcntl
import os
import pty
import select
import struct
import subprocess
import termios
import threading

from zalobot.nen import chung

DEM = 512 * 1024


class Phien:
    def __init__(self, argv, cwd, env, cot=120, hang=32, khi_thoat=None, dem=DEM):
        self.cho, self.buf, self.goc, self.dong_roi, self.khi_thoat, self.dem = threading.Condition(), bytearray(), 0, False, khi_thoat, dem
        chu, tho = pty.openpty()
        self.master = chu
        self.co(cot, hang)
        try:
            self.p = subprocess.Popen(argv, stdin=tho, stdout=tho, stderr=tho, cwd=cwd, env=env, start_new_session=True, close_fds=True)
        except OSError:
            os.close(chu)
            raise
        finally:
            os.close(tho)
        self.pid = self.p.pid
        threading.Thread(target=self._doc, daemon=True).start()

    def co(self, cot, hang):
        try:
            fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", int(hang), int(cot), 0, 0))
        except (OSError, ValueError, struct.error):
            pass

    def _doc(self):
        try:
            while True:
                r, _, _ = select.select([self.master], [], [], 0.3)
                if r:
                    try:
                        d = os.read(self.master, 65536)
                    except OSError:
                        break
                    if not d:
                        break
                    with self.cho:
                        self.buf += d
                        if len(self.buf) > self.dem:
                            n = len(self.buf) - self.dem
                            del self.buf[:n]
                            self.goc += n
                        self.cho.notify_all()
                elif self.p.poll() is not None:
                    break
        finally:
            try:
                chung.dung_cay(self.p)  # còn tiến trình cháu giữ PTY thì dọn cả cây
            except OSError:
                pass
            with self.cho:
                self.dong_roi = True
                self.cho.notify_all()
            try:
                os.close(self.master)
            except OSError:
                pass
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
            os.write(self.master, d)
            return True
        except OSError:
            return False

    def dong(self, cho=5):
        """Tắt cả cây; trả True khi PTY đã đóng trong vòng cho giây."""
        chung.dung_cay(self.p)
        with self.cho:
            self.cho.wait_for(lambda: self.dong_roi, cho)
        return self.dong_roi
