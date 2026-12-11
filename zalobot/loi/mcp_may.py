"""Server MCP stdio của ZaloBot (chạy bằng run.py mcp). Không tạo tiến trình con, không có thread_id/group trong schema; files chỉ ở send.
Mọi lệnh chuyển qua nen.kenh về bot; thẻ lô và thẻ kênh lấy từ biến môi trường do tệp mcp-config 600 đặt."""

import json
import os
import sys

from zalobot.nen import kenh as nk

TEN_SCHEMA = {
    "send": ("Gửi một tin vào nhóm của lô này. files = danh sách đường dẫn tuyệt đối của tệp nằm trong thư mục nhóm (tối đa 5): "
             "chữ (message) đi trước, mỗi tệp một tin; có tệp ngoài thư mục nhóm, hoặc trong luu-tru/, rieng/, nhan/, .lo-vao/, luat/, CLAUDE.md (không được gửi), thì cả lệnh bị từ chối, không gửi gì.", {"message": {"type": "string"}, "quote_msg_id": {"type": "string"},
                                                "files": {"type": "array", "items": {"type": "string"}, "maxItems": 5}}, []),
    "reply": ("Đóng lô: done = đã xử lý, skip = bỏ qua.",
              {"batch_id": {"type": "string"}, "action": {"type": "string", "enum": ["done", "skip"]}}, ["action"]),
    "messages": ("Đọc tin cũ của nhóm này; text = chỉ lấy tin có chứa chữ này.",
                 {"limit": {"type": "integer", "minimum": 1, "maximum": 50}, "truoc_msg_id": {"type": "string"},
                  "text": {"type": "string"}}, []),
    "group_members_info": ("Hồ sơ thành viên đã thấy trong nhóm này: id, displayName, zaloName, avatar.", {}, []),
    "react": ("Thả cảm xúc vào một tin của nhóm này (msg_id lấy từ khối tin). icon: HEART, LIKE, HAHA, WOW, CRY, ANGRY... hoặc ký hiệu Zalo "
              "(/-heart, /-strong, :o, :>); mặc định HEART.", {"msg_id": {"type": "string"}, "icon": {"type": "string"}}, ["msg_id"]),
    "undo": ("Thu hồi MỘT tin do chính bạn đã gửi trong nhóm này (msg_id lấy từ kết quả send). Không thu hồi được tin người khác.",
             {"msg_id": {"type": "string"}}, ["msg_id"]),
    "poll_create": ("Tạo bình chọn trong nhóm này (2 đến 10 lựa chọn). Trả poll_id.",
                    {"question": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 10}},
                    ["question", "options"]),
    "poll_get": ("Xem kết quả một bình chọn do bạn đã tạo trong nhóm này.", {"poll_id": {"type": "string"}}, ["poll_id"]),
    "poll_lock": ("Khoá một bình chọn do bạn đã tạo trong nhóm này (không ai bầu thêm).", {"poll_id": {"type": "string"}}, ["poll_id"]),
    "hen_tao": ("Đặt hẹn cho nhóm này (chỉ khi lô có tin admin). Tới giờ máy gọi lại nhóm để bạn nhắn nội dung. gio: 'HH:MM' (giờ máy), "
                "'YYYY-MM-DD HH:MM' hoặc '+N' (N phút nữa, chỉ mot_lan). lap: mot_lan, hang_ngay hoặc danh sách thứ T2..T7, CN. Trả id=h<số>.",
                {"gio": {"type": "string"}, "lap": {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
                 "noi_dung": {"type": "string"}}, ["gio", "lap", "noi_dung"]),
    "hen_xem": ("Xem các hẹn còn hiệu lực của nhóm này.", {}, []),
    "group_add_members": ("Thêm thành viên vào nhóm này (tối đa 20 uid mỗi lần; chỉ khi lô có tin admin).",
                          {"uids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 20}}, ["uids"]),
    "group_remove_members": ("Xoá thành viên khỏi nhóm này (tối đa 20 uid mỗi lần; chỉ khi lô có tin admin).",
                             {"uids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 20}}, ["uids"]),
    "change_group_name": ("Đổi tên nhóm này (chỉ khi lô có tin admin).", {"name": {"type": "string"}}, ["name"]),
    "create_note": ("Tạo ghi chú trong nhóm này, pin=true để ghim (chỉ khi lô có tin admin).",
                    {"text": {"type": "string"}, "pin": {"type": "boolean"}}, ["text"]),
    "edit_note": ("Sửa ghi chú của nhóm này theo topic_id (create_note trả topic_id); pin=true ghim, pin=false BỎ GHIM; title là nội dung "
                  "(chỉ khi lô có tin admin).", {"topic_id": {"type": "string"}, "title": {"type": "string"}, "pin": {"type": "boolean"}},
                  ["topic_id", "title", "pin"]),
    "note_list": ("Xem danh sách ghi chú của nhóm này: topic_id, title, da_ghim (true/false, null nếu Zalo không báo); dùng để lấy topic_id "
                  "trước khi edit_note (chỉ khi lô có tin admin).", {}, []),
    "pin_conversation_set": ("Ghim hoặc bỏ ghim hội thoại này (chỉ khi lô có tin admin).", {"pin": {"type": "boolean"}}, ["pin"]),
    "find_user": ("Tìm người dùng Zalo theo số điện thoại: trả id, displayName, avatar (chỉ khi lô có tin admin).",
                  {"phone": {"type": "string"}}, ["phone"]),
    "friend_send_request": ("Gửi lời mời kết bạn tới một uid, msg tối đa 150 ký tự (chỉ khi lô có tin admin). Không nhắn người đó trước.",
                            {"uid": {"type": "string"}, "msg": {"type": "string", "maxLength": 150}}, ["uid"]),
    "hen_xoa": ("Xoá một hẹn của nhóm này (chỉ khi lô có tin admin); id như h3.", {"id": {"type": "string"}}, ["id"]),
}


_S, _B = {"type": "string"}, {"type": "boolean"}
SCHEMA_CAU_HINH = {  # chỉ liệt kê trong lô có quyền cau_hinh; "noi" là nơi cần đổi, lấy từ cau_hinh_xem
    "cau_hinh_xem": ("Xem cấu hình bot: các nơi (nhóm, chat riêng) với nghe/phiên/quyền/model/vai/cách nói, model mặc định, danh sách tệp luật, "
                     "thay đổi gần đây. Cho duong để đọc nội dung một tệp luật.", {"duong": _S}, []),
    "nhom_dat": ("Đổi cấu hình MỘT nơi; chỉ gửi trường cần đổi. quyen là danh sách ĐẦY ĐỦ mới (tl, so, tc, bc, hs, nh, qt, ts, kb); "
                 "the = đường thẻ (cau_hinh_xem.luat.the), \"\" tự theo tên tệp, \"-\" không thẻ; không bật được fm.", {"noi": _S, "nghe": _B, "phien": {"type": "string", "enum": ["bat", "tat"]},
                                        "quyen": {"type": "array", "items": _S}, "model": _S, "vai": _S,
                                        "cach_noi": {"type": "string", "enum": ["moi_tin", "goi_ten"]},
                                        "the": _S}, ["noi"]),
    "luat_ghi": ("Ghi hoặc sửa MỘT tệp .md trong bộ luật (duong tương đối, vd the/rieng.md; noi_dung là toàn bộ tệp mới). "
                 "Máy soát; có lỗi thì giữ bản cũ.", {"duong": _S, "noi_dung": _S}, ["duong", "noi_dung"]),
    "the_tao": ("Tạo thẻ luật từ lời mô tả vai. Hoặc truyền noi: thẻ the/<noi>.md cho nơi chưa có thẻ; hoặc truyền duong "
                "(the/<thư mục con>/<tên>.md, chưa tồn tại) và gan (tuỳ chọn: nơi gắn luôn thẻ đó).", {"noi": _S, "vai": _S, "duong": _S, "gan": _S}, ["vai"]),
    "model_mac_dinh": ("Đổi model mặc định của bot.", {"model": _S}, ["model"]),
    "hoan_tac": ("Hoàn tác một thay đổi cấu hình theo số của nó.", {"id": _S}, ["id"]),
}


def cong_cu(env=None):
    ds = {**TEN_SCHEMA, **(SCHEMA_CAU_HINH if (env or {}).get("ZALOBOT_CAU_HINH") else {})}
    return [{"name": k, "description": m, "inputSchema": {"type": "object", "properties": p, "required": r, "additionalProperties": False}}
            for k, (m, p, r) in ds.items()]


def goi_bot(env, ten, tham_so):
    """Gửi một lệnh tới bot qua nen.kenh, nhận một dòng JSON trả lời."""
    buf = nk.goi(env["ZALOBOT_KENH"], env["ZALOBOT_KENH_THE"], {"lo": env["ZALOBOT_THE_LO"], "cong_cu": ten, "tham_so": tham_so})
    try:
        return json.loads(buf.decode("utf-8"))
    except ValueError:
        return {"ok": False, "loi": "kênh không trả lời hợp lệ"}


def xu_ly(m, env):
    """Một thông điệp JSON-RPC -> trả lời (dict) hoặc None với thông báo."""
    k, id_ = m.get("method"), m.get("id")
    if id_ is None:
        return None
    if k == "initialize":
        kq = {"protocolVersion": (m.get("params") or {}).get("protocolVersion") or "2024-11-05", "capabilities": {"tools": {}},
              "serverInfo": {"name": "zalo", "version": "12"}}
    elif k == "tools/list":
        kq = {"tools": cong_cu(env)}
    elif k == "tools/call":
        p = m.get("params") or {}
        ten = p.get("name")
        if ten not in TEN_SCHEMA and ten not in SCHEMA_CAU_HINH:
            kq = {"content": [{"type": "text", "text": "không có công cụ này"}], "isError": True}
        else:
            try:
                r = goi_bot(env, ten, p.get("arguments") or {})
            except OSError:
                r = {"ok": False, "loi": "không nối được bot"}
            chu = r.get("chu") if r.get("ok") else r.get("loi", "từ chối")
            kq = {"content": [{"type": "text", "text": str(chu)}], "isError": not r.get("ok")}
    else:
        return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": "không hỗ trợ"}}
    return {"jsonrpc": "2.0", "id": id_, "result": kq}


def chay(vao=sys.stdin, ra=sys.stdout, env=None):
    env = env or os.environ
    for dong in vao:
        try:
            m = json.loads(dong)
        except ValueError:
            continue
        r = xu_ly(m, env) if isinstance(m, dict) else None
        if r is not None:
            ra.write(json.dumps(r, ensure_ascii=False) + "\n")
            ra.flush()
    return 0
