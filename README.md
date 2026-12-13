# Trợ lý vận hành Vuihoc trên AGY App

Bạn **không cần biết kỹ thuật hay chạy câu lệnh nào** — mọi thao tác chỉ cần mở dự án này trong **AGY App** và **chat bình thường như nhắn tin**.

---

## 1. Bắt đầu lần đầu (chỉ làm 1 lần trên máy mới)

1. Mở **AGY App** → chọn mở thư mục **`vuihoc-ops-toolkit`**.
2. Nhắn vào khung chat:
   > **Setup dự án giúp mình**
3. Làm theo 2 bước AGY hướng dẫn trên màn hình:
   - Bấm **Sign in** kết nối tài khoản Google cho **`gsheets`** (để ghi Google Sheet) và **`gdrive`** (nếu có gửi link PowerPoint trên Google Drive).
   - Đăng nhập **1 lần đầu** vào `survey.vuihoc.vn` và `vuihoc.vn` trên cửa sổ Chrome mà AGY mở sẵn (lần sau không cần đăng nhập lại).

---

## 2. Cách sử dụng hằng ngày (chỉ cần chat)

### Việc 1: Tạo slide PowerPoint từ bài luyện tập `vuihoc.vn`
Bạn chỉ cần nhắn cho AGY:
> **Lắp câu hỏi từ link `https://vuihoc.vn/.../luyen-tap-84661` vào file mẫu `D:\TaiLieu\template.pptx` (hoặc link Google Drive)**

**AGY sẽ làm theo 2 bước an toàn:**
1. **Gửi bảng xem trước (Review) kèm kiểm tra đáp án:** AGY tự đọc đề, xem ảnh/nghe âm thanh từng câu để lấy & kiểm tra lại đáp án đúng/sai (báo ngay nếu phát hiện câu nào hệ thống cài nhầm), rồi hiện bảng tóm tắt `Câu 1 → Câu 9` cùng bộ đáp án đề xuất để bạn liếc qua trước.
2. **Bạn nhắn `OK` → AGY mới xuất file:**
   - Nhắn **`OK`**: Xuất file vào thư mục theo ngày **`output/YYYY-MM-DD/`**, tự đặt sẵn dấu tích xanh vào đúng ô và bổ sung luôn âm thanh đọc đáp án cho câu nhìn ảnh chọn từ (Câu 5 / `Look and choose`).
   - Nếu cần đổi câu nào, nhắn gọn: **`OK, sửa câu 3 thành B`** (hoặc gửi trọn bộ đáp án riêng như `OK, đáp án: B,A,C,...`).
   - Sau khi xuất xong, AGY báo rõ đường dẫn, gửi link mở file/thư mục và tự bật sẵn cửa sổ thư mục trỏ đúng file vừa tạo.
   - *(Mặc định luôn giữ nguyên slide **Câu hỏi phụ / Câu 10** trong file mẫu).*

---

### Việc 2: Điền cột `TB` trên Google Sheet `RATING DUO TOÁN`
Bạn chỉ cần nhắn cho AGY:
> **Cập nhật các dòng còn thiếu cột TB trong Google Sheet RATING DUO TOÁN**
*(Hoặc chỉ định ngày cụ thể: "Tính rating ngày 16/11 và 17/11 vào sheet")*

**AGY sẽ làm theo 2 bước an toàn:**
1. **Gửi bảng xem trước (Review):** Tính điểm từng lớp + `Điểm TB`. Những dòng nào bị thiếu dữ liệu lớp sẽ tự động gắn **`Tạm giữ lại`** để tránh ghi nhầm.
2. **Bạn nhắn `OK` → AGY mới ghi vào Sheet:** Chỉ điền đúng các ô `TB` đang trống, không làm ảnh hưởng các cột khác.

- **Đặt lịch tự động hằng ngày:** Gõ `/schedule` trong khung chat AGY (ví dụ 22:00 mỗi tối) với nội dung:
  > *Đọc Sheet RAW của RATING DUO TOÁN, tự điền các dòng trống TB có trạng thái Sẵn sàng; nếu có dòng bị Tạm giữ lại thì nhắn báo để mình duyệt.*

---

## 3. Lưu file kết quả & Hỗ trợ khi có lỗi

- **File PowerPoint xuất ra:** nằm gọn theo từng thư mục ngày trong `output/YYYY-MM-DD/` ngay trong dự án (không bị đẩy nhầm lên Git).
- **Nếu cần hỗ trợ từ xa (TeamViewer):** mọi nhật ký chạy được lưu tự động trong `logs/` để kỹ thuật mở xem và xử lý nhanh (không lưu mật khẩu hay token).

---

## 4. Phần dành cho Dev / Kỹ thuật (cấu trúc & kiểm thử)

| Module | Đường dẫn | Mô tả | Trạng thái |
|---|---|---|---|
| Rating Extension | `apps/rating-ext` | Chrome Extension (MV3) tính TB rating nhóm lớp từ `survey.vuihoc.vn` | Đã hoàn thành MVP |
| Rating Sync (AGY) | `apps/rating-sync` | Node CLI đọc Sheet `RAW`, in bảng preview, bảo vệ cảnh báo & ghi qua `gsheets` | Đã hoàn thành |
| PowerPoint Builder | `apps/pptx-builder` | Python 3 CLI (0 dependency ngoài) `preview` + `build` `.pptx` & kiểm tra OOXML | Đã hoàn thành |

- Tài liệu Spec: `docs/rating-ext-spec.md` | `docs/rating-sync-spec.md` | `docs/pptx-builder-spec.md`
- Quy trình Agent chuẩn: `AGENTS.md`

### Chạy kiểm tra môi trường & unit test
```bash
node scripts/doctor.js
cd apps/rating-ext && node --test
cd apps/rating-sync && node --test
python3 -m unittest discover -s apps/pptx-builder/test -v
```
*(Yêu cầu Node >= 20, Python >= 3.9; trên Windows dùng `python` nếu không có `python3`.)*

### Test nhanh PowerPoint Builder bằng CLI
```bash
python3 apps/pptx-builder/src/cli.py parse-url "https://vuihoc.vn/.../luyen-tap-84661"
python3 apps/pptx-builder/src/cli.py preview --template tmp/template.pptx --questions tmp/questions.json
python3 apps/pptx-builder/src/cli.py build --template tmp/template.pptx --questions tmp/questions.json --out output/ket-qua.pptx
```

### Load Chrome Extension (`apps/rating-ext`) nếu dùng thủ công
1. Vào `chrome://extensions/` → bật **Developer mode** → **Load unpacked** chọn `apps/rating-ext`.
2. Mở tab `https://survey.vuihoc.vn/survey-lesson` đã đăng nhập → dán 2 cột (`Ngày đánh giá`, `ID`) ngày 16–17/11/2026 → **Tính** (`4,53`, `4,60`, `4,65`, `4,68`) → **Copy cột TB**.
