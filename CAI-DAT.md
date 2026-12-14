# CAI-DAT.md — hướng dẫn cho coding agent cài ZaloBot

Việc của bạn: cài ZaloBot trên máy này, chạy bot, rồi in MỘT link web cho admin. Bạn không quét QR, không nhắn Zalo, không đăng nhập thay admin.

## 1. Điều kiện máy

- mac 13 trở lên hoặc Windows 10 trở lên.
- Google Chrome đã cài (bản thật, không cài Chromium riêng).
- Python 3.11 trở lên. Windows: bản cài từ python.org, **không dùng Python từ Microsoft Store**.
- Gói Claude cá nhân đã đăng nhập: lệnh `claude auth status` báo đã đăng nhập (admin tự làm nếu chưa).

## 2. Các bước (mỗi bước một lệnh, làm đúng thứ tự)

Chạy mọi lệnh trong thư mục dự án (thư mục có tệp này).

**Windows:** gõ `py` thay `python3`, và `.venv\Scripts\python` thay `.venv/bin/python` ở mọi lệnh dưới đây (xem thêm mục 2b). Đường thư mục dự án nên ngắn (ví dụ `C:\ZaloBot\app`), vì Windows giới hạn 260 ký tự.

1. Kiểm phiên bản Python: `python3 --version` (phải từ 3.11). Windows: `py -0p`, cần một bản từ 3.11 có đường dẫn KHÔNG chứa `WindowsApps` (bản chứa `WindowsApps` là của Microsoft Store).
2. Tạo môi trường ảo: `python3 -m venv .venv` (Windows: `py -3.13 -m venv .venv`; không có 3.13 thì thay bằng số của bản python.org thấy ở bước 1. Không dùng `python -m venv`: `python` đầu PATH có thể là bản Store).
3. Cài thư viện đã khoá: `.venv/bin/python -m pip install -r requirements.lock`.
   Kiểm: không báo lỗi. Không chạy lệnh tải trình duyệt riêng cho Playwright: ZaloBot dùng Chrome thật của máy.
4. Tạo thư mục dữ liệu (quyền riêng, nằm ngoài thư mục dự án): `.venv/bin/python run.py --tao-du-lieu`.
5. Kiểm môi trường: `.venv/bin/python run.py --kiem-cai tat-ca`.
   Kiểm: cả 7 dòng đều bắt đầu bằng PASS (python, chrome, claude, du_lieu, cong_web, playwright_chrome, duong_dan_co_dau).
   Dòng nào TRUOT thì xem bảng mục 5, sửa đúng một nguyên nhân rồi chạy lại bước này. Không đi tiếp khi còn TRUOT.
6. Bật bot chạy nền: `.venv/bin/python run.py --bat-nen`. Lệnh tự thoát khi web đã sẵn sàng; bot vẫn chạy sau khi bạn xong việc và đóng phiên.
   Bật bot xong, cửa sổ Chrome riêng của bot tự mở trang quản lý (đứng trước), tab Zalo nằm bên cạnh.
   Không chạy `run.py` trần (kể cả kiểu chạy nền của công cụ): bot sẽ tắt theo phiên của bạn.
7. Lấy link web: `.venv/bin/python run.py --web-link`. Lệnh in đúng một dòng dạng `http://127.0.0.1:<cổng>/?t=<mã>`. Link này chỉ để dự phòng (khi cửa sổ Chrome của bot không hiện trang quản lý).
8. Tạo biểu tượng (`ZaloBot` và `Zalo Quản lý`): `.venv/bin/python run.py --tao-loi-tat` (Windows: `.venv\Scripts\python run.py --tao-loi-tat`).
   Kiểm: mac in hai dòng `Đã tạo …ZaloBot.app` và `Đã tạo …Zalo Quản lý.app`; Windows in `Đã tạo lối tắt trên Desktop`.
   Bước này báo lỗi thì không chặn: vẫn sang mục 4 và báo admin là biểu tượng chưa tạo được.

## 2b. Riêng Windows (đọc sau bước 7, không bắt buộc cho việc in link)

