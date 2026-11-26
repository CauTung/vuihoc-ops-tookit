# Project Guide for AGY App (`vuihoc-ops-toolkit`)

## 0. Onboarding / Setup khi user mới mở dự án
Khi user nhắn muốn **setup / cài đặt / kiểm tra môi trường** (ví dụ: *"setup dự án giúp mình"*, *"kiểm tra xem chạy được chưa"*):
1. Chạy `node scripts/doctor.js` để kiểm tra Node (>= 20), Python 3 (`python3` hoặc `python`), và khởi tạo sẵn `tmp/`, `output/`, `logs/`.
2. Gọi `list_plugin_accounts` kiểm tra trạng thái **`gsheets`** (bắt buộc cho Rating → Sheet) và **`gdrive`** (cần khi gửi file `.pptx` mẫu qua link Google Drive):
   - Nếu chưa cài: dùng `search_marketplace` tìm `gsheets` / `gdrive` để hiện thẻ cài đặt ngay trong chat.
   - Nếu đã cài nhưng chưa đăng nhập: chạy `gsheets --version` / `gdrive --version` hoặc hướng dẫn user bấm **Sign in** trên thẻ `<plugin-card>` (hoặc vào **Skills & Customizations → Plugins Manager**).
3. Kiểm tra MCP **`chrome-devtools-mcp` (chế độ profile riêng mặc định, KHÔNG dùng `--auto-connect`)**:
   - Mở `https://survey.vuihoc.vn/survey-lesson` và `https://vuihoc.vn` trên Chrome profile của MCP; nếu chưa đăng nhập thì mời user đăng nhập **1 lần đầu** (cookie lưu bền vững, không popup *Allow remote debugging*).

## Quy tắc an toàn bắt buộc
- **Chỉ đọc `https://survey.vuihoc.vn` và `https://vuihoc.vn`:** Chỉ gọi API đọc dữ liệu (`SurveyLessons`, `list-question`), tuyệt đối không gửi mutation, không bấm nộp bài/sửa/xóa/tạo/xuất trên web.
- **Bảo mật bí mật:** Tuyệt đối không in `access_token`, `token_user`, cookie hoặc mật khẩu ra màn hình, file log (`logs/`), hay commit vào git.
- **Dùng `tmp/` trong repo (cross-platform):** Luôn lưu file tạm vào `tmp/` (đã `.gitignore`), không dùng `/tmp/` để chạy mượt trên cả Windows, macOS và Linux. Dùng `python3` (hoặc `python` trên Windows nếu không có `python3`).
- **Ghi Google Sheet hẹp nhất có thể:** Chỉ dùng `gsheets mutate batch` ghi đúng các ô `RAW!L<rowNumber>` cần điền; không ghi đè toàn bảng.
- **Debug từ xa:** Khi có lỗi chạy tool, kiểm tra ngay `logs/pptx-builder.log` và `logs/rating-sync.log` (thư mục `logs/` đã `.gitignore`).

## 1. Cập nhật Rating vào Google Sheet (`RATING DUO TOÁN`)
- **Spreadsheet ID:** `1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4` (tab `RAW`).
- **Công thức:** Trung bình cộng đơn giản `ratingAverage` các lớp trong nhóm (tái sử dụng `apps/rating-ext/lib/calculator.js`).
- **Quy trình thực hiện khi user yêu cầu cập nhật rating (hoặc chạy qua `/schedule`):**
  1. Đọc tab `RAW`: `gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > tmp/raw.json`
  2. Lập kế hoạch các dòng thiếu `TB`: `node apps/rating-sync/src/cli.js plan --sheet tmp/raw.json --out tmp/plan.json`
  3. Từ `chrome-devtools-mcp` đã đăng nhập `survey.vuihoc.vn`, đọc JSON `SurveyLessons` cho khoảng `plan.dateRange` (`$gte: "<minIso> 00:00"`, `$lte: "<maxIso> 23:59"`, `limit: 500`, lặp `page` từ 1) và lưu ra `tmp/lessons.json`.
  4. Tạo batch & xem bảng preview: `node apps/rating-sync/src/cli.js build-batch --plan tmp/plan.json --lessons tmp/lessons.json --out tmp/batch.json`
  5. **Bảo vệ cảnh báo:** Mặc định các dòng có cảnh báo (`THIẾU_LỚP`, `NHIỀU_BUỔI`, `KHÔNG_CÓ_DỮ_LIỆU`) được giữ lại không ghi. Hiển thị bảng `previewTable` cho user kiểm tra; chỉ chạy lại với `--include-warnings` khi user xác nhận muốn ghi các dòng có cảnh báo.
  6. Ghi Sheet: `gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f tmp/batch.json`.

## 2. Lắp câu hỏi từ `vuihoc.vn` vào PowerPoint mẫu
- **Quy trình thực hiện khi user gửi link bài luyện tập (`.../luyen-tap-<id>`) và file `.pptx` mẫu (hoặc link Google Drive):**
  1. Lấy `practiceId` bằng `python3 apps/pptx-builder/src/cli.py parse-url "<url>"` (hoặc `python` trên Windows).
  2. Nếu file mẫu là link Google Drive (`https://docs.google.com/presentation/d/<FILE_ID>/...`): tải về bằng `gdrive readonly download <FILE_ID> --out tmp/template.pptx`.
  3. Từ `chrome-devtools-mcp` đã đăng nhập `https://vuihoc.vn`, đọc JSON từ `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<practiceId>` (dùng `token_user` trong cookie làm Bearer token + header `send-from: WEB`) và lưu ra `tmp/questions.json`.
  4. Chạy `python3 apps/pptx-builder/src/cli.py build --template tmp/template.pptx --questions tmp/questions.json --out output/<ten_file>.pptx` (nếu user có gửi kèm danh sách đáp án đúng thì truyền thêm `--correct-answers "<chuỗi hoặc file>"`).
  5. Trả về đường dẫn file `.pptx` trong `output/` kèm báo cáo cảnh báo (`CÓ_LATEX` nếu có). Nếu không truyền `--correct-answers`, dấu tích xanh đã được đặt sẵn ở vùng chờ ngoài 4 ô đáp án để user mở file kéo vào đúng đáp án nhanh chóng.
