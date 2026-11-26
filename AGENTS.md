# Project Guide for AGY App (`vuihoc-ops-toolkit`)

## 0. Nguyên tắc giao tiếp với Client (Non-Tech First)
Người dùng là **vận hành / giáo vụ (không chuyên kỹ thuật)**, chỉ chat tự nhiên với AGY trên ứng dụng:
- **Không dùng từ ngữ kỹ thuật trong tin nhắn gửi client:** Tuyệt đối không nhắc tới `CLI`, `JSON`, `OOXML`, `XML`, `GraphQL`, `gsheets mutate batch`, `tmp/`, `practiceId`, `cli.py`, `integrity.ok`, hay tên file kỹ thuật `slide9.xml` khi trả lời client (mọi thao tác script chạy ngầm phía sau).
- **Trình bày Review gọn, dễ nhìn, hỏi 1 câu chốt rõ ràng:**
  - Dùng `previewTable` thân thiện (dạng bảng rõ ràng) kèm tóm tắt 2–3 gạch đầu dòng dễ hiểu.
  - Chỉ hỏi **1 câu xác nhận ngắn gọn** ở cuối (ví dụ: *"Bạn xem bảng trên ổn chưa? Nhắn **OK** để mình xuất file PowerPoint nhé!"* hoặc *"Bạn nhắn **OK** để mình điền các dòng Sẵn sàng vào Google Sheet nhé!"*).
- **Onboarding / Setup khi client nhắn "setup dự án giúp mình" / "kiểm tra xem chạy được chưa":**
  1. Ngầm chạy `node scripts/doctor.js` kiểm tra Node, Python và khởi tạo `tmp/`, `output/`, `logs/`.
  2. Gọi `list_plugin_accounts` kiểm tra **`gsheets`** và **`gdrive`**: nếu thiếu hoặc chưa đăng nhập thì hiện thẻ cài đặt / nút **Sign in** hướng dẫn client bấm 1 chạm.
  3. Kiểm tra MCP **`chrome-devtools-mcp` (chế độ profile riêng mặc định, KHÔNG dùng `--auto-connect`)**: mở `https://survey.vuihoc.vn/survey-lesson` và `https://vuihoc.vn`; nếu chưa đăng nhập thì mời client đăng nhập **1 lần đầu** trên cửa sổ Chrome đó.
  4. Báo lại kết quả cho client bằng checklist đơn giản ("Xanh / Cần làm thêm").

## Quy tắc an toàn bắt buộc
- **Chỉ đọc `https://survey.vuihoc.vn` và `https://vuihoc.vn`:** Chỉ gọi API đọc dữ liệu (`SurveyLessons`, `list-question`), tuyệt đối không gửi mutation, không bấm nộp bài/sửa/xóa/tạo/xuất trên web.
- **Bảo mật bí mật:** Tuyệt đối không in `access_token`, `token_user`, cookie hoặc mật khẩu ra màn hình, file log (`logs/`), hay commit vào git.
- **Dùng `tmp/` trong repo (cross-platform):** Luôn lưu file tạm vào `tmp/` (đã `.gitignore`), không dùng `/tmp/` để chạy mượt trên cả Windows, macOS và Linux. Dùng `python3` (hoặc `python` trên Windows nếu không có `python3`).
- **Ghi Google Sheet hẹp nhất có thể:** Chỉ dùng `gsheets mutate batch` ghi đúng các ô `RAW!L<rowNumber>` cần điền; không ghi đè toàn bảng.
- **Debug từ xa:** Khi có lỗi chạy tool, kiểm tra ngay `logs/pptx-builder.log` và `logs/rating-sync.log` (thư mục `logs/` đã `.gitignore`).