- Tệp trong thư mục dự án: `ZaloBot-Mo-Zalo.bat` (đưa tab Zalo của bot lên trước), `ZaloBot-Mo-Web.bat` (mở trang quản lý trong Chrome của bot), cả hai tự bật bot nền nếu bot chưa chạy; `ZaloBot-Chay.bat` (chạy bot trong cửa sổ thu nhỏ) và `ZaloBot-Tat.bat` (tắt bot).
- Hai lối tắt trên Desktop (`ZaloBot`, `Zalo Quản lý`) do agent cài tạo một lần ở bước 8; bước này cũng dọn ba lối tắt của bản trước nếu chúng trỏ vào chính thư mục này. Chuyển thư mục cài đi nơi khác (hoặc lỡ xoá) thì admin chạy lại `.venv\Scripts\python run.py --tao-loi-tat`. Tắt bot: `ZaloBot-Tat.bat` (mục 2c).
- Lần đầu mở `.bat` hoặc `.lnk`, Windows SmartScreen có thể hiện "Windows protected your PC". Đây là bình thường với tệp tự chép về: bấm **More info** rồi **Run anyway**. Windows Defender hỏi thì cho phép tệp trong thư mục dự án. Agent cài không bấm thay admin.
- Bot tắt (đóng cửa sổ dòng lệnh của bot, tắt cứng) thì Chrome của bot, `claude` và công cụ MCP của bot tự tắt theo (Job Object); không cần dọn tay.
- Thư mục dữ liệu nằm ở `%LOCALAPPDATA%\ZaloBot`; quyền chỉ người dùng hiện tại (ACL), agent cài không đọc.

## 2c. Hai biểu tượng và tắt bot

- **mac, biểu tượng:** agent cài đã tạo `~/Applications/ZaloBot.app` (đưa tab Zalo của bot lên trước) và `~/Applications/Zalo Quản lý.app` (mở trang quản lý trong Chrome của bot) ở bước 8. Bot chưa chạy thì bấm biểu tượng nào cũng bật bot nền. Chuyển thư mục cài đi nơi khác (hoặc lỡ xoá) thì admin chạy lại `.venv/bin/python run.py --tao-loi-tat`.
- **Đóng cửa sổ Chrome của bot không tắt bot:** bot tự mở lại cửa sổ ở dạng thu nhỏ và vẫn nghe tin. Muốn xem lại thì bấm một trong hai biểu tượng. Muốn tắt hẳn thì dùng `--tat` (Windows: `ZaloBot-Tat.bat`). Chrome vừa mở đã đóng liên tiếp (quá 3 lần trong 10 phút) thì bot dừng tự mở lại: tắt bot rồi bật lại.
- **Tắt bot (admin làm, không nằm trong danh sách lệnh của agent cài):** `.venv/bin/python run.py --tat` (Windows: `ZaloBot-Tat.bat` hoặc `.venv\Scripts\python run.py --tat`). Bot tự dọn (đóng Chrome của bot, dừng `claude`); không phản hồi thì sau vài giây bị dừng cưỡng bức cả cây tiến trình. Bot do launchd hay trình lập lịch có tự bật lại thì tắt ở đó trước.
- **Tắt bot ngay trên trang quản lý:** Cài đặt → Tắt bot (hoặc nút nguồn ở đáy thanh bên), bấm 2 lần. Trang báo "Bot đã tắt"; bật lại bằng biểu tượng ZaloBot. Đang cập nhật thì nút báo lỗi, chờ xong rồi tắt.
- Đầu ra của bot bật từ biểu tượng nằm ở `bot.log` trong thư mục dữ liệu.

**mac, mã tải bằng zip từ trình duyệt** (bị gắn cờ quarantine, mac có thể chặn):

1. Bấm chuột phải vào tệp bị chặn, chọn **Open**, rồi **Open** lần nữa.
2. Không có nút Open: vào **System Settings → Privacy & Security**, kéo xuống, bấm **Open Anyway**.
3. Hai biểu tượng do chính máy này tạo nên không bị chặn.

## 2d. Cập nhật bản mới

