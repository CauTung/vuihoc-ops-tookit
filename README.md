# vuihoc-ops-toolkit

Monorepo công cụ hỗ trợ vận hành Vuihoc (không phụ thuộc thư viện npm/pip ngoài):

| Module | Đường dẫn | Mô tả | Trạng thái |
|---|---|---|---|
| Rating Extension | `apps/rating-ext` | Chrome Extension (MV3) tính TB rating nhóm lớp từ `survey.vuihoc.vn` | Đã hoàn thành MVP |
| Rating Sync (AGY) | `apps/rating-sync` | CLI đọc Sheet `RAW`, tính TB & xuất batch ghi qua `gsheets` CLI | Đã hoàn thành MVP |
| PowerPoint Builder | `apps/pptx-builder` | Python 3 CLI lấy câu hỏi từ `vuihoc.vn` lắp vào file `.pptx` mẫu | Đã hoàn thành MVP |

## Tài liệu Spec & Quy tắc Agent
- Spec: `docs/rating-ext-spec.md` | `docs/rating-sync-spec.md` | `docs/pptx-builder-spec.md`
- Quy trình chuẩn cho AGY App: `AGENTS.md`

---

## 1. Setup trên máy mới khi dùng AGY App

### Yêu cầu môi trường
- **Node.js** (>= 20, đã kiểm chứng trên v24; chạy ES modules & `node --test`, không cần `npm install`).
- **Python 3** (chỉ dùng thư viện chuẩn, không cần `pip install`).
- **Google Chrome** (nếu dùng thêm Chrome Extension `apps/rating-ext`).

### Các bước cài đặt trên AGY App
1. **Clone/tải repo** `vuihoc-ops-toolkit` về máy.
2. Mở **AGY App** → vào mục **Projects** → mở thư mục gốc `vuihoc-ops-toolkit` (AGY sẽ tự đọc `AGENTS.md` để biết toàn bộ quy trình).
3. **Cài & đăng nhập Plugins Google trong AGY App (`gsheets`, `gdrive`):**
   - Cách nhanh nhất: Chat thẳng với AGY câu **"Setup dự án giúp mình"** — agent sẽ tự kiểm tra plugin và hiện thẻ cài đặt / nút **Sign in** ngay trong khung chat (theo quy trình ở `AGENTS.md`).
   - Hoặc tự bật thủ công: Mở mục **Skills & Customizations** (sidebar trái AGY App) → **Plugins Manager** → tìm và bật 2 plugin:
     - **`gsheets`** (bắt buộc để đọc/ghi Google Sheet `RATING DUO TOÁN`) → bấm **Sign in** bằng tài khoản Google có quyền sửa Sheet.
     - **`gdrive`** (cần nếu gửi file `.pptx` mẫu bằng link Google Drive) → bấm **Sign in** bằng tài khoản Google có quyền xem file mẫu.
4. **Đăng nhập trên Built-in Browser (side-panel) của AGY App:**
   - Trình duyệt tích hợp bên side-panel dùng profile cookie riêng, tự lưu phiên đăng nhập qua các lần tắt/mở lại AGY App và không hiện popup *Allow remote debugging*.
   - Lần đầu sử dụng, bảo AGY mở 2 trang `https://survey.vuihoc.vn` và `https://vuihoc.vn` (hoặc gõ `/browser`), đăng nhập sẵn 1 lần ngay trên tab side-panel đó. Các lần sau AGY sẽ dùng lại phiên đã lưu.
5. **Cấu hình Project-Level Settings (khuyến nghị):**
   - Trong **Browser Allowlist**, cho phép các domain: `survey.vuihoc.vn`, `survey-api.vuihoc.vn`, `vuihoc.vn`, `api.vuihoc.vn`.
   - Kiểm tra chính sách chạy lệnh (**Auto-Execution Policy**) phù hợp nếu muốn AGY chạy các lệnh đọc/build mượt mà hơn.

---

## 2. Cách dùng nhanh khi chat trên AGY App

Sau khi setup xong, chỉ cần mở Project `vuihoc-ops-toolkit` và nhắn tiếng Việt tự nhiên:
- **Cập nhật Rating vào Sheet `RAW`:**
  - Ví dụ: *"Cập nhật các dòng còn thiếu cột TB trong Google Sheet RATING DUO TOÁN"* hoặc *"Tính rating ngày 16/11 và 17/11 vào sheet"*.
  - Quy trình chi tiết xem tại `apps/rating-sync/README.md` và `AGENTS.md`.
- **Lắp câu hỏi từ web vào PowerPoint mẫu:**
  - Gửi kèm link bài luyện tập (`https://vuihoc.vn/.../luyen-tap-<id>`) + đường dẫn file `.pptx` mẫu trên máy (hoặc link Google Drive).
  - Ví dụ: *"Lấy câu hỏi từ link này lắp vào file pptx mẫu giúp mình"*.
  - File `.pptx` kết quả mặc định lưu vào thư mục `output/` trong repo (thư mục này đã được `.gitignore`, không bị đẩy lên git).
  - Quy trình chi tiết xem tại `apps/pptx-builder/README.md` và `AGENTS.md`.

---

## 3. Cách test & kiểm tra nghiệm thu

### A. Chạy unit test tự động (toàn repo)
```bash
cd apps/rating-ext && node --test
cd apps/rating-sync && node --test
python3 -m unittest discover -s apps/pptx-builder/test -v
```

### B. Test PowerPoint (`apps/pptx-builder`) với file thật
1. Chạy `build` với file `.pptx` mẫu + JSON câu hỏi:
   ```bash
   python3 apps/pptx-builder/src/cli.py parse-url "https://vuihoc.vn/.../luyen-tap-84661"
   python3 apps/pptx-builder/src/cli.py build --template /path/to/template.pptx --questions /tmp/questions.json --out /path/to/output.pptx
   ```
2. Mở file `.pptx` kết quả bằng PowerPoint (hoặc upload Google Slides) để kiểm tra các slide câu hỏi (`Câu 1..9` và `Câu hỏi phụ` giữ nguyên):
   - Đúng nội dung đề, chữ in đậm, xuống dòng và hình ảnh đính kèm (không còn ảnh đề cũ).
   - Bố cục tự điều chỉnh theo số đáp án (2 đáp án / 3 đáp án xếp dọc / 4 đáp án lưới 2×2).
   - Bật **Slide Show (F5)**: đồng hồ đếm ngược vẫn chạy, icon loa phát đúng audio mới (nếu câu có audio), và kéo **dấu tích xanh** (nằm ở lớp trên cùng) vào đúng đáp án của từng câu.
   - *Ghi chú giao diện slide:* Ô trắng hình chữ nhật ở góc dưới bên phải (`Rectangle 1` / `Rectangle 12`) là khung chừa sẵn cho camera/webcam giáo viên trong file mẫu gốc, tool giữ nguyên không chỉnh sửa.

### C. Test Chrome Extension (`apps/rating-ext`)
1. Vào `chrome://extensions/` → bật **Developer mode** → **Load unpacked** chọn thư mục `apps/rating-ext`.
2. Mở tab `https://survey.vuihoc.vn/survey-lesson` đã đăng nhập.
3. Copy 2 cột (`Ngày đánh giá`, `ID`) ngày `16/11/2026` và `17/11/2026` từ Sheet `RAW`, dán vào popup → bấm **Tính** (kỳ vọng ra `4,53`, `4,60`, `4,65`, `4,68` cho 4 nhóm mẫu) → bấm **Copy cột TB**.
