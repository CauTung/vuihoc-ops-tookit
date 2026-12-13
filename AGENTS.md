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
  3. Kiểm tra MCP **`chrome-devtools-mcp` (chế độ profile riêng mặc định, KHÔNG dùng `--auto-connect`)**:
     - Trên máy mới chưa đăng nhập: mở ở chế độ **có cửa sổ** (chưa bật `--headless`), mở `https://survey.vuihoc.vn/survey-lesson` và `https://vuihoc.vn` để client đăng nhập **1 lần đầu**.
     - Sau khi xác nhận cả 2 trang đã đăng nhập thành công: bật `"--headless"` trong `~/.gemini/config/mcp_config.json` để trình duyệt chạy ngầm không chiếm màn hình (nếu sau này hết phiên đăng nhập thì tạm bỏ `--headless` để đăng nhập lại rồi bật lại).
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
  2. Lập kế hoạch các dòng thiếu `TB` (mặc định quét **14 ngày gần nhất** để tránh kéo dữ liệu cũ nhiều tháng; truyền `--from`/`--to` hoặc `--all-dates` khi client yêu cầu rõ): `node apps/rating-sync/src/cli.js plan --sheet tmp/raw.json --out tmp/plan.json`
  3. Từ `chrome-devtools-mcp` đã đăng nhập `survey.vuihoc.vn`, đọc JSON `SurveyLessons` cho khoảng `plan.dateRange` (`$gte: "<minIso> 00:00"`, `$lte: "<maxIso> 23:59"`, `limit: 500`, lặp `page` từ 1) và lưu ra `tmp/lessons.json`.
  4. Tạo batch & lấy bảng xem trước: `node apps/rating-sync/src/cli.js build-batch --plan tmp/plan.json --lessons tmp/lessons.json --out tmp/batch.json`
  5. **Bước Review bắt buộc:** Hiển thị bảng `previewTable` cho client xem trước (các dòng thiếu dữ liệu mặc định được giữ lại ở trạng thái `Tạm giữ lại`). **Dừng hỏi client xác nhận OK** (trừ khi đang chạy `/schedule` tự động cho các dòng `Sẵn sàng điền`, khi đó chỉ ghi dòng sạch và báo lại dòng bị giữ nếu có). Chỉ chạy lại với `--include-warnings` khi client đồng ý ghi cả dòng có lưu ý.
  6. Ghi Sheet: `gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f tmp/batch.json`, sau đó báo ngắn gọn số dòng đã điền và các dòng đang giữ lại.

## 2. Lắp câu hỏi từ `vuihoc.vn` vào PowerPoint mẫu
- **Quy trình thực hiện khi client gửi link bài luyện tập (`.../luyen-tap-<id>`) và file `.pptx` mẫu (hoặc link Google Drive):**
  1. Lấy `practiceId` bằng `python3 apps/pptx-builder/src/cli.py parse-url "<url>"` (hoặc `python` trên Windows).
  2. Nếu file mẫu là link Google Drive (`https://docs.google.com/presentation/d/<FILE_ID>/...`): kiểm tra nếu `tmp/templates/<FILE_ID>.pptx` đã tồn tại (và client không nhắn *"tải lại mẫu"*) thì dùng lại luôn để bỏ qua bước tải 62+ MB; nếu chưa có (hoặc client yêu cầu tải lại) thì tải về bằng `gdrive readonly download <FILE_ID> --out tmp/templates/<FILE_ID>.pptx`. Dùng đường dẫn này cho `--template` ở bước `preview` và `build`.
  3. Từ `chrome-devtools-mcp` đã đăng nhập `https://vuihoc.vn`, đọc JSON từ `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<practiceId>` (dùng `token_user` trong cookie làm Bearer token + header `send-from: WEB`) và lưu ra `tmp/questions.json`.
  4. **Lấy & tự kiểm chứng đáp án trước khi trình Review (trừ khi client yêu cầu giữ nguyên vị trí dấu tích gốc):**
     - Chạy `python3 apps/pptx-builder/src/cli.py answer-key --questions tmp/questions.json --json --download-media tmp/media` để lấy đề bài đầy đủ (`question_rich`), các phương án A–D, đáp án hệ thống (`is_true` nếu có trong dữ liệu), lời giải và ảnh/audio trong `tmp/media/`.
     - **Bắt buộc tự giải độc lập & kiểm chứng từng câu** (`Câu 1` → `Câu 9`, và `Câu 10` nếu có `--include-q10`), bao gồm mở trực tiếp file ảnh / file audio bằng `read_file` để nhìn ảnh và nghe audio:
       - Nếu hệ thống **có** sẵn `is_true`: đối chiếu từng câu (`✅ Đúng`, `❌ Nghi sai: hệ thống chọn X, đúng nên là Y`, hoặc `⚠️ Cần kiểm tra thêm`).
       - Nếu hệ thống **ẩn** `is_true` (ví dụ tài khoản đang làm dở bài): tự giải đề xuất đáp án từng câu (`🤖 Đề xuất`) để người dùng chỉ cần rà soát nhanh và xác nhận.
  5. **Bước Review bắt buộc trước khi tạo slide:** Chạy `python3 apps/pptx-builder/src/cli.py preview --template <template_path> --questions tmp/questions.json --correct-answers "<đáp_án_đã_kiểm_chứng>"` (hoặc bỏ `--correct-answers` nếu client yêu cầu giữ vị trí mẫu; thêm `--include-q10` nếu client đã nêu). Trình bày gộp gọn gàng trong **1 lần Review**:
     - Tóm tắt ngắn gọn: số câu sẽ lắp (`Câu 1` → `Câu 9`), mặc định giữ nguyên `Câu hỏi phụ`, kết quả kiểm tra đáp án (bao nhiêu câu `✅ Đúng`, nổi bật ngay câu `❌ Nghi sai` / `⚠️ Cần kiểm tra thêm` nếu có), và danh sách đáp án sẽ dùng để đánh dấu tích xanh + tự bổ sung âm thanh cho Câu 5 / `Look and choose`.
     - Bảng `previewTable` kèm cột/ghi chú kiểm tra đáp án dễ nhìn (không lộ tên file `.xml` hay mã lỗi code).
     - Hỏi client **1 câu chốt ngắn gọn**: *"Bạn kiểm tra bảng và đáp án trên ổn chưa? Nhắn **OK** để mình tạo file PowerPoint (đánh sẵn dấu tích xanh + âm thanh câu 5), hoặc nhắn câu cần chỉnh lại (ví dụ: `OK, sửa câu 3 thành B`) nhé!"* (Chỉ bỏ qua bước hỏi nếu client nói rõ *"tạo luôn không cần hỏi"*.)
  6. Sau khi client xác nhận OK (hoặc kèm câu cần sửa), lưu kết quả vào thư mục theo ngày (`output/<YYYY-MM-DD>/<ten_file>.pptx`) bằng `python3 apps/pptx-builder/src/cli.py build --template <template_path> --questions tmp/questions.json --out output/<YYYY-MM-DD>/<ten_file>.pptx --correct-answers "<đáp_án_đã_chốt>" --open-folder` (thêm `--include-q10` nếu có).
  7. Trả về **đầy đủ 3 thông tin vị trí**: link mở thẳng file PowerPoint, link mở thư mục ngày `output/<YYYY-MM-DD>/`, và đường dẫn đầy đủ trên máy (cửa sổ thư mục cũng đã được bật sẵn trỏ đúng file), kèm 2 dòng nhắc ngắn (nếu câu nào giữ vị trí mẫu thì nhắc mở PowerPoint kéo dấu tích vào đáp án; nếu có câu công thức toán/ảnh/âm thanh thì nhắc lướt qua trên slide).

