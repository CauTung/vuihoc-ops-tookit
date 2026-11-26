# Spec: `apps/pptx-builder` — Lắp câu hỏi từ `vuihoc.vn` vào PowerPoint mẫu

## 1. Mục tiêu & Phạm vi
Công cụ CLI viết bằng **Python 3 thuần thư viện chuẩn** (`zipfile`, `xml.etree.ElementTree`, `html.parser`, `urllib.request`) đọc danh sách câu hỏi từ bài luyện tập trên `vuihoc.vn`, lắp tự động **Câu 1 → Câu 9** vào file `.pptx` mẫu hàng tuần và xuất file `.pptx` hoàn chỉnh vào `output/`.
- **Câu 10 / `"Câu hỏi phụ"`:** Giữ nguyên trên slide mẫu theo mặc định (có cờ `--include-q10` nếu cần ghi đè).
- **Bảo toàn file mẫu:** Chỉnh sửa trực tiếp OOXML trong gói `.pptx` để giữ nguyên 100% slide giới thiệu, ảnh nền, đồng hồ đếm ngược (`.wmv` hoặc animation), âm thanh `ding` và dấu tích xanh đáp án đúng.

## 2. Đầu vào & Đầu ra
- **Đầu vào:**
  1. File `.pptx` mẫu tuần (local path hoặc tải về từ Google Drive bằng `gdrive readonly download`).
  2. JSON câu hỏi lấy từ API chỉ đọc: `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<practiceId>` (đọc qua `chrome-devtools-mcp` trên phiên đã đăng nhập `vuihoc.vn`).
  3. *(Tùy chọn)* `--correct-answers`: chuỗi đáp án đúng (ví dụ `"B,A,C,B,A,B,A,C,D"` hoặc `"1:B,2:A"`) hoặc đường dẫn file chứa chuỗi/JSON đó.
- **Đầu ra:**
  1. `preview`: Bảng Markdown `previewTable` + thống kê cảnh báo (`CÓ_LATEX`, `MISSING_SLIDE`, `ANSWER_INDEX_OUT_OF_RANGE`, `TRUNCATED_ANSWERS`) để client review và xác nhận `OK` trước khi tạo file.
  2. `build`: File `.pptx` mới trong `output/` kèm kiểm tra toàn vẹn OOXML (`verify_pptx_integrity`).

## 3. Quy tắc ánh xạ, bố cục & kiểm tra toàn vẹn
- **Định vị slide & khung đề động:** Tìm động các slide có shape tiêu đề khớp `^Câu\s*([1-9])$`; tự đọc tọa độ khung bảng đề từ slide mẫu để căn chỉnh text/ảnh bên trong.
- **Nội dung đề bài:**
  - Parse `raw_content` / `content_text` giữ xuống dòng và từ in đậm (`<strong>`).
  - Làm sạch ký hiệu LaTeX phổ biến (`\times`, `\div`, `\frac`, `^2`, `\le`, `\ge`...) thành text đọc được và gắn cờ `[CÓ_LATEX]` trong báo cáo/log.
  - Hỗ trợ `>= 1` ảnh đề (`content_image`, `content_images`, `<img src="...">`): nếu có nhiều ảnh sẽ xếp song song gọn trong phần dưới khung đề.
  - Tự động giảm cỡ chữ (`32pt → 26pt → 22pt → 18pt`) khi đề bài dài.
- **Đáp án (2, 3 hoặc 4 đáp án; chữ hoặc ảnh):**
  - **4 đáp án:** Lưới 2×2 theo thứ tự cột (`answers[0]` Trái-Trên, `answers[1]` Trái-Dưới, `answers[2]` Phải-Trên, `answers[3]` Phải-Dưới).
  - **3 đáp án / 2 đáp án:** Xếp thẳng hàng dọc ở giữa vùng câu hỏi, xóa các khung đáp án thừa.
- **Dấu tích xanh (`image35.png`):**
  - Nếu có `--correct-answers` khớp số câu: đặt dấu tích xanh vào góc dưới-phải của đúng ô đáp án đó.
  - Nếu không truyền `--correct-answers`: đẩy dấu tích xanh ra **vùng chờ** bên ngoài các ô đáp án (`x=8750000, y=4120000`) để tránh đánh nhầm vào ô cũ.
  - Luôn đặt dấu tích xanh ở lớp trên cùng (`spTree`).
- **Audio (`file_audio`):** Thay `.mp3` mới nếu có; gỡ icon loa + `<p:audio>` trong `<p:timing>` nếu câu mới không có audio.
- **Tự kiểm tra toàn vẹn OOXML sau build:** Xác nhận 0 trùng `cNvPr id`, 0 `spTgt` mồ côi trong `<p:timing>`, 0 `r:embed`/`r:link` hỏng trước khi trả kết quả.
