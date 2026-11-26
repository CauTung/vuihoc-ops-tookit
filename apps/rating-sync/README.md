# Rating Sync (`apps/rating-sync`)

Công cụ CLI hỗ trợ **AGY App** tự động đọc các dòng trống cột `TB` trên Google Sheet `RATING DUO TOÁN` (tab `RAW`), tính điểm từ dữ liệu `survey.vuihoc.vn` và xuất file batch cho `gsheets mutate batch`.

## Quy trình chạy trong AGY App
1. Đọc Sheet `RAW`:
   ```bash
   gsheets readonly read 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 'RAW!A1:L' --json > /tmp/raw.json
   ```
2. Lọc các dòng chưa có cột `TB`:
   ```bash
   node apps/rating-sync/src/cli.js plan --sheet /tmp/raw.json --out /tmp/plan.json
   ```
3. Lấy dữ liệu `SurveyLessons` từ `https://survey-api.vuihoc.vn/graphql` cho khoảng `plan.dateRange` (`minIso 00:00` → `maxIso 23:59`) lưu ra `/tmp/lessons.json`.
4. Tính `TB` và xuất `batch.json`:
   ```bash
   node apps/rating-sync/src/cli.js build-batch --plan /tmp/plan.json --lessons /tmp/lessons.json --out /tmp/batch.json
   ```
5. Ghi vào Google Sheet:
   ```bash
   gsheets mutate batch 1jVPpfMptMvhERgfB7ggPVtK6q_G2l5C70hO-hmtgyR4 -f /tmp/batch.json
   ```

## Chạy test
```bash
cd apps/rating-sync
node --test
```
