# Project Guide for AGY App (`vuihoc-ops-toolkit`)

## 0. Onboarding / Setup khi user mới mở dự án
Khi user nhắn muốn **setup / cài đặt / kiểm tra môi trường** (ví dụ: *"setup dự án giúp mình"*, *"kiểm tra xem chạy được chưa"*):
1. Kiểm tra `node -v` (>= 20) và `python3 --version`.
2. Gọi `list_plugin_accounts` kiểm tra trạng thái **`gsheets`** (bắt buộc cho Rating → Sheet) và **`gdrive`** (cần khi gửi file `.pptx` mẫu qua link Google Drive):
   - Nếu chưa cài: dùng `search_marketplace` tìm `gsheets` / `gdrive` để hiện thẻ cài đặt ngay trong chat.
   - Nếu đã cài nhưng chưa đăng nhập: chạy `gsheets --version` / `gdrive --version` hoặc hướng dẫn user bấm **Sign in** trên thẻ `<plugin-card>` (hoặc vào **Skills & Customizations → Plugins Manager** ở sidebar trái AGY App để Sign in bằng tài khoản Google có quyền truy cập Sheet/Drive).
3. Mở sẵn 2 trang `https://survey.vuihoc.vn/survey-lesson` và `https://vuihoc.vn` trong **Built-in Browser (side-panel)** để kiểm tra phiên đăng nhập; nếu chưa đăng nhập thì mời user đăng nhập 1 lần ngay trên tab side-panel đó (cookie được giữ lại cho các lần sau).

## Quy tắc an toàn bắt buộc
- **Chỉ đọc `https://survey.vuihoc.vn` và `https://vuihoc.vn`:** Chỉ gọi API đọc dữ liệu (`SurveyLessons`, `list-question`), tuyệt đối không gửi mutation, không bấm nộp bài/sửa/xóa/tạo/xuất trên web.
- **Bảo mật bí mật:** Tuyệt đối không in `access_token`, `token_user`, cookie hoặc mật khẩu ra màn hình hay commit vào git.
- **Ghi Google Sheet hẹp nhất có thể:** Chỉ dùng `gsheets mutate batch` ghi đúng các ô `RAW!L<rowNumber>` cần điền; không ghi đè toàn bảng.

## 1. Cập nhật Rating vào Google Sheet (`RATING DUO TOÁN`)
- **Spreadsheet ID:** `1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4` (tab `RAW`).
- **Công thức:** Trung bình cộng đơn giản `ratingAverage` các lớp trong nhóm (tái sử dụng `apps/rating-ext/lib/calculator.js`).
- **Quy trình thực hiện khi user yêu cầu cập nhật rating:**
  1. Đọc tab `RAW`: `gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > /tmp/raw.json`
  2. Lập kế hoạch các dòng thiếu `TB`: `node apps/rating-sync/src/cli.js plan --sheet /tmp/raw.json --out /tmp/plan.json`
  3. Lấy dữ liệu `SurveyLessons` từ trình duyệt đã đăng nhập `survey.vuihoc.vn` cho khoảng `plan.dateRange` (`$gte: "<minIso> 00:00"`, `$lte: "<maxIso> 23:59"`, `limit: 500`, lặp `page` từ 1) và lưu ra `/tmp/lessons.json`.
  4. Tạo batch: `node apps/rating-sync/src/cli.js build-batch --plan /tmp/plan.json --lessons /tmp/lessons.json --out /tmp/batch.json`
  5. Kiểm tra cảnh báo (`THIẾU_LỚP`, `NHIỀU_BUỔI`, `KHÔNG_CÓ_DỮ_LIỆU`) rồi chạy `gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f /tmp/batch.json`.

## 2. Lắp câu hỏi từ `vuihoc.vn` vào PowerPoint mẫu
- **Quy trình thực hiện khi user gửi link bài luyện tập (`.../luyen-tap-<id>`) và file `.pptx` mẫu (hoặc link Google Drive):**
  1. Lấy `practiceId` bằng `python3 apps/pptx-builder/src/cli.py parse-url "<url>"`.
  2. Nếu file mẫu là link Google Drive (`https://docs.google.com/presentation/d/<FILE_ID>/...`): tải về bằng `gdrive readonly download <FILE_ID> --out /tmp/template.pptx` (hoặc export nếu cần).
  3. Từ trình duyệt đã đăng nhập `https://vuihoc.vn`, đọc JSON từ `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<practiceId>` (dùng `token_user` trong cookie làm Bearer token + header `send-from: WEB`) và lưu ra `/tmp/questions.json`.
  4. Chạy `python3 apps/pptx-builder/src/cli.py build --template /tmp/template.pptx --questions /tmp/questions.json --out output/<ten_file>.pptx` (thư mục `output/` đã được `.gitignore`, không đẩy lên git).
  5. Trả về đường dẫn file `.pptx` trong `output/` cho user (nhắc user kiểm tra lại vị trí dấu tích xanh đáp án đúng trên các slide).