## 1. Cập nhật Rating vào Google Sheet (`RATING DUO TOÁN`)
- **Spreadsheet ID:** `1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4` (tab `RAW`).
- **Công thức:** Trung bình cộng đơn giản `ratingAverage` các lớp trong nhóm (tái sử dụng `apps/rating-ext/lib/calculator.js`).
- **Quy trình thực hiện khi client yêu cầu cập nhật rating (hoặc chạy qua `/schedule`):**
  1. Đọc tab `RAW`: `gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > tmp/raw.json`
  2. Lập kế hoạch các dòng thiếu `TB`: `node apps/rating-sync/src/cli.js plan --sheet tmp/raw.json --out tmp/plan.json`
  3. Từ `chrome-devtools-mcp` đã đăng nhập `survey.vuihoc.vn`, đọc JSON `SurveyLessons` cho khoảng `plan.dateRange` (`$gte: "<minIso> 00:00"`, `$lte: "<maxIso> 23:59"`, `limit: 500`, lặp `page` từ 1) và lưu ra `tmp/lessons.json`.
  4. Tạo batch & lấy bảng xem trước: `node apps/rating-sync/src/cli.js build-batch --plan tmp/plan.json --lessons tmp/lessons.json --out tmp/batch.json`
  5. **Bước Review bắt buộc:** Hiển thị bảng `previewTable` cho client xem trước (các dòng thiếu dữ liệu mặc định được giữ lại ở trạng thái `Tạm giữ lại`). **Dừng hỏi client xác nhận OK** (trừ khi đang chạy `/schedule` tự động cho các dòng `Sẵn sàng điền`, khi đó chỉ ghi dòng sạch và báo lại dòng bị giữ nếu có). Chỉ chạy lại với `--include-warnings` khi client đồng ý ghi cả dòng có lưu ý.
  6. Ghi Sheet: `gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f tmp/batch.json`, sau đó báo ngắn gọn số dòng đã điền và các dòng đang giữ lại.

## 2. Lắp câu hỏi từ `vuihoc.vn` vào PowerPoint mẫu
- **Quy trình thực hiện khi client gửi link bài luyện tập (`.../luyen-tap-<id>`) và file `.pptx` mẫu (hoặc link Google Drive):**
  1. Lấy `practiceId` bằng `python3 apps/pptx-builder/src/cli.py parse-url "<url>"` (hoặc `python` trên Windows).
  2. Nếu file mẫu là link Google Drive (`https://docs.google.com/presentation/d/<FILE_ID>/...`): tải về bằng `gdrive readonly download <FILE_ID> --out tmp/template.pptx`.
  3. Từ `chrome-devtools-mcp` đã đăng nhập `https://vuihoc.vn`, đọc JSON từ `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<practiceId>` (dùng `token_user` trong cookie làm Bearer token + header `send-from: WEB`) và lưu ra `tmp/questions.json`.
  4. **Bước Review bắt buộc trước khi tạo slide:** Chạy `python3 apps/pptx-builder/src/cli.py preview --template tmp/template.pptx --questions tmp/questions.json` (truyền thêm `--correct-answers` / `--include-q10` nếu client đã nêu). Trình bày cho client:
     - Tóm tắt ngắn gọn: số câu sẽ lắp (`Câu 1` → `Câu 9`), mặc định giữ nguyên `Câu hỏi phụ`, và dấu tích xanh đang để góc chờ hay đánh sẵn theo đáp án.
     - Bảng `previewTable` dễ nhìn (không lộ tên file `.xml` hay mã lỗi code).
     - Hỏi client: *"Bạn kiểm tra bảng trên ổn chưa? Nhắn **OK** để mình tạo file PowerPoint, hoặc nhắn kèm đáp án đúng nếu muốn đánh dấu tích sẵn (ví dụ: `OK, đáp án: B,A,C,...`)."* (Chỉ bỏ qua bước hỏi nếu client nói rõ *"tạo luôn không cần hỏi"*.)
  5. Sau khi client xác nhận OK, chạy `python3 apps/pptx-builder/src/cli.py build --template tmp/template.pptx --questions tmp/questions.json --out output/<ten_file>.pptx` (thêm `--correct-answers` / `--include-q10` theo xác nhận).
  6. Trả về link mở file trong `output/` một cách thân thiện kèm 2 dòng nhắc ngắn (nếu để góc chờ thì nhắc mở PowerPoint kéo dấu tích vào đáp án; nếu có câu công thức toán thì nhắc lướt qua công thức trên slide).
