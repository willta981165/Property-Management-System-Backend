# Visitor Parking Spec（訪客停車預約）

## Requirement: 住戶新增停車預約
`POST /api/resident/visitor-parking`（需 resident JWT）
- 必填：visitor_name, license_plate, reserved_date, start_time, end_time
- 選填：notes
- 成功 → 201，status = submitted

## Requirement: 住戶取得即將到來的預約
`GET /api/resident/visitor-parking/upcoming`（需 resident JWT）
- 返回 reserved_date >= 今天的記錄，倒序

## Requirement: 住戶取得歷史預約
`GET /api/resident/visitor-parking/history`（需 resident JWT）
- 返回 reserved_date < 今天的記錄，倒序

## Requirement: 住戶取得預約詳情
`GET /api/resident/visitor-parking/<id>`（需 resident JWT）

## Requirement: 住戶取消預約
`PUT /api/resident/visitor-parking/<id>/cancel`（需 resident JWT）
- 前置條件：status == submitted
- 成功 → status = cancelled

## Requirement: 管理員取得今日停車列表
`GET /api/admin/visitor-parking/today`（需 admin JWT）
- 支援 status 篩選（submitted/arrived/departed/no_show/cancelled）
- 只返回 reserved_date 為今天的記錄

## Requirement: 管理員取得預約詳情
`GET /api/admin/visitor-parking/<id>`（需 admin JWT）

## Requirement: 管理員標記已報到
`PUT /api/admin/visitor-parking/<id>/mark-arrived`（需 admin JWT）
- 前置條件：status == submitted
- 成功 → status = arrived，arrived_at = now，推播通知住戶

## Requirement: 管理員標記未到場
`PUT /api/admin/visitor-parking/<id>/no-show`（需 admin JWT）
- 前置條件：status == submitted
- 成功 → status = no_show

## Requirement: 管理員標記已離場
`PUT /api/admin/visitor-parking/<id>/departed`（需 admin JWT）
- 前置條件：status == arrived
- 成功 → status = departed，departed_at = now

---

## Invariant: 狀態流程
submitted → arrived → departed
         ↘ no_show
         ↘ cancelled（住戶，僅限 submitted）

## Invariant: 資料隔離
所有查詢加 organization_id 過濾。住戶只能存取自己的記錄。

## Invariant: 通知格式（標記已報到時）
- type: visitor_parking_arrived
- title: 您的訪客已抵達停車場區
- body: {visitor_name}（{license_plate}）已抵達，抵達時間：{arrived_at}
- related_type: visitor_parking
- related_id: visitor_parking.id
