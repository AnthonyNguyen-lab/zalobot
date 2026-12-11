"""Chạy run.py --mo-web thật, chỉ đổi lệnh bật bot thành bot giả (gia_chay_bot.py)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["GIA_REPO"])
import run  # noqa: E402

run.lenh_bot = lambda: [sys.executable, str(Path(__file__).with_name("gia_chay_bot.py"))]
sys.exit(run.main(sys.argv[1:] or ["--mo-web"]))