Từ v0.11.0 bot tự báo có bản mới (chấm đỏ cạnh số bản ở thanh bên). Bấm vào số bản để mở hộp Cập nhật.

- **Bố cục thư mục:** mỗi bản nằm một thư mục riêng cạnh nhau trong một thư mục cha: `<cha>/ZaloBot-<bản>`, cùng `<cha>/zalobot-ban.json` (bản đang chạy, bản trước, kết quả lần cuối) và `<cha>/zalobot-doi-ban.log` (nhật ký đổi bản). **Thư mục cha phải ghi được** bởi người dùng chạy bot, không thì nút Cập nhật báo lỗi và bot giữ nguyên.
- **Bấm Cập nhật thì:** (1) tải bản từ GitHub Release và tệp sha256, đối sha256; (2) giải nén an toàn vào thư mục mới, tạo môi trường ảo, `pip install -r requirements.lock`; (3) chạy `--kiem-cai tat-ca`, mọi dòng phải ĐẠT; (4) bot cũ sinh tiến trình tách rồi tự tắt; (5) tiến trình đó bật bản mới, đổi hai biểu tượng sang bản mới, ghi trạng thái. Bản mới không bật được thì bản cũ được bật lại và nhật ký ghi lý do. Giữ 1 bản cũ; bản cũ hơn bị xoá sau lần cập nhật thành công kế tiếp.
- **Quay về bản trước:** nút trong hộp Cập nhật, chỉ lùi 1 bước, dùng thư mục bản trước. **Quay về bản trước chỉ an toàn khi bản mới không đổi cơ sở dữ liệu.**
- **Lỗi thường gặp:**
  - pip không có mạng (hoặc bị chặn): tải về được zip nhưng `pip install` trượt; kiểm mạng rồi bấm lại. Bản đang chạy không bị đụng.
  - kiem-cai trượt: hộp hiện dòng TRUOT đầu tiên; xem mục 5 để sửa, rồi bấm lại.
  - Thư mục cha không ghi được: đặt bot trong thư mục có quyền ghi (ví dụ `C:\ZaloBot\ZaloBot-<bản>`), không đặt trong `Program Files`.
- **Task Scheduler hay launchd tự đặt vẫn trỏ bản cũ:** cập nhật chỉ đổi hai biểu tượng; tác vụ tự lập lịch phải được admin sửa đường tới bản mới.
- **Cập nhật từ bản chưa có tính năng này (trước v0.11.0)** phải làm tay một lần; sau đó mới dùng nút.

## 3. Điều cấm

- Không dùng hồ sơ Chrome cá nhân của admin.
- Không đọc tệp ngoài thư mục dự án.
- KHÔNG đọc thư mục dữ liệu của ZaloBot (chỉ tạo nó bằng lệnh ở bước 4).
- Không gửi tin Zalo, không sửa mã, không chạy lệnh cần quyền quản trị.
- Không chạy lệnh playwright install (cấm: Chrome thật đã đủ).

### 3b. Danh sách lệnh được phép (chỉ những lệnh này)

1. Kiểm phiên bản Python (`python3 --version`, `py --version` hoặc `py -0p`).
2. Tạo môi trường ảo (`python3 -m venv .venv` hoặc `py -3.13 -m venv .venv`); khi bước 5 báo python_store thì được xoá đúng thư mục `.venv` trong thư mục dự án để tạo lại.
3. pip install -r requirements.lock.
4. run.py --kiem-cai <bước hoặc tat-ca>.
5. run.py --tao-du-lieu.
6. run.py --bat-nen (bật bot nền).
7. run.py --web-link.
8. run.py --tao-loi-tat.

Ngoài danh sách này chỉ được ĐỌC tệp trong thư mục dự án.

## 4. Kết thúc

In link ở bước 7 một lần (chỉ dự phòng, dùng được một lần), rồi nói admin ba việc (bạn không làm thay):

1. Trang quản lý đã mở sẵn trong cửa sổ Chrome riêng của bot. Chỉ khi không thấy trang này mới mở link dự phòng.
2. Ở tab Zalo bên cạnh (cùng cửa sổ), quét mã QR bằng Zalo trên điện thoại của nick bot.
   Nick bot chỉ mở Zalo web trong cửa sổ Chrome của bot; mở ở nơi khác thì Zalo đăng xuất bot và phải quét QR lại.
