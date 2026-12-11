"""Tệp STATUS: đếm và ghi chú ngắn, ghi nguyên tử quyền 600, có khoá. KHÔNG ghi khoá phiên, cookie, nội dung tin."""

import logging
import threading
import time
from collections import deque

from zalobot.nen import chung


def sach(x):
    """Bỏ ký tự xuống dòng/điều khiển (chống chèn dòng giả vào STATUS)."""
    return "".join(c if c.isprintable() else " " for c in str(x)).strip()


log = logging.getLogger(__name__)


class TrangThai:
    def __init__(self, duong, dong_ho=time.time):
        self.duong, self.dong_ho = duong, dong_ho
        self.gia_tri, self.ghi_chu = {}, deque(maxlen=20)
        self.khoa = threading.Lock()

    def dat(self, **kv):
        with self.khoa:
            self.gia_tri.update({sach(k): sach(v) for k, v in kv.items()})
            self._ghi()

    def lay(self, khoa, mac_dinh=""):
        return self.gia_tri.get(khoa, mac_dinh)

    def ghi_chu_moi(self, dong):
        """dong: chuỗi do mã sinh (không chứa nội dung tin hay tên người lạ)."""
        with self.khoa:
            self.ghi_chu.append(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.dong_ho())) + " " + sach(dong))
            self._ghi()

    def _ghi(self):
        than = "\n".join(f"{k}: {v}" for k, v in sorted(self.gia_tri.items())) + "\n\n" + "\n".join(self.ghi_chu) + "\n"
        try:
            chung.ghi_bi_mat(self.duong, than)
        except OSError as e:  # STATUS chỉ để người xem: ghi hỏng thì bỏ lượt này, lần dat/ghi_chu sau ghi lại đủ nội dung (gia_tri/ghi_chu nằm trong bộ nhớ)
            log.warning("ghi STATUS loi %s", type(e).__name__)
