# Spec: `apps/rating-sync` — Tự động điền cột TB vào Google Sheet qua `gsheets` CLI (AGY App)

## 1. Mục tiêu
Cho phép client chat trực tiếp trên **AGY App** (hoặc đặt lịch `/schedule`) để tự động:
1. Đọc các dòng còn thiếu cột `TB` trên tab `RAW` của Google Sheet `RATING DUO TOÁN` (`1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4`).
2. Lấy dữ liệu điểm từng lớp từ `survey.vuihoc.vn` (`SurveyLessons` GraphQL, chỉ đọc qua `chrome-devtools-mcp`).
3. Tính `TB` theo đúng công thức chuẩn trong `apps/rating-ext/lib/calculator.js` (trung bình cộng đơn giản).
4. In bảng preview rõ ràng, bảo vệ các dòng có cảnh báo, và ghi đúng các ô `RAW!L<row>` bằng `gsheets mutate batch`.

## 2. Quy trình phối hợp giữa AGY Agent và Script (cross-platform `tmp/`)
1. **Đọc Sheet:**
   `gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > tmp/raw.json`
2. **Lập kế hoạch các dòng cần điền:**
   `node apps/rating-sync/src/cli.js plan --sheet tmp/raw.json [--days 14 | --from YYYY-MM-DD --to YYYY-MM-DD | --all-dates] [--overwrite] --out tmp/plan.json`
   *(Mặc định quét 14 ngày gần nhất khi không truyền `--from`/`--to`/`--all-dates` để không tải thừa dữ liệu nhiều tháng trước.)*
3. **Lấy dữ liệu Survey (chỉ đọc):**
   - Agent gọi GraphQL `SurveyLessons` trên phiên đã đăng nhập `survey.vuihoc.vn` cho khoảng `[minIso 00:00, maxIso 23:59]` (`limit: 500`, lặp `page` từ 1) và lưu ra `tmp/lessons.json`.
4. **Tính toán, xem preview & xuất `batch.json`:**
   `node apps/rating-sync/src/cli.js build-batch --plan tmp/plan.json --lessons tmp/lessons.json --out tmp/batch.json [--include-warnings]`
   - In bảng preview (`Dòng | Ngày | Nhóm ID | Điểm từng lớp | TB | Cảnh báo`).
   - **Cơ chế bảo vệ cảnh báo:** Mặc định (`includeWarnings = false`), mọi dòng có cảnh báo (`THIẾU_LỚP`, `NHIỀU_BUỔI`, `KHÔNG_CÓ_DỮ_LIỆU`) bị giữ lại không đưa vào `batch.json` để tránh ghi sai số liệu tự động. Khi người dùng đã kiểm tra và xác nhận, chạy lại với `--include-warnings` để ghi các dòng còn thiếu lớp/nhiều buổi có giá trị `TB`.
5. **Ghi Sheet:**
   `gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f tmp/batch.json`

## 3. Ràng buộc
- Chỉ dùng `gsheets mutate batch` ghi đúng từng ô `RAW!L<rowNumber>` cần điền.
- Dùng thư mục `tmp/` trong repo (đã `.gitignore`) để chạy được đồng nhất trên Windows, macOS và Linux.
- Log mọi lần chạy và lỗi vào `logs/rating-sync.log` (không log token).
