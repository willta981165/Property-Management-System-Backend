# Admin Notification Spec（管理員鈴鐺通知）

## Requirement: 取得通知列表
`GET /api/admin/notifications`（需 admin JWT）
- 成功 → 200，回傳最新 50 筆通知及 unread_count
- 非管理員 token → 403

回傳格式：
```json
{
  "unread_count": 2,
  "notifications": [
    {
      "id": 1,
      "type": "repair_submitted",
      "title": "新報修單",
      "body": "住戶 101 提交了一筆報修：水管漏水",
      "is_read": false,
      "related_type": "repair_ticket",
      "related_id": 12,
      "created_at": "2026-12-19T10:00:00"
    }
  ]
}
```

## Requirement: 單筆標為已讀
`PATCH /api/admin/notifications/<id>/read`（需 admin JWT）
- 成功 → 200，該筆通知 is_read 改為 true
- 通知不屬於該 org → 404
- 非管理員 token → 403

## Requirement: 全部標為已讀（鈴鐺歸零）
`PATCH /api/admin/notifications/read-all`（需 admin JWT）
- 成功 → 200，所有 is_read=false 的通知改為 true
- 非管理員 token → 403

---

## Invariant: 通知觸發時機

| type | 觸發位置 | 觸發條件 |
|------|---------|---------|
| `repair_submitted` | `resident_repair.py` → `create_repair` | 住戶提交新報修單 |
| `visitor_responded` | `resident_visitor.py` → `approve_visitor / deny_visitor` | 住戶允許或拒絕訪客 |
| `visitor_parking_new` | `resident_visitor_parking.py` → `create_parking` | 住戶新增訪客停車預約 |

## Invariant: 通知寫入方式
- 使用 `push_admin_notification(org_id, type, title, body, related_type, related_id)` helper
- 不單獨 commit，與觸發點的業務操作在同一個 transaction
- 任一環節 rollback，通知也一併取消

## Invariant: 資料隔離
- AdminNotification 以 organization_id 隔離，不同建案通知互不可見
- 管理員只能看到自己 org 的通知