## 2b. Xem & kiểm chứng đáp án đúng/sai của bài luyện tập (chỉ đọc, không nộp bài)
- Khi client gửi link `.../luyen-tap-<id>` để xem đáp án hệ thống đang cài đặt là gì, **và/hoặc hỏi các đáp án đó đã đúng thật chưa** (không cần PowerPoint):
  1. Lấy `practiceId`, đọc `list-question` qua `chrome-devtools-mcp` đã đăng nhập như mục 2, lưu vào `tmp/questions.json`. Tuyệt đối chỉ đọc, không bấm nộp bài, không lưu mật khẩu.
  2. Chạy `python apps/pptx-builder/src/cli.py answer-key --questions tmp/questions.json --json --download-media tmp/media` để lấy đầy đủ đề bài (có giữ định dạng in đậm/gạch chân), tất cả phương án A–D, đáp án hệ thống đang gắn (`is_true`), lời giải hệ thống, và tự động tải ảnh/audio của câu hỏi & đáp án về `tmp/media/`.
  3. **Bắt buộc tự giải độc lập & kiểm chứng từng câu** (không tin mù quáng đáp án hệ thống):
     - Với câu chữ/toán/tiếng Việt/tiếng Anh: tự tính toán, đọc đoạn văn, kiểm tra từ in đậm (`question_rich`) và đối chiếu với đáp án hệ thống.
     - Với câu có ảnh hoặc âm thanh (`local_path` trong `tmp/media/`): mở trực tiếp file ảnh / file audio bằng công cụ đọc file (`read_file`) để **nhìn ảnh** và **nghe audio** rồi kiểm chứng đáp án hệ thống.
     - Với câu cần ngữ cảnh ngoài bài (vd: *"Từ khóa bí ẩn"* của chuỗi sự kiện không có gợi ý trong đề): ghi rõ `⚠️ Cần kiểm tra thêm` và nêu ngắn gọn lý do, không đoán bừa.
  4. Trả lời client gọn gàng, không dùng từ kỹ thuật:
     - **Tóm tắt nhanh** ở đầu: bài có bao nhiêu câu, mấy câu **Đúng**, mấy câu **Nghi sai / Sai** (nêu nổi bật ngay câu sai nếu có: hệ thống đang chọn gì vs đáp án đúng nên là gì), mấy câu **Cần kiểm tra thêm**.
     - **Bảng đối chiếu** gồm 4 cột: `Câu | Đáp án hệ thống | Kiểm tra | Ghi chú / Giải thích` (dùng ký hiệu `✅ Đúng`, `❌ Nghi sai`, `⚠️ Cần kiểm tra thêm`).
     - Dòng **Tổng hợp** ở cuối dạng `1 B, 2 A, ...` (đánh dấu rõ câu nào nghi sai hoặc cần kiểm tra thêm nếu có).

## 3. Tự động đẩy code khi có cập nhật tính năng
- Khi có thay đổi hoặc cập nhật tính năng/sửa lỗi trong mã nguồn hoặc tài liệu dự án:
  1. Chạy kiểm thử toàn bộ (`node --test apps/rating-ext/test/*.test.js apps/rating-sync/test/*.test.js` và `python3 -m unittest discover -s apps/pptx-builder/test -v`) để bảo đảm tất cả đều xanh.
  2. Kiểm tra `git status --short` — tuyệt đối không commit `tmp/`, `output/`, `logs/`, hay bất kỳ thông tin bí mật/token nào.
  3. Commit với thông điệp rõ ràng và `git push origin main` ngay sau khi kiểm thử đạt.
