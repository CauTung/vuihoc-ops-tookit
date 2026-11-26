# PowerPoint Builder (`apps/pptx-builder`)

Công cụ Python 3 thuần thư viện chuẩn (0 dependency ngoài) lấy bộ câu hỏi từ bài luyện tập `vuihoc.vn` và lắp tự động **Câu 1 → Câu 9** vào file PowerPoint mẫu hàng tuần, giữ nguyên theme, đồng hồ đếm ngược, hiệu ứng và âm thanh của file gốc, đồng thời tự kiểm tra toàn vẹn OOXML sau khi xuất.

## Cách sử dụng
1. Lấy `practiceId` và API URL từ link bài luyện tập:
   ```bash
   python3 apps/pptx-builder/src/cli.py parse-url "https://vuihoc.vn/toan-lop-0/su-kien-bitu-phieu-luu-ki-1229/luyen-tap-84661"
   ```
2. Lưu JSON trả về từ `GET https://api.vuihoc.vn/api/v5/practice/list-question?practiceId=<ID>` ra `tmp/questions.json`.
3. Chạy bước **xem trước (`preview`)** để duyệt bảng đối chiếu slide, nội dung và cảnh báo trước khi xuất file:
   ```bash
   python3 apps/pptx-builder/src/cli.py preview \
     --template tmp/template.pptx \
     --questions tmp/questions.json
   ```
4. Sau khi rà soát OK, chạy lắp vào file `.pptx` mẫu (lưu kết quả theo thư mục ngày `output/YYYY-MM-DD/` — đã `.gitignore`):
   ```bash
   python3 apps/pptx-builder/src/cli.py build \
     --template tmp/template.pptx \
     --questions tmp/questions.json \
     --out output/2026-11-26/ket-qua.pptx \
     --open-folder
   ```
   - *(Tùy chọn)* Thêm `--correct-answers "B,A,C,B,A,B,A,C,D"` (hoặc `"1:B,2:A"` hoặc đường dẫn file) để tự đặt dấu tích xanh vào đúng đáp án. Nếu bỏ trống, dấu tích xanh giữ nguyên vị trí trên slide mẫu.
   - *(Tùy chọn)* Nếu bỏ qua `--out`, file mặc định lưu vào `output/<YYYY-MM-DD>/ket-qua.pptx`. Thêm `--open-folder` để bật cửa sổ thư mục trỏ đúng file sau khi xuất.
   - Mặc định chỉ cập nhật `Câu 1..9`, giữ nguyên `Câu 10` / `Câu hỏi phụ` trong mẫu (thêm `--include-q10` nếu muốn cập nhật cả câu 10).
   - Trên Windows dùng `python` nếu máy không có alias `python3`.

## Chạy test
```bash
python3 -m unittest discover -s apps/pptx-builder/test -v
```
