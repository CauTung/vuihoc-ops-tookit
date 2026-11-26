# vuihoc-ops-toolkit

Monorepo công cụ hỗ trợ vận hành Vuihoc (chạy trên Windows / macOS / Linux, không phụ thuộc thư viện npm/pip ngoài):

| Module | Đường dẫn | Mô tả | Trạng thái |
|---|---|---|---|
| Rating Extension | `apps/rating-ext` | Chrome Extension (MV3) tính TB rating nhóm lớp từ `survey.vuihoc.vn` | Đã hoàn thành MVP |
| Rating Sync (AGY) | `apps/rating-sync` | CLI đọc Sheet `RAW`, in bảng preview, bảo vệ cảnh báo & ghi qua `gsheets` CLI | Đã hoàn thành |
| PowerPoint Builder | `apps/pptx-builder` | Python 3 CLI lấy câu hỏi từ `vuihoc.vn` lắp vào `.pptx` mẫu (đặt dấu tích vùng chờ / `--correct-answers`, kiểm tra OOXML) | Đã hoàn thành |

## Tài liệu Spec & Quy tắc Agent
- Spec: `docs/rating-ext-spec.md` | `docs/rating-sync-spec.md` | `docs/pptx-builder-spec.md`
- Quy trình chuẩn cho AGY App: `AGENTS.md`

---

## 1. Setup trên máy mới khi dùng AGY App

### Yêu cầu môi trường
- **Node.js** (>= 20, đã kiểm chứng trên v24; không cần `npm install`).
- **Python 3** (>= 3.9, chỉ dùng thư viện chuẩn, không cần `pip install`; Windows có thể dùng `python` thay `python3`).
- **Google Chrome** (nếu dùng thêm Chrome Extension `apps/rating-ext`).

### Các bước cài đặt trên AGY App
1. **Clone/tải repo** `vuihoc-ops-toolkit` về máy.
2. Mở **AGY App** → vào mục **Projects** → mở thư mục gốc `vuihoc-ops-toolkit` (AGY tự đọc `AGENTS.md`).
3. **Kiểm tra nhanh môi trường:**
   - Chat câu **"Setup dự án giúp mình"** (hoặc chạy `node scripts/doctor.js` để kiểm tra Node, Python và khởi tạo `tmp/`, `output/`, `logs/`).
4. **Cài & đăng nhập Plugins Google trong AGY App (`gsheets`, `gdrive`):**
   - Trong **Skills & Customizations → Plugins Manager**, bật và bấm **Sign in** Google cho **`gsheets`** (bắt buộc) và **`gdrive`** (cần khi dùng link Google Drive cho file `.pptx` mẫu).
5. **Cài MCP `chrome-devtools-mcp` chế độ profile riêng (không dùng `--auto-connect`):**
   - Trong cấu hình MCP của AGY App, dùng `npx -y chrome-devtools-mcp@latest` (giữ profile riêng mặc định, không gắn `--auto-connect` để tránh popup *Allow remote debugging* của Chrome 144+, đồng thời vẫn gọi được API JSON trực tiếp cực nhanh).
   - Đăng nhập **1 lần đầu** `https://survey.vuihoc.vn` và `https://vuihoc.vn` trong cửa sổ Chrome đó; cookie sẽ tự lưu cho các lần sau.
6. **Cấu hình Project-Level Settings (khuyến nghị):**
   - Trong **Browser Allowlist**, cho phép: `survey.vuihoc.vn`, `survey-api.vuihoc.vn`, `vuihoc.vn`, `api.vuihoc.vn`.

---

## 2. Cách dùng nhanh khi chat trên AGY App

- **Cập nhật Rating vào Sheet `RAW`:**
  - Nhắn: *"Cập nhật các dòng còn thiếu cột TB trong Google Sheet RATING DUO TOÁN"* (hoặc *"Tính rating ngày 16/11 và 17/11 vào sheet"*).
  - Tool sẽ in bảng preview; các dòng có cảnh báo (`THIẾU_LỚP`, `NHIỀU_BUỔI`) mặc định được giữ lại để bạn kiểm tra trước khi cho ghi.
  - **Đặt lịch chạy hàng ngày:** Gõ `/schedule` trong AGY App (ví dụ 22:00 mỗi ngày): *"Đọc Sheet RAW của RATING DUO TOÁN, tính và cập nhật các dòng trống TB không có cảnh báo; nếu có cảnh báo thì báo lại để mình duyệt."*
