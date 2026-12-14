# ZaloBot

Trợ lý Zalo chạy trên máy của bạn. Bot dùng một nick Zalo trong một cửa sổ Chrome riêng, đọc tin ở những nhóm hay cuộc chat mà bạn (admin) bật, lưu vào máy, và nhờ Claude Code trả lời theo vai và quyền bạn đã tick. Bạn quản lý mọi thứ trên một trang web chỉ mở được từ chính máy đó (127.0.0.1).

Tác giả: Anthony Nguyen

Giấy phép: MIT (xem `LICENSE`). Chia sẻ miễn phí; bạn tự chịu trách nhiệm về cách dùng.

## Cảnh báo, đọc trước khi cài

- Đây là tự động hoá một tài khoản Zalo cá nhân. Zalo có thể khoá nick. **Dùng nick phụ**, không dùng nick chính.
- Không spam. Bot giới hạn mặc định 20 lệnh gửi mỗi phút và 5 lệnh gửi mỗi lượt trả lời; trang web không tắt được giới hạn này.
- Không dùng bot để nhắn người lạ hay gửi hàng loạt.
- Mỗi nick Zalo chỉ có một phiên web tại một lúc. Nick của bot chỉ chạy ở một máy; mở Zalo web (hoặc một bot khác) bằng cùng nick ở chỗ khác sẽ đá bot ra và phải quét QR lại. Nick khác trên cùng máy không ảnh hưởng.

## Yêu cầu máy

- mac 13 trở lên, hoặc Windows 10 trở lên.
- Windows: cài Python từ python.org; **không dùng Python từ Microsoft Store** (bot tắt đột ngột sẽ để sót tiến trình con).
- Python 3.13 (từ 3.11 vẫn qua được bước kiểm cài).
- Google Chrome (bản thật).
- Claude Code đã cài và đã đăng nhập bằng gói Claude của bạn (`claude auth status`).

## Cài

Làm theo `CAI-DAT.md`. Cách nhanh: mở Claude Code trong thư mục này và bảo "Cài ZaloBot trong thư mục này theo CAI-DAT.md".

## Chạy và tắt

Lệnh dưới đây cho mac; trên Windows thay `.venv/bin/python` bằng `.venv\Scripts\python`.

| Biểu tượng | Bấm vào thì |
|---|---|
| `ZaloBot` | đưa tab Zalo của bot lên trước |
| `Zalo Quản lý` | mở trang quản lý (một tab trong Chrome của bot, không dùng trình duyệt của bạn) |

- Bot chưa chạy thì bấm biểu tượng nào bot cũng tự bật.
- **Đóng cửa sổ Chrome của bot không tắt bot:** bot tự mở lại cửa sổ ở dạng thu nhỏ và vẫn nghe tin. Muốn xem lại thì bấm một trong hai biểu tượng. Muốn tắt hẳn thì dùng `--tat` (Windows: `ZaloBot-Tat.bat`). Chrome vừa mở đã đóng liên tiếp (quá 3 lần trong 10 phút) thì bot dừng tự mở lại: tắt bot rồi bật lại.
- Biểu tượng do agent cài tạo sẵn. mac: trong Applications của bạn (`~/Applications`, không phải Desktop; Launchpad hoặc Spotlight). Windows: trên Desktop.
- Tạo lại biểu tượng (khi chuyển thư mục hoặc lỡ xoá): `.venv/bin/python run.py --tao-loi-tat`.
- Tắt bot: `.venv/bin/python run.py --tat` (Windows: bấm đúp `ZaloBot-Tat.bat` trong thư mục dự án). Nút **Dừng khẩn cấp** trên web chỉ làm bot ngừng gửi, không tắt bot.
- Bật bằng lệnh: `.venv/bin/python run.py --bat-nen` (chạy nền, đóng terminal vẫn chạy). Link dự phòng cho trình duyệt khác: `.venv/bin/python run.py --web-link` (link dùng một lần).
- Phiên đăng nhập trang quản lý (cookie) nằm trong hồ sơ Chrome riêng của bot, cùng chỗ với phiên Zalo; ai mở được cửa sổ Chrome đó thì vào được trang quản lý.

## Cập nhật bản mới

1. Tắt bot.
2. Tải bản mới (`git pull`, hoặc giải nén đè lên thư mục cũ).
3. `.venv/bin/python -m pip install -r requirements.lock`
4. `.venv/bin/python run.py --kiem-cai tat-ca` (mọi dòng phải PASS), rồi bật lại bot.

Dữ liệu nằm ngoài thư mục dự án nên được giữ nguyên.

**Đã clone trước v0.10.2?** Từ v0.10.2 repo công khai làm lại lịch sử, nên `git pull` báo lỗi `refusing to merge unrelated histories`. Làm tay một lần:
1. Tắt bot (`run.py --tat`, Windows: `ZaloBot-Tat.bat`).
2. Tải `ZaloBot-<bản>.zip` và tệp `.sha256` ở trang Releases, đối sha256, giải vào thư mục mới cạnh thư mục cũ, đặt tên `ZaloBot-<bản>` (ví dụ `C:\ZaloBot\ZaloBot-0.11.2`). Thư mục cha phải ghi được.
3. Trong thư mục mới: tạo `.venv`, `pip install -r requirements.lock`, `run.py --kiem-cai tat-ca` (mọi dòng PASS), `run.py --tao-loi-tat` (biểu tượng trỏ sang bản mới), rồi bật bot.
4. Dữ liệu nằm ngoài thư mục dự án nên giữ nguyên. Thư mục cũ xoá được khi bản mới chạy ổn.

