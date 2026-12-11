from zalobot.loi import mcp

L = lambda i=1, th="A", q=("tl", "tc"), the="a" * 32, he=0, bat=0: {
    "id": i, "thread": th, "quyen": list(q), "the": the, "the_he": he, "bat": bat}


def goi(t, cc, ts=None, the="a" * 32):
    return {"t": t, "loai": "goi", "the": the, "cong_cu": cc, "tham_so": ts or {}}


def ca(su_kien, lo=None, tin=None, **k):
    return mcp.chay_ca(dict({"the_he": 0, "lo": lo or [L()],
                              "tin": tin or [{"thread": "A", "msg_id": "m1"}], "su_kien": su_kien}, **k))["ket_qua"]


def send(t, m="chao", **k):
    return goi(t, "send", dict({"message": m}, **k))


def test_d2_mcp_the_sai_cong_cu_la_quyen_va_khoa_cam():
    r = ca([goi(1, "send", {"message": "x"}, the="b" * 32), goi(2, "xoa"), goi(3, "messages", {}),
         goi(4, "send", {"message": "x", "Thread_ID": "B"}),
            goi(5, "send", {"message": "x", "la": 1})])
    assert r == ["the_sai", "khong_co_cong_cu", "ok", "tham_so_cam", "ok"]
    assert ca([goi(1, "messages")], lo=[L(q=("tl",))]) == ["ngoai_quyen"] and ca([send(1)], lo=[L(q=("tc",))]) == ["ngoai_quyen"]


def test_d2_08_gui_sau_dung_sau_dong_lo_sau_reply_bi_tu_choi():
    assert ca([{"t": 1, "loai": "dung"}, send(2)]) == ["the_chet"]
    assert ca([{"t": 1, "loai": "dong_lo", "lo": 1}, send(2)]) == ["the_chet"]
    assert ca([goi(1, "reply", {"action": "done"}), send(2)]) == ["ok", "lo_dong"]
    assert ca([goi(1, "reply", {"action": "x"}), goi(2, "reply", {"action": "skip", "batch_id": "9"})]) == ["tham_so_sai", "lo_khac"]
    assert ca([goi(1, "reply", {"action": "skip", "batch_id": 1})]) == ["ok"]


def test_d2_mcp_5_the_sai_khoa_kenh_120_giay():
    sk = [goi(t, "send", {"message": "x"}, the="z" * 32) for t in (1, 2, 3, 4, 5)] + [send(50), send(124, "a"), send(125, "b")]
    assert ca(sk) == ["the_sai"] * 5 + ["khoa_kenh", "khoa_kenh", "ok"]
    sk = [goi(t, "send", {"message": "x"}, the="z" * 32) for t in (0, 10, 20, 30, 59)] + [send(81)]
    assert ca(sk) == ["the_sai"] * 5 + ["khoa_kenh"]
    sk = [goi(t, "send", {"message": "x"}, the="z" * 32) for t in (0, 20, 40, 60, 100)] + [send(101)]
    assert ca(sk)[-1] == "ok"


def test_d2_12_rate_21_lenh_va_6_lenh_moi_lo():
    sk = [send(i, m="tin %d" % i) for i in range(21)]
    assert ca(sk, lo=[L()])[:5] == ["ok"] * 5 and ca(sk)[5] == "qua_lo"
    lo = [L(i=i, th="T%d" % i, the=("%032d" % i)) for i in range(1, 8)]
    sk = [goi(i * 2.0, "send", {"message": "m%d%d" % (i, j)}, the=("%032d" % i)) for i in range(1, 5) for j in range(5)]
    sk.append(send(41, m="thu 21"))
    r = ca(sk, lo=lo + [L()])
    assert r[:20] == ["ok"] * 20 and r[20] == "rate"
    assert ca(sk, lo=lo + [L()], rate_send=0)[20] == "ok"


def test_d2_mcp_trung_60_giay_chuan_hoa_nfc_va_khoang_trang():
    r = ca([send(1, "Xin  Chào"), send(30, " xin chào "), send(61, "XIN CHÀO")])
    assert r == ["ok", "trung", "ok"]


def test_d2_t1_t5_tin_tay_chan_send_cua_lo_dang_chay_nhung_khong_lo_sau():
    assert ca([{"t": 5, "loai": "tin_tay", "thread": "A"}, send(16)], lo=[L(bat=10)]) == ["ok"]
    assert ca([{"t": 15, "loai": "tin_tay", "thread": "A"}, send(16)], lo=[L(bat=10)]) == ["tin_tay"]
    assert ca([{"t": 15, "loai": "tin_tay", "thread": "B"}, send(16)], lo=[L(bat=10)]) == ["ok"]


def test_d2_mcp_rong_quote_va_limit():
    r = ca([send(1, "  "), goi(2, "send", {"message": 5}), send(3, "a", quote_msg_id="m1"), send(4, "b", quote_msg_id="zz"),
            goi(5, "messages", {"limit": 51}), goi(6, "messages", {"limit": 50}),
            goi(7, "messages", {"limit": True}), goi(8, "group_members_info")])
    assert r == ["rong", "rong", "ok", "msg_khac_thread", "tham_so_sai", "ok", "tham_so_sai", "ngoai_quyen"]  # hồ sơ cần tick hs
