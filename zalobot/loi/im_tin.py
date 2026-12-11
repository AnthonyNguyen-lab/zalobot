"""Cảnh báo im tin vào: kết nối sống, phiên đăng nhập mà thread đang nghe im quá ngưỡng.
Chỉ cảnh báo, KHÔNG BAO GIỜ khởi động lại Chrome."""


def thread_im(t, gio, ket_noi, phien, tin_cuoi, nguong_ngay, nguong_dem):
    """Hàm DUNG CHUNG cho bot thật (DieuHanh.kiem_im_tin) và ca im_tin: thread nào đang im quá ngưỡng (ngày 7-22 giờ, đêm), chỉ khi
    kết nối sống và đã đăng nhập (im tin tách khỏi lỗi kết nối). tin_cuoi: {thread: giây epoch của tin cuối}."""
    if ket_noi != "song" or phien != "dang_nhap":
        return []
    nguong = nguong_ngay if 7 <= gio < 22 else nguong_dem
    return [th for th, c in tin_cuoi.items() if t - c > nguong]


def chay_ca(v):
    cuoi, da_bao, ra = dict(v.get("tin_cuoi", {})), set(), []
    for e in sorted(v["su_kien"], key=lambda x: x["t"]):
        if e["loai"] == "tin":
            cuoi[e["thread"]] = e["t"]
            da_bao.discard(e["thread"])
        else:
            im = thread_im(e["t"], e["gio"], e["ket_noi"], e["phien"], {th: cuoi[th] for th in v["thread"] if th in cuoi},
                           v["nguong_ngay"], v["nguong_dem"])
            for th in v["thread"]:
                if th in im and th not in da_bao:
                    ra.append([e["t"], th])
                    da_bao.add(th)
    return {"canh_bao": ra}
