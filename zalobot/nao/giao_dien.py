"""Hợp đồng bộ não cắm được. Lõi (loi/) chỉ biết BoNao, không import bộ não cụ thể."""

from dataclasses import dataclass, field


@dataclass
class LoVao:
    khoi: str
    cwd: str
    quyen: tuple = ()  # bộ quyền lô: tập con của (tl, so, tc)
    thu_muc_chan: tuple = ()
    session: str = None
    model: str = ""
    mcp_config: str = ""
    he_thong: str = ""
    han_gio: int = 300
    ma_lo: str = ""
    fm: bool = False  # toàn quyền máy: bypassPermissions, có Bash và mạng (chỉ chat riêng admin; máy đã xét)
    truoc_giet: object = None  # gọi (không đối số) NGAY TRƯỚC khi dừng cây tiến trình (hết giờ...): lõi dùng để làm thẻ lô chết trước


@dataclass
class KetQua:
    loai: str = "loi"  # ok | timeout | dang_nhap | han_muc | mat_session | loi
    session: str = None
    ma_thoat: int = -1
    giay: float = 0.0
    tu_choi: list = field(default_factory=list)  # [{"cong_cu"}]: không chứa nội dung tin
    chu: str = ""  # câu trả lời của bộ não (chỉ từ stdout)
    loi: str = ""
    duration_ms: int = 0
    duration_api_ms: int = 0
    model_dung: str = None
    model_usage: dict = None  # modelUsage thô đã gọn: {khoá: {số}}


class BoNao:
    ten = ""
    kha_nang = frozenset()  # resume, mcp, chan_thu_muc, chan_mang, model

    def chay_lo(self, lo):
        raise NotImplementedError

    def kiem_dang_nhap(self):
        raise NotImplementedError

    def dung(self, cwd=None):
        """Dừng mọi lô đang chạy; cwd cho trước thì chỉ dừng lô chạy ở thư mục đó (tắt phiên một nhóm)."""
        raise NotImplementedError

    def mo_phien(self, lo, khi_thoat=None, cot=120, hang=32):
        """Mở phiên tương tác (PTY) của nhóm; trả đối tượng có doc/ghi/co/dong/song. Bộ não không hỗ trợ thì ném."""
        raise NotImplementedError
