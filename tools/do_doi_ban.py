"""Đo ĐỔI BẢN trên máy Windows thật (đợt 20, W2 + W3, R1): bot thật chạy trong thư mục riêng (dữ liệu riêng, cổng riêng, lối tắt riêng),
Release giả qua ZALOBOT_GH_API + ZALOBOT_GH_TAI. KHÔNG đụng thư mục dữ liệu thật, bot thật, cổng 8780, Desktop thật.

    python tools/do_doi_ban.py <thư mục đo, chưa có> [cổng web, mặc định 8795]

In từng bước (log gốc). Thoát 0 nếu mọi mục PASS. Mỗi lần chạy mở Chrome của bot thử (hồ sơ riêng, không đăng nhập Zalo, không quét QR)."""

import hashlib
import http.server
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
import zipfile
from http.cookiejar import CookieJar
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
REPO = "AnthonyNguyen-lab/zalobot"
KET = []


def ghi(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def dat(ten, ok, chi_tiet=""):
    KET.append((ten, bool(ok)))
    ghi(("PASS" if ok else "FAIL"), ten, chi_tiet)
    return ok


def chay(argv, env, timeout=900, cwd=None):
    r = subprocess.run([str(x) for x in argv], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, cwd=cwd)
    return r.returncode, (r.stdout + r.stderr).strip()


# ---------- GitHub giả ----------

class Gia:
    def __init__(self):
        self.ban = {}  # tag -> (zip bytes, sha text)
        self.moi_nhat = None
        gia = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                p = self.path
                if p == "/repos/%s/releases/latest" % REPO and gia.moi_nhat:
                    ban = gia.moi_nhat
                    ten = "ZaloBot-%s.zip" % ban
                    pre = "https://github.com/%s/releases/download/v%s/" % (REPO, ban)
                    nd = json.dumps({"tag_name": "v" + ban, "body": "Ban thu " + ban, "assets": [
                        {"name": ten, "browser_download_url": pre + ten},
                        {"name": ten + ".sha256", "browser_download_url": pre + ten + ".sha256"}]}).encode()
                else:
                    ten = p.rsplit("/", 1)[-1]
                    nd = None
                    for ban, (z, sha) in gia.ban.items():
                        if ten == "ZaloBot-%s.zip" % ban:
                            nd = z
                        elif ten == "ZaloBot-%s.zip.sha256" % ban:
                            nd = sha.encode()
                if nd is None:
                    self.send_response(404)
                    return self.end_headers()
                self.send_response(200)
                self.send_header("Content-Length", str(len(nd)))
                self.end_headers()
                self.wfile.write(nd)

        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d" % self.s.server_address[1]


def dung_cay_nguon(dich, ban, hong_bat_nen=False):
    """git archive HEAD -> dich, __version__ = ban. hong_bat_nen: run.py --bat-nen thoát ngay (bản mới cố tình không bật được)."""
    dich = Path(dich)
    r = subprocess.run(["git", "archive", "HEAD"], cwd=GOC, capture_output=True, check=True)
    dich.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
        t.extractall(dich, filter="data")
    ini = dich / "zalobot" / "__init__.py"
    ini.write_text(re.sub(r'__version__ = "[^"]+"', '__version__ = "%s"' % ban, ini.read_text(encoding="utf-8"), count=1), encoding="utf-8")
    if hong_bat_nen:
        run = dich / "run.py"
        s = run.read_text(encoding="utf-8")
        run.write_text(s.replace("def main(argv):\n", 'def main(argv):\n    if argv == ["--bat-nen"]:\n        return 1  # DO THU: bản mới cố tình không bật được\n', 1), encoding="utf-8")


def zip_ban(ban, hong=False):
    tam = Path(os.environ.get("TEMP", ".")) / ("zb-do-zip-" + ban)
    shutil.rmtree(tam, ignore_errors=True)
    dung_cay_nguon(tam, ban, hong)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(tam.rglob("*")):
            p.is_file() and z.writestr(p.relative_to(tam).as_posix(), p.read_bytes())
    shutil.rmtree(tam, ignore_errors=True)
    nd = b.getvalue()
    return nd, "%s  ZaloBot-%s.zip\n" % (hashlib.sha256(nd).hexdigest(), ban)


# ---------- máy ----------

def cay_tien_trinh(goc):
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { '{0} ppid={1} {2} {3}' -f $_.ProcessId,$_.ParentProcessId,$_.Name,($_.CommandLine -replace '\\s+',' ') }" % str(goc).replace("'", "''"))
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [x[:230] for x in r.stdout.strip().splitlines() if x.strip() and "Get-CimInstance" not in x]


def muc_tieu_lnk(thu_muc):
    """[tên -> đường .bat]. COM không đọc được 'Zalo Quản lý.lnk' (cả lối tắt thật trên Desktop), nên đọc thẳng byte của tệp .lnk."""
    ra = []
    for f in sorted(Path(thu_muc).glob("*.lnk")):
        d = f.read_bytes()
        chu = d.decode("utf-16-le", "ignore") + "\n" + d.decode("latin-1")
        m = re.findall(r"[A-Za-z]:\\[^\x00\"|<>]*?\.bat", chu)
        ra.append("%s -> %s" % (f.name, max(m, key=len) if m else ""))
    return ra


class LayMau(threading.Thread):
    """Chụp cây tiến trình liên tục (R1): bằng chứng tiến trình đổi bản sống khi bot cũ đã tắt."""

    def __init__(self, goc):
        super().__init__(daemon=True)
        self.goc, self.mau, self.dung = goc, [], False

    def run(self):
        while not self.dung:
            self.mau.append((time.strftime("%H:%M:%S"), cay_tien_trinh(self.goc)))


def dem_du_lieu(du_lieu):
    ra = {"tep": sum(1 for p in Path(du_lieu).rglob("*") if p.is_file() and p.name not in ("bot.log", "bot.json", "web.json", "STATUS", "bot.khoa") and "chrome" not in p.as_posix().lower())}
    db = Path(du_lieu) / "zalobot.db"
    if db.exists():
        c = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
        ra["bang"] = {t: c.execute('SELECT count(*) FROM "%s"' % t).fetchone()[0] for (t,) in c.execute("select name from sqlite_master where type='table' and name in ('kv','chats','tin','lo','thay_doi')")}
        c.close()
    return ra


class Web:
    def __init__(self, cong):
        self.cong = cong
        self.jar = CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def vao(self, link):
        self.op.open(link, timeout=10).read()

    def goi(self, duong, phuong_thuc="GET", than=None):
        r = urllib.request.Request("http://127.0.0.1:%d%s" % (self.cong, duong), method=phuong_thuc, data=(json.dumps(than or {}).encode() if phuong_thuc == "POST" else None),
                                   headers={"Origin": "http://127.0.0.1:%d" % self.cong, "Content-Type": "application/json"})
        try:
            with self.op.open(r, timeout=15) as x:
                return x.status, json.loads(x.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")


def cho(dieu_kien, giay, buoc=1.0):
    han = time.time() + giay
    while time.time() < han:
        try:
            if dieu_kien():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(buoc)
    return False


def main(goc_do, cong=8795):
    goc_do = Path(goc_do).resolve()
    if goc_do.exists():
        sys.exit("thư mục đo đã có: " + str(goc_do))
    cha, du_lieu, loi_tat = goc_do / "cha", goc_do / "du-lieu", goc_do / "loi-tat"
    cha.mkdir(parents=True)
    gia = Gia()
    env = {**os.environ, "ZALOBOT_DU_LIEU": str(du_lieu), "ZALOBOT_CONG": str(cong), "ZALOBOT_THU_MUC_LOI_TAT": str(loi_tat),
           "ZALOBOT_GH_API": gia.url, "ZALOBOT_GH_TAI": gia.url + "/", "PYTHONUTF8": "1"}
    ghi("== THIẾT LẬP: cha=%s dữ liệu=%s cổng=%d GitHub giả=%s" % (cha, du_lieu, cong, gia.url))
    py_goc = "py"
    # bản đầu 0.10.9 trong cha/app
    dung_cay_nguon(cha / "app", "0.10.9")
    for x, a in ((("venv",), [py_goc, "-3.13", "-m", "venv", str(cha / "app" / ".venv")]),
                 (("pip",), [str(cha / "app/.venv/Scripts/python.exe"), "-m", "pip", "install", "-q", "-r", "requirements.lock"])):
        ma, ra = chay(a, env, cwd=str(cha / "app"))
        dat("dựng bản đầu: " + x[0], ma == 0, ra[-150:] if ma else "")
    app_py = cha / "app/.venv/Scripts/python.exe"
    chay([app_py, cha / "app/run.py", "--tao-du-lieu"], env)
    ma, ra = chay([app_py, cha / "app/run.py", "--tao-loi-tat"], env)
    ghi("lối tắt bản đầu:", muc_tieu_lnk(loi_tat))
    dat("lối tắt ban đầu trỏ app", any("app" in x for x in muc_tieu_lnk(loi_tat)))

    def bat(py, thu_muc):
        ma, ra = chay([py, thu_muc / "run.py", "--bat-nen"], env, timeout=240)
        return ma == 0, ra

    ok, ra = bat(app_py, cha / "app")
    dat("bật bản đầu 0.10.9", ok, ra[-120:])
    c = sqlite3.connect(du_lieu / "zalobot.db")  # thread GIẢ cho tin thử (DB do bot vừa tạo)
    c.execute("insert or replace into chats(thread,loai,ten,da_bat) values('G-DO-DOI-BAN','nhom','Nhom do doi ban',0)")
    c.commit()
    c.close()
    web = Web(cong)

    def dang_nhap(py, thu_muc):
        ma, ra = chay([py, thu_muc / "run.py", "--web-link"], env)
        m = re.search(r"http://127\.0\.0\.1:\d+/\?t=\S+", ra)
        web.jar.clear()
        web.vao(m.group(0))

    def pid_bot():
        return (json.loads((du_lieu / "bot.json").read_text(encoding="utf-8")) if (du_lieu / "bot.json").exists() else {}).get("pid")

    def phien_ban_dang_chay():
        s, j = web.goi("/api/state")
        return j.get("phien_ban") if s == 200 else None

    def doi_xong(ban_mong, giay=240):
        """Chờ tới khi bot đang chạy báo ban_mong và /api/cap-nhat không còn đang chạy."""
        def ok():
            return phien_ban_dang_chay() == ban_mong
        return cho(ok, giay, 2)

    dang_nhap(app_py, cha / "app")
    dat("bot đang chạy báo bản 0.10.9", phien_ban_dang_chay() == "0.10.9")
    truoc_du_lieu = dem_du_lieu(du_lieu)
    ghi("dữ liệu TRƯỚC:", truoc_du_lieu)

    def lan(ten_kich_ban, ban, hong=False):
        ghi("\n==== %s ====" % ten_kich_ban)
        nd, sha = zip_ban(ban, hong)
        gia.ban[ban] = (nd, sha)
        gia.moi_nhat = ban

    # ---- (i) ĐỔI ĐẠT 0.10.9 -> 0.11.1 ----
    lan("W2(i): cập nhật ĐẠT lên 0.11.1", "0.11.1")
    pid_cu = pid_bot()
    ghi("pid bot cũ:", pid_cu)
    ghi("CÂY TIẾN TRÌNH TRƯỚC khi bấm Cập nhật:\n  " + "\n  ".join(cay_tien_trinh(goc_do)))
    lm = LayMau(goc_do)
    lm.start()
    s, j = web.goi("/api/cap-nhat", "POST")
    dat("POST /api/cap-nhat -> 200", s == 200, str(j))
    s2, _ = web.goi("/api/cap-nhat", "POST")
    ghi("bấm lần hai -> %s (mong 409 nếu còn đang chạy)" % s2)
    # theo dõi tiến độ tới lúc bot cũ tắt
    buoc_thay = set()
    han = time.time() + 400
    while time.time() < han:
        try:
            s, j = web.goi("/api/cap-nhat")
            j.get("buoc") and buoc_thay.add(j["buoc"])
            if j.get("loi"):
                ghi("lỗi:", j["loi"])
                break
        except Exception:  # noqa: BLE001 - bot đã tắt để khởi động lại
            break
        if not (du_lieu / "bot.json").exists() or pid_bot() != pid_cu:
            break
        time.sleep(0.5)
    ghi("các bước đã thấy:", sorted(buoc_thay))
    cho(lambda: pid_bot() not in (None, pid_cu) and phien_ban_dang_chay() == "0.11.1", 240, 1)
    lm.dung = True
    lm.join(30)
    bang_chung = []
    for gio_m, dong in lm.mau:
        doi = [x for x in dong if "--doi-ban" in x]
        bot_cu_song = any(x.startswith("%s " % pid_cu) for x in dong)
        doi and bang_chung.append((gio_m, bot_cu_song, doi))
    for gio_m, song, doi in bang_chung:
        ghi("R1 mẫu %s: bot cũ pid %s còn sống=%s; tiến trình --doi-ban:\n  %s" % (gio_m, pid_cu, song, "\n  ".join(doi)))
    dat("R1: tiến trình đổi bản SỐNG khi bot cũ đã tắt (có mẫu thấy --doi-ban mà bot cũ không còn)", any(not song for _, song, _ in bang_chung),
        "%d mẫu thấy --doi-ban, %d mẫu bot cũ đã tắt" % (len(bang_chung), sum(1 for _, s_, _ in bang_chung if not s_)))
    dat("W2(i): bot mới 0.11.1 chạy", cho(lambda: (dang_nhap(cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1"), phien_ban_dang_chay() == "0.11.1")[1], 240, 3))
    ghi("CÂY TIẾN TRÌNH SAU:\n  " + "\n  ".join(cay_tien_trinh(goc_do)))
    dat("W2(i): pid bot đổi", pid_bot() not in (None, pid_cu), "cũ=%s mới=%s" % (pid_cu, pid_bot()))
    ma, ra = chay([cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1/run.py", "--phien-ban"], env)
    dat("W2(i): --phien-ban ra bản mới", ra.strip() == "ZaloBot v0.11.1", ra)
    cho(lambda: all("ZaloBot-0.11.1" in x for x in muc_tieu_lnk(loi_tat)), 30, 1)
    lnk = muc_tieu_lnk(loi_tat)
    ghi("lối tắt sau:", lnk)
    dat("W2(i): lối tắt trỏ bản mới", lnk and all("ZaloBot-0.11.1" in x for x in lnk))
    cho(lambda: json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8"))["hien_tai"] == "ZaloBot-0.11.1", 60, 1)
    tt = json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8"))
    ghi("zalobot-ban.json:", tt)
    dat("W2(i): trạng thái hien_tai=mới truoc=app lan_cuoi=dat", tt["hien_tai"] == "ZaloBot-0.11.1" and tt["truoc"] == "app" and tt["lan_cuoi"]["ket_qua"] == "dat")
    sau = dem_du_lieu(du_lieu)
    ghi("dữ liệu SAU:", sau)
    dat("W2(i): dữ liệu còn nguyên (số tệp và số dòng bảng không giảm)", sau["tep"] >= truoc_du_lieu["tep"] and all(sau["bang"][k] >= v for k, v in truoc_du_lieu["bang"].items()))
    ma, ra = chay([cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1/run.py", "--tin-thu", "G-DO-DOI-BAN", "Tin thu sau khi doi ban"], env)
    ghi("--tin-thu:", ra[:200])
    dat("W2(i): bot mới trả lời --tin-thu (không --gui; chat thử chưa bật nghe nên có thể không lưu)", ma == 0 or "Không bơm được tin thử" in ra, ra[:120])
    ghi("nhật ký tiến trình đổi bản:\n" + (cha / "zalobot-doi-ban.log").read_text(encoding="utf-8"))

    # ---- W3: quay về, rồi cập nhật lại ----
    ghi("\n==== W3: quay về bản trước ====")
    dang_nhap(cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1")
    s, j = web.goi("/api/cap-nhat")
    ghi("GET /api/cap-nhat:", j)
    pid_cu = pid_bot()
    s, j = web.goi("/api/quay-ve", "POST")
    dat("POST /api/quay-ve -> 200", s == 200, str(j))
    dat("W3: bot chạy lại bản cũ 0.10.9", cho(lambda: (dang_nhap(app_py, cha / "app"), phien_ban_dang_chay() == "0.10.9")[1], 240, 3))
    cho(lambda: all("\\app\\" in x for x in muc_tieu_lnk(loi_tat)), 30, 1)
    lnk = muc_tieu_lnk(loi_tat)
    ghi("lối tắt sau quay về:", lnk)
    dat("W3: lối tắt trỏ app (cũ)", lnk and all("\\app\\" in x for x in lnk))
    tt = json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8"))
    ghi("zalobot-ban.json:", tt)
    dat("W3: hien_tai và truoc đổi chỗ", tt["hien_tai"] == "app" and tt["truoc"] == "ZaloBot-0.11.1" and (cha / "ZaloBot-0.11.1").exists())
    dat("W3: dữ liệu còn nguyên", dem_du_lieu(du_lieu)["tep"] >= truoc_du_lieu["tep"])
    ghi("\n==== W3: cập nhật LẠI lên 0.11.1 ====")
    pid_cu = pid_bot()
    s, j = web.goi("/api/cap-nhat", "POST")
    dat("POST /api/cap-nhat (lại) -> 200", s == 200, str(j))
    dat("W3: chạy lại bản mới 0.11.1", cho(lambda: (dang_nhap(cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1"), phien_ban_dang_chay() == "0.11.1")[1], 400, 3))
    cho(lambda: json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8"))["hien_tai"] == "ZaloBot-0.11.1", 60, 1)
    tt = json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8"))
    ghi("zalobot-ban.json:", tt)
    dat("W3: sau cập nhật lại hien_tai=mới truoc=app", tt["hien_tai"] == "ZaloBot-0.11.1" and tt["truoc"] == "app" and tt["lan_cuoi"]["ket_qua"] == "dat")
    cho(lambda: all("ZaloBot-0.11.1" in x for x in muc_tieu_lnk(loi_tat)), 30, 1)
    lnk = muc_tieu_lnk(loi_tat)
    dat("W3: lối tắt trỏ bản mới", lnk and all("ZaloBot-0.11.1" in x for x in lnk), str(lnk))

    # ---- (ii) bản mới KHÔNG bật được ----
    lan("W2(ii): bản mới 0.11.2 cố tình không bật được", "0.11.2", hong=True)
    dang_nhap(cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1")
    lnk_truoc = muc_tieu_lnk(loi_tat)
    s, j = web.goi("/api/cap-nhat", "POST")
    dat("POST /api/cap-nhat (bản hỏng) -> 200", s == 200, str(j))
    cho(lambda: (cha / "zalobot-ban.json").exists() and json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8")).get("lan_cuoi", {}).get("ban") == "0.11.2", 420, 3)
    dat("W2(ii): bản cũ 0.11.1 chạy lại", cho(lambda: (dang_nhap(cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1"), phien_ban_dang_chay() == "0.11.1")[1], 240, 3))
    tt = json.loads((cha / "zalobot-ban.json").read_text(encoding="utf-8"))
    ghi("zalobot-ban.json:", tt)
    dat("W2(ii): lan_cuoi trượt, hien_tai/truoc giữ nguyên", tt["lan_cuoi"]["ket_qua"] == "truot" and tt["hien_tai"] == "ZaloBot-0.11.1" and tt["truoc"] == "app")
    dat("W2(ii): lối tắt giữ cũ", muc_tieu_lnk(loi_tat) == lnk_truoc, str(muc_tieu_lnk(loi_tat)))
    dat("W2(ii): thư mục bản trước (app) còn", (cha / "app" / "run.py").exists())
    ghi("nhật ký tiến trình đổi bản (cuối):\n" + "\n".join((cha / "zalobot-doi-ban.log").read_text(encoding="utf-8").splitlines()[-12:]))

    # ---- dọn ----
    ghi("\n==== DỌN: tắt bot thử ====")
    for py, d in ((cha / "ZaloBot-0.11.1/.venv/Scripts/python.exe", cha / "ZaloBot-0.11.1"), (app_py, cha / "app")):
        if py.exists():
            chay([py, d / "run.py", "--tat"], env, timeout=60)
    ghi("tiến trình còn sót thuộc thư mục đo:", cay_tien_trinh(goc_do))
    ghi("== KẾT QUẢ: %d PASS, %d FAIL" % (sum(1 for _, o in KET if o), sum(1 for _, o in KET if not o)))
    [ghi("  FAIL", t) for t, o in KET if not o]
    return 0 if all(o for _, o in KET) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8795))
