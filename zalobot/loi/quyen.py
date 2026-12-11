"""Quyền tick của thread -> bộ quyền lô. Có tl, so, tc, bc, hs, nh (hẹn), qt (quản trị nhóm), ts (tìm số), kb (kết bạn), fm (toàn quyền máy, máy còn xét lại lúc chạy)."""

CO = ("tl", "so", "tc", "bc", "hs", "nh", "qt", "ts", "kb", "fm")
MA_16 = ("tl", "rx", "na", "ga", "so", "tc", "th", "nh", "of", "sr", "fm", "bc", "hs", "qt", "ts", "kb")


def bo_quyen_lo(tick):
    """Trả (quyen, bo): quyen theo thứ tự trong CO; bo = {chuỗi gốc: chua_co | khong_hop_le}."""
    ds = [t for t in tick if isinstance(t, str)]
    bo = {t: ("chua_co" if t in MA_16 else "khong_hop_le") for t in dict.fromkeys(ds) if t not in CO}
    return [m for m in CO if m in ds], bo
