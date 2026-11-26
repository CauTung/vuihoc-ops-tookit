# Spec: `apps/pptx-builder` — Lắp câu hỏi từ `vuihoc.vn` vào PowerPoint mẫu

## 1. Mục tiêu & Phạm vi
Công cụ CLI viết bằng **Python 3 thuần thư viện chuẩn** (`zipfile`, `xml.etree.ElementTree`, `html.parser`, `urllib.request`) đọc danh sách câu hỏi từ bài luyện tập trên `vuihoc.vn`, lắp tự động **Câu 1 → Câu 9** vào file `.pptx` mẫu hàng tuần và xuất file `.pptx` hoàn chỉnh ra máy tính.
- **Câu 10 / `"Câu hỏi phụ"`:** Giữ nguyên trên slide mẫu theo mặc định (có cờ `--include-q10` nếu cần ghi đè).
- **Bảo toàn file mẫu:** Chỉnh sửa trực tiếp OOXML trong gói `.pptx` để giữ nguyên 100% slide giới thiệu, ảnh nền, đồng hồ đếm ngược (`.wmv` hoặc animation), âm thanh `ding` và dấu tích xanh đáp án đúng.

## 2. Đầu vào & Đầu ra
- **Đầu vào:**
  1. File `.pptx` mẫu tuần (local path hoặc tải về từ Google Drive bằng `gdrive readonly download`).
  2. JSON câu hỏi lấy từ API chỉ đọc: `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<practiceId>` (đọc trên phiên trình duyệt đã đăng nhập `vuihoc.vn`, header `authorization: Bearer <token_user>`, `send-from: WEB`).
- **Đầu ra:** File `.pptx` mới trên máy tính.

## 3. Quy tắc ánh xạ & bố cục
- **Định vị slide:** Tìm động các slide có shape tiêu đề khớp `^Câu\s*([1-9])$` (không phụ thuộc cứng vào số thứ tự slide như 9–11 hay 15–17).
- **Nội dung đề bài:**
  - Parse `raw_content` / `content_text` giữ xuống dòng và từ in đậm (`<strong>`).
  - Hỗ trợ ảnh đề (`content_image`, `content_images`, `<img src="...">` nhúng trong HTML): tải ảnh về, nhúng vào `ppt/media/`, đặt text ở phần trên khung đề và ảnh giữ nguyên tỷ lệ ở phần dưới khung đề.
  - Tự động giảm cỡ chữ (`32pt → 26pt → 22pt → 18pt`) khi đề bài dài (ví dụ đoạn đọc hiểu Tiếng Anh).
- **Đáp án (2, 3 hoặc 4 đáp án; chữ hoặc ảnh):**
  - **4 đáp án:** Lưới 2×2 theo thứ tự cột (`answers[0]` Trái-Trên, `answers[1]` Trái-Dưới, `answers[2]` Phải-Trên, `answers[3]` Phải-Dưới).
  - **3 đáp án:** Giữ 3 khung nền đầu (`image31..33.png`), xóa khung thứ 4, xếp thẳng hàng dọc ở giữa vùng câu hỏi.
  - **2 đáp án:** Giữ 2 khung nền đầu (`image31..32.png`), xóa khung 3 & 4, xếp dọc ở giữa.
  - Nếu slide mẫu tuần trước vốn chỉ có 3 khung đáp án hoặc là câu ảnh nhưng đề tuần mới có 4 đáp án chữ, tự khôi phục đủ 4 khung nền chuẩn và xóa ảnh đáp án cũ.
- **Audio (`file_audio`):**
  - Câu mới có `file_audio` và slide có icon loa: thay file `.mp3` mới vào relationship audio/media của icon loa.
  - Câu mới không có `file_audio` mà slide mẫu còn icon loa cũ: gỡ icon loa và node `<p:audio>` tương ứng trong `<p:timing>`.
- **Dấu tích xanh đáp án đúng (`image35.png`):** Giữ nguyên và đẩy lên lớp trên cùng (`spTree`) để user kéo thả nhanh khi rà lại.