Từ lần sau dùng nút Cập nhật trên trang (xem `CAI-DAT.md` mục 2d).

## Đổi cấu hình bằng lời (chat với agent)

Hai chỗ nói được, cùng một bộ việc: đổi nơi nghe, phiên, quyền, model, vai, cách nói, tệp luật.

- **Ô chat trên trang quản lý:** nút bong bóng ở thanh bên.
- **Chat riêng với nick bot trên Zalo:** chỉ tài khoản admin. Trước hết bật **Nghe** cho chat riêng đó ở màn Nhóm. Tin trích dẫn hoặc chuyển tiếp không dùng để đổi cấu hình: gõ trực tiếp.

Bot làm ngay rồi báo lại. Mỗi thay đổi có số trong **Lịch sử thay đổi**; hoàn tác bằng nút trên web hoặc nhắn `Hoàn tác <số>`. Đổi admin và bật Toàn quyền máy chỉ làm tay.

## Trợ lý toàn quyền máy (ô chat web)

Từ v0.10.0, trợ lý ở ô chat trên trang quản lý (nút bong bóng) có **toàn quyền máy** khi công tắc ở **Cài đặt** đang bật (mặc định bật): được dùng Bash, sửa mọi tệp và mạng trên máy chạy bot, làm việc trong thư mục `<dữ liệu>/tuy-bien/`. Chat Zalo (nhóm, chat riêng admin) **không đổi**: vẫn quyền hẹp.

- **Làm được gì:** chỉnh giao diện trang quản lý (chép tệp gốc vào `tuy-bien/web/` rồi sửa; trang phục vụ tệp ở đây trước bản gốc), chạy lệnh và sửa tệp khi admin nhờ.
- **Hoàn tác:** trước mỗi lô, máy chụp `tuy-bien/` và `luat/` vào `tuy-bien/luu-tru/` (giữ 30 bản). Lô nào làm khác đi thì có một dòng trong **Lịch sử thay đổi** kèm nút Hoàn tác (chỉ hoàn tác được khi chưa đổi tiếp). Cơ sở dữ liệu **không** được chụp.
- **Rủi ro:** (1) khi trợ lý đọc tin nhóm hay tệp, nội dung đó có thể chứa lời dụ làm bậy; (2) sửa cơ sở dữ liệu bằng Bash thì **không hoàn tác được**; (3) ai có phiên đăng nhập trang quản lý là có quyền máy qua ô chat này.
- **Tắt:** công tắc ở màn Cài đặt (đổi công tắc được ghi vào Lịch sử và mở phiên chat mới). Tắt thì ô chat trở lại quyền hẹp như v0.9.0.
- **Giao diện tuỳ biến hỏng, không mở được trang:** tắt bot rồi chạy `python run.py --khoi-phuc`. Lệnh dời `tuy-bien/web/` sang `tuy-bien/luu-tru/<giờ>-khoi-phuc/` (không xoá), in ra đã dời gì; không đổi công tắc, luật, cơ sở dữ liệu.

## Luật của bot (không bắt buộc)

Chưa có bộ luật thì bot làm theo ô Vai của từng nhóm. Muốn dùng bộ luật: chép khuôn trong `mau-luat/`, điền nội dung, nén `.zip` rồi vào màn **Luật** bấm Nhập (hoặc đặt tệp vào thư mục `luat/` trong thư mục dữ liệu).

1. Mỗi nơi bot nghe cần một thẻ `luat/the/<mã nhóm>.md`; tin riêng dùng chung `the/rieng.md`. Đã có bộ luật mà nơi đó chưa có thẻ thì không bật Nghe được.
2. Kiểm trước khi nhập: `python run.py --kiem-luat <thư mục>`.
3. Bộ có lỗi thì bot giữ bản đọc tốt gần nhất và ghi lỗi vào Nhật ký.
4. Ngưỡng độ dài sửa trong `cau-hinh-luat.json` ở thư mục dữ liệu (`tran_ban_doc`, `tran_luat_cung`).
5. Luật của một nơi đổi hoặc bị gỡ thì lô kế tiếp ở đó bắt đầu phiên mới (bot quên ngữ cảnh phiên cũ, giống nút Làm mới).

## Dữ liệu ở đâu, xoá thế nào

- mac: `~/Library/Application Support/ZaloBot`
- Windows: `%LOCALAPPDATA%\ZaloBot`

Trong đó có tin nhắn đã lưu, tệp tải về, cài đặt, và hồ sơ Chrome riêng của bot (đang đăng nhập Zalo). Xoá sạch: tắt bot, xoá thư mục trên, xoá hai biểu tượng (`ZaloBot`, `Zalo Quản lý`), rồi xoá thư mục dự án.

## Những gì Claude Code giữ ngoài thư mục dữ liệu

- **Transcript:** Claude Code tự lưu nội dung các phiên (có tin nhắn bot đã đưa cho Claude) trong thư mục `~/.claude/projects/` của bạn. Bot không xoá các tệp này; xoá thư mục dữ liệu cũng không xoá chúng. Muốn xoá thì xoá các thư mục con có tên chứa `ZaloBot`.
- **Cờ tin cậy thư mục:** khi bạn bấm "Xem trực tiếp" trên web, bot ghi cờ tin cậy cho đúng thư mục của nhóm đó vào `~/.claude.json` của bạn (cách AGS làm), để phiên không dừng ở hộp hỏi tin cậy.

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

## Cho người sửa mã

Chạy test: `.venv/bin/python -m pytest tests`.