3. Nhắn mã admin khi trang yêu cầu.

Muốn link dự phòng mới thì chạy lại `run.py --web-link`.

Nói thêm với admin một câu: khi bấm "Xem trực tiếp" trên web, bot ghi cờ tin cậy cho thư mục của nhóm đó vào `~/.claude.json` (xem README).

Bot tắt rồi chạy lại thì lấy lại những tin Zalo còn đẩy lại, không trả lời bù, có thể thiếu. Admin đừng mở Zalo web của nick bot ở nơi khác trong lúc bot tắt.

Câu cuối cùng nói với admin (bước 8 báo lỗi thì thay câu "Lần sau…" bằng: biểu tượng chưa tạo được):
"Trang quản lý đã mở trong cửa sổ Chrome của bot. Quét QR ở tab Zalo bên cạnh. Lần sau bấm biểu tượng 'Zalo Quản lý' (mac: Applications của bạn, Launchpad hoặc Spotlight; Windows: Desktop)"

## Trợ lý toàn quyền máy (ô chat web)

Từ v0.10.0, trợ lý ở ô chat trên trang quản lý (nút bong bóng) có **toàn quyền máy** khi công tắc ở **Cài đặt** đang bật (mặc định bật): được dùng Bash, sửa mọi tệp và mạng trên máy chạy bot, làm việc trong thư mục `<dữ liệu>/tuy-bien/`. Chat Zalo (nhóm, chat riêng admin) **không đổi**: vẫn quyền hẹp.

- **Làm được gì:** chỉnh giao diện trang quản lý (chép tệp gốc vào `tuy-bien/web/` rồi sửa; trang phục vụ tệp ở đây trước bản gốc), chạy lệnh và sửa tệp khi admin nhờ.
- **Hoàn tác:** trước mỗi lô, máy chụp `tuy-bien/` và `luat/` vào `tuy-bien/luu-tru/` (giữ 30 bản). Lô nào làm khác đi thì có một dòng trong **Lịch sử thay đổi** kèm nút Hoàn tác (chỉ hoàn tác được khi chưa đổi tiếp). Cơ sở dữ liệu **không** được chụp.
- **Rủi ro:** (1) khi trợ lý đọc tin nhóm hay tệp, nội dung đó có thể chứa lời dụ làm bậy; (2) sửa cơ sở dữ liệu bằng Bash thì **không hoàn tác được**; (3) ai có phiên đăng nhập trang quản lý là có quyền máy qua ô chat này.
- **Tắt:** công tắc ở màn Cài đặt (đổi công tắc được ghi vào Lịch sử và mở phiên chat mới). Tắt thì ô chat trở lại quyền hẹp như v0.9.0.
- **Giao diện tuỳ biến hỏng, không mở được trang:** tắt bot rồi chạy `python run.py --khoi-phuc`. Lệnh dời `tuy-bien/web/` sang `tuy-bien/luu-tru/<giờ>-khoi-phuc/` (không xoá), in ra đã dời gì; không đổi công tắc, luật, cơ sở dữ liệu.

## 5. Lỗi thường gặp

