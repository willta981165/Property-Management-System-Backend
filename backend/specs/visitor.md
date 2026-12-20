# Visitor Spec（訪客到訪管理）

## Requirement: 管理員登記訪客
`POST /api/admin/visitors`（需 admin JWT）
- 必填：visitor_name, visitor_phone, reason, resident_id
- 選填：notes
- 成功 → 201，同時寫入 Notification 並更新狀態至 notified

## Requirement: 管理員取得今日訪客列表
`GET /api/admin/visitors/today`（需 admin JWT）
- 支援 `status` 篩選（registered/notified/approved/denied/inside/departed）
- 只返回 registered_at 為今天（UTC）的記錄

## Requirement: 管理員取得歷史訪客記錄
`GET /api/admin/visitors/history`（需 admin JWT）
- 返回 registered_at 早於今天（UTC）的記錄，依時間倒序
- 支援 `status` 篩選（registered/notified/approved/denied/inside/departed）
- 回傳全部，不分頁

## Requirement: 管理員取得訪客詳情
`GET /api/admin/visitors/<id>`（需 admin JWT）
- 返回完整訪客資料 + status_timeline

## Requirement: 管理員允許訪客進入
`PUT /api/admin/visitors/<id>/allow-in`（需 admin JWT）
- 前置條件：status == approved
- 成功 → status = inside，arrived_at = now

## Requirement: 管理員登記訪客離場
`PUT /api/admin/visitors/<id>/checkout`（需 admin JWT）
- 前置條件：status == inside
- 成功 → status = departed，departed_at = now

## Requirement: 管理員重送通知
`POST /api/admin/visitors/<id>/resend-notification`（需 admin JWT）
- 前置條件：status in [notified, approved]
- 成功 → 新增一筆 Notification，更新 notified_at = now

## Requirement: 住戶取得今日到訪記錄
`GET /api/resident/visitors/today`（需 resident JWT）
- 只返回 registered_at 為今天（UTC）且屬於該住戶的記錄

## Requirement: 住戶取得歷史訪客記錄
`GET /api/resident/visitors/history`（需 resident JWT）
- 返回 registered_at 早於今天（UTC）的記錄，依時間倒序

## Requirement: 住戶取得訪客詳情
`GET /api/resident/visitors/<id>`（需 resident JWT）
- 只能查詢屬於自己的訪客記錄

## Requirement: 住戶允許訪客
`PUT /api/resident/visitors/<id>/approve`（需 resident JWT）
- 前置條件：status == notified
- 成功 → status = approved，responded_at = now

## Requirement: 住戶拒絕訪客
`PUT /api/resident/visitors/<id>/deny`（需 resident JWT）
- 前置條件：status == notified
- 成功 → status = denied，responded_at = now

---

## Invariant: 狀態流程
registered → notified → approved → inside → departed
                      ↘ denied

每個狀態轉換只能按順序進行，非法轉換回傳 400。

## Invariant: 資料隔離
所有查詢加 organization_id 過濾。住戶只能存取自己 resident_id 的訪客記錄。

## Invariant: 今日 / 歷史分界
以 registered_at UTC 午夜切分。今日 = 當天 00:00:00 UTC 起至明日 00:00:00 UTC 前。

## Invariant: 通知格式
- type: visitor_notification
- title: 有訪客抵達大廳
- body: {visitor_name} 在大廳等候，來訪事由：{reason}
- related_type: visitor
- related_id: visitor.id
