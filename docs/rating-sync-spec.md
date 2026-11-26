# Spec: `apps/rating-sync` — Tự động điền cột TB vào Google Sheet qua `gsheets` CLI (AGY App)

## 1. Mục tiêu
Cho phép client chat trực tiếp trên **AGY App** (ví dụ: *"cập nhật rating vào sheet"*) để tự động:
1. Đọc các dòng còn thiếu cột `TB` trên tab `RAW` của Google Sheet `RATING DUO TOÁN` (`1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4`).
2. Lấy dữ liệu điểm từng lớp từ `survey.vuihoc.vn` (`SurveyLessons` GraphQL, chỉ đọc).
3. Tính `TB` theo đúng công thức chuẩn trong `apps/rating-ext/lib/calculator.js` (trung bình cộng đơn giản).
4. Tạo file batch và ghi thẳng vào các ô `RAW!L<row>` còn trống bằng `gsheets mutate batch`.

## 2. Quy trình phối hợp giữa AGY Agent và Script
1. **Đọc Sheet:**
   `gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > /tmp/raw.json`
2. **Lập kế hoạch các dòng cần điền:**
   `node apps/rating-sync/src/cli.js plan --sheet /tmp/raw.json [--from YYYY-MM-DD --to YYYY-MM-DD] [--overwrite]`
   - Quét từ dòng 2 trở đi: lấy các dòng có cột `Ngày đánh giá` (`C`, index 2, dạng `dd/mm/yyyy`) và cột `ID` (`D`, index 3), đồng thời cột `TB` (`L`, index 11) đang trống (hoặc mọi dòng nếu truyền `--overwrite`).
   - Hỗ trợ phân tách nhiều ID bằng `+` (ví dụ `922 + 924 + 926 + 929`, bỏ qua khoảng trắng thừa).
   - Trả JSON gồm `dateRange: { minIso, maxIso }` và danh sách `pendingRows: [{ rowNumber, date, isoDate, ids }]`.
3. **Lấy dữ liệu Survey (chỉ đọc):**
   - Agent dùng phiên đã đăng nhập `survey.vuihoc.vn` gọi GraphQL `SurveyLessons` đúng 1 lần cho khoảng `[minIso 00:00, maxIso 23:59]` (`limit: 500`, lặp `page` từ 1) và lưu ra `/tmp/lessons.json`.
4. **Tính toán & xuất `batch.json`:**
   `node apps/rating-sync/src/cli.js build-batch --plan /tmp/plan.json --lessons /tmp/lessons.json --out /tmp/batch.json`
   - Tái sử dụng `calculateAllGroups` từ `apps/rating-ext/lib/calculator.js`.
   - Với mỗi dòng có `average !== null`: tạo op `{"op": "write", "range": "RAW!L<rowNumber>", "data": [[<roundedFloat>]]}` (làm tròn 6 chữ số thập phân để giữ chính xác `4.525`, `4.675` mà không dính nhiễu IEEE-754; Google Sheet tự format hiển thị 2 chữ số).
   - Bỏ qua dòng `average === null` (`KHÔNG_CÓ_DỮ_LIỆU`) khỏi `batch.json` và in cảnh báo rõ (`THIẾU_LỚP`, `NHIỀU_BUỔI`, `KHÔNG_CÓ_DỮ_LIỆU`).
5. **Ghi Sheet:**
   `gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f /tmp/batch.json`

## 3. Ràng buộc
- Chỉ dùng `gsheets mutate batch` ghi đúng từng ô `RAW!L<rowNumber>` cần điền; tuyệt đối không ghi đè cả bảng để giữ nguyên công thức, format, dữ liệu các cột khác.
- Dữ liệu trên `survey.vuihoc.vn` chỉ đọc; không log token.
- Không cài thư viện npm ngoài; chạy bằng Node.js ES modules và `node --test`.