| Dòng báo | Nghĩa | Cách sửa |
|---|---|---|
| TRUOT python python_cu | Python cũ hơn 3.11 | Cài Python 3.11 trở lên, tạo lại môi trường ảo |
| TRUOT python python_store | `.venv` tạo từ Python của Microsoft Store (Windows) | Chạy `py -0p`. Đã có bản python.org 3.11 trở lên (đường không chứa `WindowsApps`): không cần cài thêm, chỉ xoá `.venv` rồi `py -3.13 -m venv .venv` (hoặc số bản đang có), làm lại từ bước 3. Chưa có: admin cài Python 3.13 từ python.org bản per-user (không cần quyền quản trị), rồi làm như trên |
| TRUOT chrome khong_co | Không thấy Chrome | Cài Google Chrome, hoặc đặt biến ZALOBOT_CHROME là đường tới Chrome |
| TRUOT chrome khong_chay | Chrome không chạy được | Mở Chrome một lần bằng tay rồi đóng, chạy lại |
| TRUOT claude khong_co | Không thấy lệnh claude | Admin cài Claude Code và để lệnh trong PATH |
| TRUOT claude chua_dang_nhap | Claude chưa đăng nhập | Admin đăng nhập claude, rồi chạy lại |
| TRUOT du_lieu khong_ghi | Không ghi được thư mục dữ liệu | Kiểm quyền thư mục cha, hoặc đặt ZALOBOT_DU_LIEU sang thư mục khác |
| TRUOT cong_web bi_chiem | Cổng web đang bị chương trình khác dùng | Đặt ZALOBOT_CONG sang cổng khác (mặc định 8780) |
| TRUOT playwright_chrome khong_mo_duoc | Playwright không mở được Chrome | Kiểm bước chrome trước; cập nhật Chrome |
| TRUOT duong_dan_co_dau dai_hon_260 | Đường dẫn quá dài (Windows) | Chuyển thư mục dự án về đường ngắn hơn (ví dụ `C:\ZaloBot\app`), tạo lại môi trường ảo |

## Lịch sử phiên bản

Số bản dạng v0.X.Y: đợt thêm tính năng tăng X, đợt chỉ sửa lỗi tăng Y. Xem bản đang chạy: `run.py --phien-ban`, hoặc chân trang quản lý.

