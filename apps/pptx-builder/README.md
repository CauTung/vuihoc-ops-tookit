# PowerPoint Builder (`apps/pptx-builder`)

Công cụ Python 3 thuần thư viện chuẩn (0 dependency ngoài) lấy bộ câu hỏi từ bài luyện tập `vuihoc.vn` và lắp tự động **Câu 1 → Câu 9** vào file PowerPoint mẫu hàng tuần, giữ nguyên theme, đồng hồ đếm ngược, hiệu ứng và âm thanh của file gốc.

## Cách sử dụng
1. Lấy `practiceId` và API URL từ link bài luyện tập:
   ```bash
   python3 apps/pptx-builder/src/cli.py parse-url "https://vuihoc.vn/toan-lop-0/su-kien-bitu-phieu-luu-ki-1229/luyen-tap-84661"
   ```
2. Lưu JSON trả về từ `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<ID>` (đọc từ trình duyệt đã đăng nhập `vuihoc.vn`) ra file `/tmp/questions.json`.
3. Chạy lắp vào file `.pptx` mẫu (lưu kết quả vào `output/` — đã `.gitignore`):
   ```bash
   python3 apps/pptx-builder/src/cli.py build \
     --template /path/to/template.pptx \
     --questions /tmp/questions.json \
     --out output/ket-qua.pptx
   ```
   - Mặc định chỉ cập nhật `Câu 1..9`, giữ nguyên `Câu 10` / `Câu hỏi phụ` trong mẫu (thêm `--include-q10` nếu muốn cập nhật cả câu 10).
   - Sau khi xuất file, mở kiểm tra nhanh và kéo dấu tích xanh vào đúng đáp án của từng câu.

## Chạy test
```bash
python3 -m unittest discover -s apps/pptx-builder/test -v
```
