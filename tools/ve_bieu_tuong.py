"""Vẽ hai biểu tượng vào bieu-tuong/ (.ico cho Windows, .icns cho mac). Chỉ thư viện chuẩn; chỉ chạy khi muốn vẽ lại:
    python3 tools/ve_bieu_tuong.py"""

import struct
import zlib
from pathlib import Path

XANH, TOI, TRANG, CAM, NHAT = (0, 104, 255), (31, 42, 68), (255, 255, 255), (255, 159, 28), (92, 200, 255)


def o_bo(x0, y0, x1, y1, r):
    def trong(x, y):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        dx, dy = max(x0 + r - x, 0, x - (x1 - r)), max(y0 + r - y, 0, y - (y1 - r))
        return dx * dx + dy * dy <= r * r

    return trong


def tron(cx, cy, r):
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= r * r


# Mỗi hình là các lớp (vùng, màu) trên ô vuông 0..1, lớp sau đè lớp trước.
HINH = {
    "zalobot": [(o_bo(.03, .03, .97, .97, .22), XANH),  # mặt robot
                (o_bo(.475, .15, .525, .34, .02), TRANG), (tron(.5, .17, .065), TRANG),
                (o_bo(.19, .31, .81, .80, .14), TRANG), (o_bo(.11, .46, .19, .64, .035), TRANG), (o_bo(.81, .46, .89, .64, .035), TRANG),
                (tron(.36, .50, .075), XANH), (tron(.64, .50, .075), XANH), (o_bo(.36, .65, .64, .72, .035), XANH)],
    "quan-ly": [(o_bo(.03, .03, .97, .97, .22), TOI),  # ba thanh trượt
                *[(o_bo(.17, y - .035, .83, y + .035, .035), TRANG) for y in (.29, .50, .71)],
                (tron(.66, .29, .105), CAM), (tron(.35, .50, .105), NHAT), (tron(.57, .71, .105), CAM)],
}


def png(lop, n, mau=4):
    """PNG RGBA cạnh n, khử răng cưa bằng mau x mau điểm mỗi ô."""
    dong = bytearray()
    for j in range(n):
        dong.append(0)  # bộ lọc "không"
        for i in range(n):
            tong, dem = [0, 0, 0], 0
            for b in range(mau):
                for a in range(mau):
                    x, y = (i + (a + .5) / mau) / n, (j + (b + .5) / mau) / n
                    for vung, c in reversed(lop):
                        if vung(x, y):
                            tong, dem = [t + v for t, v in zip(tong, c)], dem + 1
                            break
            dong += bytes([round(t / dem) for t in tong] + [round(255 * dem / mau ** 2)]) if dem else bytes(4)

    def khuc(ten, du_lieu):
        return struct.pack(">I", len(du_lieu)) + ten + du_lieu + struct.pack(">I", zlib.crc32(ten + du_lieu))

    return b"\x89PNG\r\n\x1a\n" + khuc(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + khuc(b"IDAT", zlib.compress(bytes(dong), 9)) + khuc(b"IEND", b"")


def ico(anh):
    """anh: {cạnh: PNG}. Windows Vista trở lên đọc PNG nằm trong .ico."""
    dau, than, vi_tri = struct.pack("<HHH", 0, 1, len(anh)), b"", 6 + 16 * len(anh)
    for n, p in sorted(anh.items()):
        dau += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(p), vi_tri + len(than))
        than += p
    return dau + than


def icns(anh):
    loai = (("icp4", 16), ("icp5", 32), ("ic11", 32), ("ic12", 64), ("ic07", 128), ("ic13", 256), ("ic08", 256), ("ic14", 512), ("ic09", 512))
    than = b"".join(ma.encode() + struct.pack(">I", 8 + len(anh[n])) + anh[n] for ma, n in loai)
    return b"icns" + struct.pack(">I", 8 + len(than)) + than


if __name__ == "__main__":
    ra = Path(__file__).resolve().parents[1] / "bieu-tuong"
    ra.mkdir(exist_ok=True)
    for ten, lop in HINH.items():
        anh = {n: png(lop, n, 4 if n <= 256 else 2) for n in (16, 32, 48, 64, 128, 256, 512)}
        (ra / f"{ten}.ico").write_bytes(ico({n: p for n, p in anh.items() if n <= 256}))
        (ra / f"{ten}.icns").write_bytes(icns(anh))
        print(ten, "xong")
