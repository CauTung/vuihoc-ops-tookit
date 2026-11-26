# Rating Extension (`apps/rating-ext`)

Chrome Extension (Manifest V3) tính điểm rating trung bình theo nhóm lớp từ `https://survey.vuihoc.vn`.

## Cách load unpacked vào Chrome
1. Mở Chrome và truy cập `chrome://extensions/`.
2. Bật **Developer mode** (góc trên bên phải).
3. Bấm **Load unpacked** và chọn thư mục `apps/rating-ext`.

## Cách sử dụng
1. Mở và đăng nhập `https://survey.vuihoc.vn` trên tab hiện tại.
2. Copy 2 cột (`Ngày đánh giá`, `ID`) từ tab `RAW` của Google Sheet `RATING DUO TOÁN` (hoặc nhập mỗi dòng `dd/mm/yyyy | 922 + 924 + 926 + 929`).
3. Mở popup extension, dán vào ô nhập và bấm **Tính**.
4. Kiểm tra bảng preview và cột cảnh báo (nếu có), sau đó bấm **Copy cột TB** và dán vào cột `TB` trên Google Sheet.
   - Checkbox **Dùng dấu phẩy thập phân** bật sẵn để khớp định dạng số của Google Sheet locale Việt Nam.

## Cách chạy unit test
Yêu cầu Node.js (đã kiểm tra trên Node v24):

```bash
cd apps/rating-ext
node --test
```
