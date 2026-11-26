# Rating Sync (`apps/rating-sync`)

Công cụ CLI hỗ trợ **AGY App** tự động đọc các dòng trống cột `TB` trên Google Sheet `RATING DUO TOÁN` (tab `RAW`), tính điểm từ dữ liệu `survey.vuihoc.vn`, xuất bảng preview, bảo vệ cảnh báo và ghi qua `gsheets mutate batch`.

## Quy trình chạy trong AGY App (dùng `tmp/` cross-platform)
1. Đọc Sheet `RAW`:
   ```bash
   gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > tmp/raw.json
   ```
2. Lọc các dòng chưa có cột `TB`:
   ```bash
   node apps/rating-sync/src/cli.js plan --sheet tmp/raw.json --out tmp/plan.json
   ```
3. Lấy dữ liệu `SurveyLessons` từ `https://survey-api.vuihoc.vn/graphql` cho khoảng `plan.dateRange` (`minIso 00:00` → `maxIso 23:59`) lưu ra `tmp/lessons.json`.
4. Tính `TB`, xem bảng preview & xuất `tmp/batch.json` (mặc định bỏ qua dòng có cảnh báo; thêm `--include-warnings` nếu muốn ghi cả dòng có cảnh báo):
   ```bash
   node apps/rating-sync/src/cli.js build-batch --plan tmp/plan.json --lessons tmp/lessons.json --out tmp/batch.json
   ```
5. Ghi vào Google Sheet:
   ```bash
   gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f tmp/batch.json
   ```

## Chạy test
```bash
cd apps/rating-sync
node --test
```