- **Lắp câu hỏi từ web vào PowerPoint mẫu:**
  - Gửi link bài luyện tập (`https://vuihoc.vn/.../luyen-tap-<id>`) + đường dẫn file `.pptx` mẫu (hoặc link Google Drive).
  - Có thể gửi kèm đáp án nếu biết trước, ví dụ: *"Lấy câu hỏi từ link ... lắp vào file ... (đáp án đúng: B,A,C,B,A,B,A,C,D)"*.
  - Nếu không gửi kèm đáp án, dấu tích xanh sẽ được đặt sẵn ở **vùng chờ ngoài 4 ô đáp án** (tránh đánh nhầm vào ô cũ) để bạn mở file trong `output/` kéo vào đúng đáp án.

---

## 3. Cách test & kiểm tra nghiệm thu

### A. Chạy kiểm tra môi trường & unit test toàn repo
```bash
node scripts/doctor.js
cd apps/rating-ext && node --test
cd apps/rating-sync && node --test
python3 -m unittest discover -s apps/pptx-builder/test -v
```
*(Trên Windows, thay `python3` bằng `python` nếu cần.)*

### B. Test PowerPoint (`apps/pptx-builder`) với file thật
1. Chạy `build` với file `.pptx` mẫu + JSON câu hỏi:
   ```bash
   python3 apps/pptx-builder/src/cli.py parse-url "https://vuihoc.vn/.../luyen-tap-84661"
   python3 apps/pptx-builder/src/cli.py build --template tmp/template.pptx --questions tmp/questions.json --out output/ket-qua.pptx
   ```
   *(Thêm `--correct-answers "B,A,C,..."` nếu muốn tool tự đặt dấu tích xanh.)*
2. Mở file `.pptx` kết quả trong `output/` bằng PowerPoint (hoặc Google Slides) kiểm tra `Câu 1..9` và `Câu hỏi phụ` (giữ nguyên):
   - Đúng đề, chữ in đậm, LaTeX cơ bản đã làm sạch (nếu có cảnh báo `CÓ_LATEX` thì rà kỹ công thức), ảnh đề/đáp án hiển thị đúng.
   - Bố cục 2 / 3 / 4 đáp án hợp lý; bật **Slide Show (F5)** kiểm tra đồng hồ đếm ngược, icon loa phát audio mới, và dấu tích xanh nằm ở lớp trên cùng.
   - *Ghi chú:* Ô trắng hình chữ nhật ở góc dưới bên phải (`Rectangle 1` / `Rectangle 12`) là khung chừa sẵn cho camera giáo viên trong file mẫu gốc.

### C. Test Chrome Extension (`apps/rating-ext`)
1. Vào `chrome://extensions/` → bật **Developer mode** → **Load unpacked** chọn `apps/rating-ext`.
2. Mở tab `https://survey.vuihoc.vn/survey-lesson` đã đăng nhập → dán 2 cột (`Ngày đánh giá`, `ID`) ngày 16–17/11/2026 → **Tính** (`4,53`, `4,60`, `4,65`, `4,68`) → **Copy cột TB**.

---

## 4. Xem log khi có lỗi (hỗ trợ debug qua TeamViewer)

Mọi log được lưu cục bộ tại `logs/` ở gốc repo (đã `.gitignore`, tự xoay vòng khi > 1MB, không chứa token/cookie):
- `logs/pptx-builder.log` — log phân tích URL, xử lý slide, cảnh báo `CÓ_LATEX`, kết quả kiểm tra OOXML và stacktrace lỗi.
- `logs/rating-sync.log` — log lập kế hoạch, cảnh báo `THIẾU_LỚP` / `NHIỀU_BUỔI` / `KHÔNG_CÓ_DỮ_LIỆU`, số ô ghi và stacktrace lỗi.