| Bản | Ngày | Thay đổi chính |
|---|---|---|
| v0.11.2 | 14/12/2026 | Dọn mã sau rà soát độc lập (không đổi tính năng): bỏ mã thừa, thêm index cơ sở dữ liệu, giới hạn bộ nhớ kênh MCP, ghi loại lỗi vào nhật ký; zip phát hành không còn công cụ đo; nút Tắt bot ở thanh bên nổi hơn (có chữ "Tắt"); README thêm cách cập nhật cho người clone trước v0.10.2. |
| v0.11.1 | 14/12/2026 | Bản đo tự cập nhật, không đổi tính năng. |
| v0.11.0 | 13/12/2026 | Tự cập nhật: báo bản mới (chấm đỏ cạnh số bản), nút Cập nhật tải bản từ GitHub Release, đối sha256, cài vào thư mục mới và tự khởi động lại; giữ 1 bản cũ, nút Quay về bản trước. Nút Tắt bot trên trang quản lý. |
| v0.10.3 | 11/12/2026 | Sửa lỗi màn Thẻ vai: mục Thành viên không còn liệt kê nick bot; vẫn giữ Tin thử (máy) để đo vai. |
| v0.10.2 | 11/12/2026 | Làm sạch: bỏ chuỗi lấy từ dữ liệu thật (mã nhóm, tên nhóm, tên máy) khỏi test và chú thích. Không đổi cách bot chạy. |
| v0.10.1 | 11/12/2026 | Sửa lỗi: tin thử không `--gui` không còn làm thật thao tác trên Zalo (thả cảm xúc, thu hồi, bình chọn, đổi tên nhóm, thêm/xoá thành viên, ghi chú, ghim, kết bạn) và không đặt/xoá hẹn thật. Hoàn tác tuỳ biến không mất dữ liệu khi lỗi giữa chừng: chép bản chụp ra thư mục tạm rồi mới hoán đổi, lui không trọn thì giữ thư mục tạm và báo đường dẫn. |
| v0.10.0 | 11/12/2026 | Trợ lý ở ô chat web có toàn quyền máy (Bash, sửa mọi tệp, mạng), bật mặc định, tắt ở màn Cài đặt; làm việc trong thư mục tuy-bien/, chụp tuy-bien/ và luat/ trước mỗi lô để Hoàn tác; sửa giao diện bằng tuy-bien/web/ (trang phục vụ tệp này trước bản gốc); `run.py --khoi-phuc` dời giao diện tuỳ biến đi khi hỏng. Lô Zalo không đổi quyền. Bỏ font đóng gói Be Vietnam Pro (dùng font hệ thống). |
| v0.9.0 | 10/12/2026 | Giao diện web mới: font Be Vietnam Pro đóng gói sẵn, màu dễ đọc hơn, màn Nhóm chia khối với thanh Lưu dính đáy, thanh trái có chữ và thành thanh đáy trên điện thoại, màn Luật dễ đọc hơn. |
| v0.8.0 | 10/12/2026 | Tin thử máy: `--tin-thu` gửi một tin đi đúng đường như tin thật nhưng chặn ở cổng gửi, chỉ ghi vào Nhật ký lô `chan_thu` để xem bot trả lời mà không làm phiền nhóm thật. Trích dẫn đúng lúc: bot chỉ trích tin khi giữa tin đó và lúc trả lời đã có tin khác; trả lời ngay tin cuối thì không trích. Màn Nhóm thêm "Thẻ vai của bot": xem và sửa thẻ ngay trên màn. Nhật ký gắn nhãn "thử" cho lô có tin thử. |
| v0.7.0 | 10/12/2026 | Đổi luật hoặc thẻ không còn cắt phiên: bot giữ trí nhớ và được báo đọc lại luật ở lô kế tiếp. Thẻ tạo hoặc sửa qua chat tự áp, ghi vào Nhật ký, màn Nhóm hiện thẻ báo có nút Hoàn tác và Đã xem. Xem toàn văn luôn lấy bản đọc mới nhất, khối Bot đang đọc gì tự tải lại. Cảnh báo X3, X4 của thẻ bớt báo nhầm. |
| v0.6.0 | 09/12/2026 | Màn Nhóm hiện "Bot đang đọc gì" và đủ 6 ô của thẻ. Thư mục mới của nhóm có tên dễ tìm (tên nhóm + 6 số cuối), có nút Mở thư mục nhóm, bỏ tài liệu vào tai-lieu/ để bot đọc. Hết hộp hỏi tin cậy thư mục trên Windows. Đổi nhóm thì khung xem trực tiếp đổi đúng. Lần đầu lên bản này bot đổi thư mục cũ và làm mới phiên một lần. |
| v0.5.0 | 09/12/2026 | Màn Luật chia 7 danh mục (Luật tổng, Luật cứng, Luật mềm, Năng lực, Kỹ năng, Phân vai, Khác), hiện đã định dạng, mỗi điều luật ghi "Máy chặn" hay "LLM giữ". Sửa luật ngay trên trang, bấm Lưu là mọi nhóm nhận bản mới. Gắn thẻ vai cho từng nhóm (không bắt buộc), tạo thẻ mới, máy báo khi thẻ dặn việc bot không làm được. Xuất luật lưu vào Downloads. |
| v0.4.1 | 09/12/2026 | Sửa: bot không còn tắt khi tệp trạng thái bị chương trình khác mở cùng lúc (Windows). |
| v0.4.0 | 09/12/2026 | Hiện số bản. Đóng cửa sổ Chrome của bot thì bot chạy ngầm, vẫn nghe tin; bấm biểu tượng để hiện lại. Chat với agent (Zalo riêng với nick bot, hoặc ô chat trên trang quản lý) để đổi cấu hình bằng lời, có Lịch sử và Hoàn tác. |
| v0.3.0 | 09/12/2026 | Trang quản lý mở trong Chrome của bot, màn "Cài lần đầu" đứng trước. Hai biểu tượng có hình: ZaloBot và Zalo Quản lý. Lối tắt Windows giữ đúng tên có dấu. Windows cần Python từ python.org. |
| v0.2.1 | 09/12/2026 | Dọn tệp tạm sau mỗi lượt trả lời. Nhập .zip báo các tệp ẩn bị bỏ qua. Nhật ký hiện sự kiện luật. |
| v0.2.0 | 09/12/2026 | Bộ luật: khung thư mục, Nhập/Xuất .zip, máy ghép kiểm hình thức, màn Luật, Hoàn tác bản nhập. |
| v0.1.0 | 08/12/2026 | Bản đầu: bot đọc tin Zalo qua Chrome riêng, trả lời bằng Claude Code theo vai và quyền admin tick; trang quản lý 127.0.0.1; cài trên mac và Windows. |
