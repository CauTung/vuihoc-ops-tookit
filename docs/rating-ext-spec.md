# Spec: `apps/rating-ext` — Tính TB Rating Nhóm Lớp

## 1. Mục tiêu & Phạm vi
Chrome Extension (Manifest V3, JavaScript thuần ES modules) đọc dữ liệu rating buổi học từ `survey.vuihoc.vn` (đã đăng nhập sẵn), tính điểm trung bình theo nhóm lớp mỗi ngày và xuất cột `TB` để dán vào tab `RAW` của Google Sheet `RATING DUO TOÁN`.
- Chỉ đọc dữ liệu qua GraphQL query (`SurveyLessons`); không mutation, không lưu token, không gửi token ngoài `survey-api.vuihoc.vn`.

## 2. Input / Output
- **Input (textarea):** Mỗi dòng 1 nhóm dạng `dd/mm/yyyy<TAB hoặc |>id1 + id2 + ...` (hỗ trợ dán trực tiếp 2 cột `Ngày đánh giá` và `ID` từ Google Sheets). Dòng trống được bỏ qua; dòng sai định dạng báo lỗi kèm số dòng.
- **API Fetch:** Suy ra khoảng `[minDate, maxDate]` từ input, gọi `POST https://survey-api.vuihoc.vn/graphql` một lần theo khoảng ngày (`$gte: "YYYY-MM-DD 00:00"`, `$lte: "YYYY-MM-DD 23:59"`), phân trang 1-based với `limit: 500` và khử trùng theo `id`.
- **Output:**
  - Bảng preview giữ đúng thứ tự dòng input: `Ngày | Nhóm ID | Điểm từng lớp | TB | Cảnh báo`.
  - Nút `Copy cột TB` copy từng dòng giá trị `TB` (mặc định dùng dấu phẩy thập phân `,` cho locale Việt, làm tròn half-up 2 chữ số thập phân). Dòng lỗi / không có dữ liệu để dòng trống để không lệch hàng khi dán vào Sheet.

## 3. Công thức & Xử lý Edge Case
- **TB nhóm:** Trung bình cộng đơn giản của điểm các lớp có dữ liệu trong nhóm: `(avg_1 + ... + avg_n) / n` (không dùng trọng số `ratingCount` hay `studentRating`).
- **Tính toán bằng float gốc, chỉ làm tròn khi hiển thị/copy** (ví dụ `4.525 → 4,53`, `4.675 → 4,68`).
- **Nhiều buổi trong cùng 1 ngày (`NHIỀU_BUỔI: <id>`):** Bỏ các buổi có `ratingAverage == null`, tính trung bình các buổi còn lại thành điểm của lớp đó trước khi tính TB nhóm và gắn cảnh báo.
- **Thiếu lớp hoặc toàn bộ buổi có `ratingAverage == null` (`THIẾU_LỚP: <id>`):** Vẫn tính TB trên các lớp còn lại và gắn cảnh báo.
- **Nhóm không còn lớp nào có điểm (`KHÔNG_CÓ_DỮ_LIỆU`):** Giá trị `TB` rỗng (`""`) và gắn cảnh báo.
