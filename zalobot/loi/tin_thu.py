"""Tin thử máy (đợt 17, 17-0): bơm một tin vào bot đang chạy như tin thật của nơi đó.

Vì sao: đo thật không được phụ thuộc admin gửi tin Zalo. Tin do máy bơm cục bộ, đi đúng đường
Vong.luu -> truoc_luu/sau_luu -> gom -> lô, nên cùng luật, cùng thư mục nhóm, cùng phiên --resume
như tin thật. Không chạm tab Zalo.

Chặn quyền: uid `thu-may` KHÔNG BAO GIỜ khớp admin (máy so uid, không so chữ) nên lô thử không có
cau_hinh, không fm, không đổi admin — kể cả khi bơm vào chat riêng của admin.

Gửi ra Zalo: mặc định KHÔNG. send/react/gửi tệp của lô có tin thử ghi bảng gui trạng thái `chan_thu`
để đo, không tới kênh. `--gui` mới gửi thật.

Phạm vi: chỉ tin_thu.py + run.py + mcp.py + he_thong.py; không đụng zalo/, loi/kenh.py, nen/.
"""

import time

UID = "thu-may"
TEN = "Tin thử (máy)"
NGUON = "thu"
TIEN_TO = "thu-"  # tin thử thứ n có msg_id thu-<n>


def msg_id(so):
    """msg_id của tin thử thứ `so` (số nguyên dương)."""
    return f"{TIEN_TO}{int(so)}"


def la_tin_thu(t):
    """Tin (dict bảng tin, hoặc uid) có phải của tin thử máy không."""
    if isinstance(t, dict):
        return str(t.get("uid") or "") == UID
    return str(t or "") == UID


def mk_tin(thread, chu, loai="nhom", so=1, gio=None):
    """Dựng dict tin đúng khuôn Vong.luu cần cho một tin thử. `gio` là mili giây như tin thật."""
    return {
        "msg_id": msg_id(so),
        "thread": str(thread),
        "uid": UID,
        "ten": TEN,
        "chu": str(chu),
        "gio": int(gio if gio is not None else time.time() * 1000),
        "loai": loai,
        "nguon": NGUON,
    }


def so_tiep(db):
    """Số thứ tự kế tiếp cho tin thử: đếm tin thử đã có trong bảng tin + 1 (không đụng số của tin thật)."""
    return int(db.hang("SELECT COUNT(*) FROM tin WHERE uid=?", (UID,))[0] or 0) + 1


# ---- Trạng thái sổ gửi khi bị chặn ------------------------------------------------
CHAN = "chan_thu"  # trạng thái ở sổ gửi thay cho 'da_gui': đã bị chặn, không tới kênh
