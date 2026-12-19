# Admin Dashboard Spec（管理員首頁角標）

## Requirement: 取得角標總覽
`GET /api/admin/dashboard/summary`（需 admin JWT）
- 成功 → 200，一次回傳所有模組的待處理數量
- 非管理員 token → 403

回傳格式：
```json
{
  "visitor_pending": 3,
  "parcel_pending": 5,
  "parcel_overdue": 2,
  "parking_pending": 1,
  "booking_today": 4,
  "repair_active": 3,
  "notification_unread": 2
}
```

---

## Invariant: 各欄位計算邏輯

| 欄位 | 計算條件 |
|------|---------|
| `visitor_pending` | visitors.status IN (registered, notified, approved) 且 registered_at 為今天，屬於該 org |
| `parcel_pending` | parcels.status = pending，屬於該 org |
| `parcel_overdue` | parcels.status = overdue（lazy update），屬於該 org |
| `parking_pending` | visitor_parking.status = submitted 且 reserved_date >= 今天，屬於該 org |
| `booking_today` | bookings.status = confirmed 且 booking_date = 今天，屬於該 org |
| `repair_active` | repair_tickets.status IN (pending, in_progress)，屬於該 org |
| `notification_unread` | admin_notifications.is_read = false，屬於該 org |

## Invariant: 設計原則
- 單一 API 取代前端多次獨立請求，減少網路開銷
- 所有欄位皆為 COUNT，不回傳明細資料
- visitor_pending 只計今日（午夜切分），歷史訪客不列入
- parcel_overdue 採與 parcel list API 相同的 lazy update 邏輯
