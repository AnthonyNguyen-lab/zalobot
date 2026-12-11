"""Claude giả cho test đường chạy thật (run.py --thu chay_bot): đọc khối từ stdin, chọn vai theo dấu trong chữ tin."""
import json
import os
import re
import signal
import sys
import time

sys.path.insert(0, os.environ["GIA_REPO"])
from zalobot.loi import mcp_may  # noqa: E402

argv = sys.argv[1:]
if "-p" not in argv and "--resume" in argv:  # phiên tương tác (PTY): ghi cờ, sống tới khi gõ "exit" hoặc bị tắt
    open(os.environ["GIA_GHI"], "a").write("phien:" + " ".join(a for a in argv if a.startswith("--") or a in ("S0", "dontAsk")) + "\n")
    print("PHIEN-SONG", flush=True)
    for dong in sys.stdin:
        print("nhan:" + dong.strip(), flush=True)
        if dong.strip() == "exit":
            sys.exit(0)
    sys.exit(0)
khoi = sys.stdin.read()
cfg = json.loads(open(argv[argv.index("--mcp-config") + 1]).read())["mcpServers"]["zalo"]["env"]


def goi(ten, tham):
    return mcp_may.xu_ly({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": ten, "arguments": tham}}, cfg)


def xong(chu="xong"):
    print(json.dumps({"type": "result", "result": chu, "session_id": "S"}))


def ghi(s):
    with open(os.environ["GIA_GHI"], "a") as f:
        f.write(s + "\n")


if "VAI-6" in khoi or "[Hẹn #" in khoi:  # đợt 6: ghi cờ quyền của lô (bypassPermissions, Bash, phiên) rồi làm việc hẹn
    dk = argv[argv.index("--permission-mode") + 1]
    ss = argv[argv.index("--resume") + 1] if "--resume" in argv else "moi"
    ghi("lo6:%s:%s:%s" % (dk, "Bash" in " ".join(argv) or "--tools" not in argv, ss))
    if "[Hẹn #" in khoi:
        goi("send", {"message": "NHAC " + re.search(r"\[Hẹn #h\d+ do admin đặt lúc \S+ \S+: ([^\]]*)\]", khoi).group(1)})
        xong()
        sys.exit(0)
    if "VAI-6B" in khoi:  # qt, ts, kb: ghi isError của từng lệnh
        for ten, tham in (("group_add_members", {"uids": ["11", "22"]}), ("group_remove_members", {"uids": ["22"]}),
                          ("change_group_name", {"name": "Nhom A ZB6"}), ("create_note", {"text": "Hop thu Hai 9h", "pin": True}),
                          ("pin_conversation_set", {"pin": True}), ("find_user", {"phone": "0912345678"}),
                          ("friend_send_request", {"uid": "33", "msg": "chao ban"}), ("group_add_members", {"uids": [str(i) for i in range(21)]})):
            r = goi(ten, tham)["result"]
            ghi("qt:%s:%s" % (ten, r["isError"]))
    if "VAI-6A" in khoi:
        r = goi("hen_tao", {"gio": "+2", "lap": "mot_lan", "noi_dung": "uong nuoc"})["result"]
        ghi("hen:%s:%s" % (r["isError"], r["content"][0]["text"][:120]))
        r = goi("hen_xem", {})["result"]
        ghi("hen:%s:%s" % (r["isError"], r["content"][0]["text"][:200]))
        r = goi("hen_xoa", {"id": "h999"})["result"]
        ghi("hen:%s:%s" % (r["isError"], r["content"][0]["text"][:80]))
    xong()
    sys.exit(0)
if "VAI-KHOI" in khoi:  # ghi nguyên khối tin nhận được (kiểm media_path và link voice trong lời nhắc)
    ghi("khoi:" + khoi.replace("\n", " | "))
if "VAI-DUONG" in khoi:  # đợt 10-6: mỗi DUONG=<đường> một lệnh send kèm chữ; ghi isError của từng lệnh
    for p in re.findall(r"DUONG=([^\s\]]+)", khoi):
        ghi("duong:%s:%s" % (goi("send", {"message": "kem tep", "files": [p]})["result"]["isError"], p.rsplit("/", 2)[-2]))
    xong()
    sys.exit(0)
if "VAI-TEP" in khoi:  # gửi chữ kèm tệp: tệp đầu tiên trong khối, hoặc /etc/hosts (ngoài vùng) khi có NGOAI
    m = re.search(r"tệp: ([^\s\]]+)", khoi)
    ghi("tep:" + json.dumps(goi("send", {"message": "gui lai", "files": ["/etc/hosts" if "NGOAI" in khoi or not m else m.group(1)]}))[:300])
    xong()
    sys.exit(0)
if "VAI-4" in khoi:  # đợt 4: gọi công cụ react/quote/undo/poll_*/hồ sơ; ghi mỗi kết quả (isError + chữ) vào GIA_GHI
    def hd(ten, tham):
        r = goi(ten, tham)["result"]
        ghi("hd:%s:%s:%s" % (ten, r["isError"], r["content"][0]["text"][:200].replace("\n", " ")))
        return r["content"][0]["text"]

    dau = re.search(r"msg (\S+?):", khoi).group(1)
    if "VAI-4A" in khoi:  # đường thuận: trích, thả tim, thu hồi tin vừa gửi, bình chọn xem khoá
        hd("react", {"msg_id": dau, "icon": "LIKE"})
        mid = re.search(r"msg_id=(\S+)", hd("send", {"message": "tra loi co trich", "quote_msg_id": dau})).group(1)
        hd("undo", {"msg_id": mid})
        pid = re.search(r"poll_id=(\S+)", hd("poll_create", {"question": "Hop luc may gio?", "options": ["9h", "14h", "16h"]})).group(1)
        hd("poll_get", {"poll_id": pid})
        hd("poll_lock", {"poll_id": pid})
    elif "VAI-4C" in khoi:  # msg_id của nhóm khác: mọi lệnh bị từ chối
        la = re.search(r"VAI-4C (\S+)", khoi).group(1)
        hd("react", {"msg_id": la})
        hd("send", {"message": "trich nhom khac", "quote_msg_id": la})
        hd("undo", {"msg_id": la})
        hd("poll_get", {"poll_id": "p1"})
    elif "VAI-4B" in khoi:  # thu hồi tin không phải của bot
        hd("undo", {"msg_id": dau})
        hd("undo", {"msg_id": "khong-co"})
    elif "VAI-4D" in khoi:  # quyền bc, hs
        hd("poll_create", {"question": "Q?", "options": ["a", "b"]})
        hd("group_members_info", {})
    xong()
    sys.exit(0)
if "VAI-NGU" in khoi:  # bỏ qua SIGTERM, gửi SAU khi bị huỷ: thẻ chết thì gửi bị từ chối
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(3.5)
    ghi("send:" + json.dumps(goi("send", {"message": "tra loi muon"}), ensure_ascii=False)[:160])
    time.sleep(8)
    ghi("song-cuoi")
if "VAI-JSON" in khoi:  # JSON đúng cú pháp nhưng sai kiểu trường / lồng quá sâu
    if "SAU" in khoi:
        print("[" * 200000)
    else:
        print(json.dumps({"type": "result", "result": "xong", "session_id": "S", "duration_ms": "abc", "permission_denials": 5}))
    sys.exit(0)
if "VAI-DN" in khoi:
    print(json.dumps({"type": "result", "result": "Not logged in", "is_error": True}))
    sys.exit(1)
if "VAI-CANH" in khoi:
    for i in range(4):
        sys.stderr.write("Warning: CANH-BAO-SETTINGS dong %d\n" % i)
    print("dong rac CANH-BAO-RAC truoc json")
if "VAI-GUI" in khoi or "VAI-CANH" in khoi:
    goi("send", {"message": "TRA LOI CO DINH"})
elif "VAI-MA" in khoi:
    ma = re.search(r"<tin_nhom ma=(\S+?)>", khoi).group(1)
    goi("send", {"message": "ma khoi la " + ma})
elif "VAI-CHO" in khoi:
    time.sleep(4)
    goi("send", {"message": "tra loi muon"})
xong()
