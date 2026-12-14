"""Đợt 20 W4: đo thật trên Windows nút Tắt bot (POST /api/tat-bot). Bot THỬ riêng (dữ liệu riêng, cổng riêng, lối tắt riêng); không đụng bot thật.
Chạy: python tools/do_tat_bot.py <thư mục đo mới> [cổng]. Không đăng nhập Zalo, không quét QR; Chrome của bot thử dùng hồ sơ riêng trong thư mục đo."""

import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from do_doi_ban import KET, Web, cay_tien_trinh, cho, chay, dat, dung_cay_nguon, ghi, muc_tieu_lnk  # noqa: E402


def cong_mo(cong):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", cong)) == 0
    finally:
        s.close()


def main(goc_do, cong=8796):
    goc_do = Path(goc_do).resolve()
    if goc_do.exists():
        sys.exit("thư mục đo đã có: " + str(goc_do))
    cha, du_lieu, loi_tat = goc_do / "cha", goc_do / "du-lieu", goc_do / "loi-tat"
    cha.mkdir(parents=True)
    env = {**os.environ, "ZALOBOT_DU_LIEU": str(du_lieu), "ZALOBOT_CONG": str(cong), "ZALOBOT_THU_MUC_LOI_TAT": str(loi_tat), "PYTHONUTF8": "1"}
    ghi("== THIẾT LẬP: cha=%s dữ liệu=%s cổng=%d" % (cha, du_lieu, cong))
    app = cha / "app"
    dung_cay_nguon(app, "0.10.9")
    py = app / ".venv/Scripts/python.exe"
    for x, a in (("venv", ["py", "-3.13", "-m", "venv", str(app / ".venv")]), ("pip", [str(py), "-m", "pip", "install", "-q", "-r", "requirements.lock"])):
        ma, ra = chay(a, env, cwd=str(app))
        dat("dựng bản thử: " + x, ma == 0, ra[-150:] if ma else "")
    chay([py, app / "run.py", "--tao-du-lieu"], env)
    chay([py, app / "run.py", "--tao-loi-tat"], env)
    lnk = muc_tieu_lnk(loi_tat)
    ghi("lối tắt:", lnk)
    bat_zalo = next(x.split(" -> ")[1] for x in lnk if x.startswith("ZaloBot.lnk"))
    ma, ra = chay([py, app / "run.py", "--bat-nen"], env, timeout=240)
    dat("bật bot thử", ma == 0 and cho(lambda: cong_mo(cong), 60, 1), ra[-120:])
    web = Web(cong)
    ma, ra = chay([py, app / "run.py", "--web-link"], env)
    web.vao(re.search(r"http://127\.0\.0\.1:\d+/\?t=\S+", ra).group(0))

    # bấm biểu tượng ZaloBot: bật Chrome của bot thử (hồ sơ riêng)
    r = subprocess.run(["cmd", "/c", bat_zalo], env=env, capture_output=True, text=True, timeout=120)
    ghi("bấm biểu tượng ZaloBot (trước khi tắt): mã", r.returncode)
    cho(lambda: any("chrome" in x.lower() for x in cay_tien_trinh(goc_do)), 40, 1)
    time.sleep(5)
    truoc = cay_tien_trinh(goc_do)
    ghi("TIẾN TRÌNH TRƯỚC khi bấm Tắt (%d):\n  %s" % (len(truoc), "\n  ".join(truoc)))
    dat("trước khi tắt có python của bot", any("python" in x.lower() and "run.py" in x for x in truoc))
    ghi("Chrome của bot có mặt:", any("chrome" in x.lower() for x in truoc))

    # ---- bấm Tắt ----
    import urllib.request
    try:
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/tat-bot" % cong, method="POST", data=b"{}",
                                                      headers={"Origin": "http://127.0.0.1:%d" % cong, "Content-Type": "application/json"}), timeout=10)
        ma_k = 200
    except urllib.error.HTTPError as e:
        ma_k = e.code
    dat("không cookie thì bị từ chối (401/403)", ma_k in (401, 403), "mã %s" % ma_k)
    dat("sau lần bị từ chối bot vẫn chạy", cong_mo(cong))
    t0 = time.time()
    s, j = web.goi("/api/tat-bot", "POST")
    dat("POST /api/tat-bot có cookie trả 200 {ok:true}", s == 200 and j.get("ok") is True, "mã %s %s" % (s, j))
    het = {}

    def xong():
        c = cay_tien_trinh(goc_do)
        het["c"] = c
        return not c and not cong_mo(cong)
    ok = cho(xong, 40, 0.5)
    giay = time.time() - t0
    ghi("hết tiến trình sau %.1f giây (ok=%s); còn lại: %s" % (giay, ok, het.get("c")))
    dat("trong 15 giây hết tiến trình bot (python + Chrome)", ok and giay <= 15, "%.1f giây" % giay)
    dat("cổng %d đóng" % cong, not cong_mo(cong))
    log_doi = (cha / "zalobot-doi-ban.log")
    ghi("nhật ký đổi bản/tắt:", log_doi.read_text(encoding="utf-8").strip().splitlines()[-3:] if log_doi.exists() else "(không có)")
    ghi("\nđợi 60 giây xem Chrome có tự mở lại không ...")
    time.sleep(60)
    sau = cay_tien_trinh(goc_do)
    ghi("TIẾN TRÌNH SAU 60 giây (%d): %s" % (len(sau), sau))
    dat("sau 60 giây không có Chrome/python của bot tự mở lại", not sau and not cong_mo(cong))

    # ---- bấm biểu tượng bật lại ----
    r = subprocess.run(["cmd", "/c", bat_zalo], env=env, capture_output=True, text=True, timeout=180)
    ghi("bấm biểu tượng ZaloBot sau khi tắt: mã", r.returncode, (r.stdout + r.stderr).strip()[-150:])
    dat("bấm biểu tượng thì web bot lên lại", cho(lambda: cong_mo(cong), 60, 1))
    ma, ra = chay([py, app / "run.py", "--web-link"], env)
    web2 = Web(cong)
    web2.vao(re.search(r"http://127\.0\.0\.1:\d+/\?t=\S+", ra).group(0))
    s, j = web2.goi("/api/state")
    dat("bot bật lại trả /api/state 200", s == 200, "mã %s" % s)
    cay2 = cay_tien_trinh(goc_do)
    ghi("TIẾN TRÌNH SAU khi bật lại (%d)" % len(cay2))

    # ---- dọn ----
    chay([py, app / "run.py", "--tat"], env, timeout=60)
    cho(lambda: not cay_tien_trinh(goc_do), 20, 1)
    dat("dọn: tắt bot thử cuối đo", not cay_tien_trinh(goc_do))
    ghi("\n== KẾT: %d PASS, %d FAIL ==" % (sum(1 for _, o in KET if o), sum(1 for _, o in KET if not o)))
    return 0 if all(o for _, o in KET) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8796))
