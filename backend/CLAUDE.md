# 社區管理系統 — Backend CLAUDE.md

> 每個新視窗的 Agent 請先完整閱讀此檔案，再開始任何開發工作。

---

## 專案概覽

**類型：** 社區管理平台後端 API  
**框架：** Flask 3.0.3 + PostgreSQL + Docker  
**認證：** JWT（Access Token + Refresh Token）  
**文件：** Flasgger（Swagger UI）  
**部署：** Gunicorn + Nginx + Docker Compose  

---

## 目錄結構

```
backend/
├── app/
│   ├── __init__.py               # App factory, blueprint 註冊
│   ├── config.py                 # 環境設定
│   ├── extensions.py             # db, jwt, bcrypt, cors 初始化
│   ├── models/
│   │   ├── admin.py
│   │   ├── admin_notification.py # 管理員鈴鐺通知
│   │   ├── announcement.py       # 公告
│   │   ├── announcement_read.py  # 公告已讀記錄
│   │   ├── booking.py
│   │   ├── booking_checkin_log.py
│   │   ├── facility.py
│   │   ├── facility_slot.py
│   │   ├── notification.py       # 住戶通知
│   │   ├── organization.py
│   │   ├── parcel.py
│   │   ├── qr_action_token.py
│   │   ├── qr_verification.py
│   │   ├── repair_category.py
│   │   ├── repair_ticket.py
│   │   ├── resident.py
│   │   ├── visitor.py
│   │   └── visitor_parking.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── org.py
│   │   ├── admin.py
│   │   ├── admin_announcement.py
│   │   ├── admin_booking.py
│   │   ├── admin_dashboard.py
│   │   ├── admin_facility.py
│   │   ├── admin_notifications.py
│   │   ├── admin_parcel.py
│   │   ├── admin_qr.py
│   │   ├── admin_repair.py
│   │   ├── admin_visitor.py
│   │   ├── admin_visitor_parking.py
│   │   ├── resident_announcement.py
│   │   ├── resident_booking.py
│   │   ├── resident_dashboard.py
│   │   ├── resident_notification.py
│   │   ├── resident_parcel.py
│   │   ├── resident_qr.py
│   │   ├── resident_repair.py
│   │   ├── resident_visitor.py
│   │   └── resident_visitor_parking.py
│   └── utils/
│       ├── decorators.py         # admin_required decorator
│       ├── logger.py             # app_logger
│       ├── notify.py             # push_notification / push_admin_notification
│       └── parcel_helpers.py     # 包裹逾期判斷輔助函式
├── specs/                        # 功能 Spec 文件（開發前先寫）
├── migrations/                   # Flask-Migrate 遷移檔
├── nginx/                        # Nginx 設定
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── run.py
```

---

## 已完成功能

### ✅ 認證系統（Auth）
- **檔案：** `app/routes/auth.py`
- POST `/admin/register` — 管理員註冊（需 org_code）
- POST `/login` — 管理員與住戶共用登入
- POST `/refresh` — Refresh Token 換 Access Token
- GET `/me` — 取得當前登入使用者資料
- PUT `/change-password` — 修改密碼
- JWT claims 包含：`role`, `user_type`（admin/resident）, `org_id`

### ✅ 組織管理（Organization）
- **檔案：** `app/models/organization.py`, `app/routes/org.py`
- 每個 Organization 有唯一 `org_code`（大寫）
- 所有資料皆以 `organization_id` 隔離，不同建案資料互不可見

### ✅ 管理員管理（Admin）
- **檔案：** `app/models/admin.py`, `app/routes/admin.py`
- 員工編號格式：`ID-0000`
- 權限：透過 `admin_required` decorator 驗證

### ✅ 住戶管理（Resident）
- **檔案：** `app/models/resident.py`
- 角色：`resident`（住戶）/ `family`（家屬）
- 識別：`unit_code`（戶號）或手機號碼登入

### ✅ 公設管理（Facility）
- **檔案：** `app/models/facility.py`, `app/models/facility_slot.py`, `app/routes/admin_facility.py`
- 公設可自訂時間區段（FacilitySlot），每個區段有 `sort_order`

### ✅ 預約系統（Booking）
- **檔案：** `app/models/booking.py`, `app/routes/resident_booking.py`, `app/routes/admin_booking.py`
- 狀態流程：`confirmed` → `checked_in` → `departed` / `cancelled`

### ✅ QR Code 系統（QR Check-in/Departure）
- **檔案：** `app/models/qr_action_token.py`, `app/routes/resident_qr.py`, `app/routes/admin_qr.py`
- Token TTL：45 秒；驗證後確認 TTL：180 秒
- **時區注意：** `slot.start_time` / `slot.end_time` 以台灣本地時間存入（naive time），時間窗口比對須用 `TAIWAN_TZ = timezone(timedelta(hours=8))`，禁止用 `replace(tzinfo=timezone.utc)` 處理本地時間欄位

### ✅ 報修系統（Repair Ticket）
- **檔案：** `app/models/repair_ticket.py`, `app/routes/resident_repair.py`, `app/routes/admin_repair.py`
- 狀態：`pending` → `in_progress` → `completed`
- 工單編號格式：`REQ-YYYYMM{id:04d}`
- 提交時觸發 `push_admin_notification(repair_submitted)`

### ✅ 包裹管理（Parcel）
- **檔案：** `app/models/parcel.py`, `app/routes/admin_parcel.py`, `app/routes/resident_parcel.py`
- 狀態流程：`pending` → `overdue`（7天 lazy update）→ `picked_up` / `returned` / `abnormal`
- 包裹編號格式：`PCL-YYYYMM{id:04d}`
- 逾期判斷：API 查詢時 lazy update（`arrived_at + 7天 <= now`）
- 管理員標記 returned/abnormal 時觸發 `push_notification` 給住戶

### ✅ 訪客到訪管理（Visitor）
- **Spec：** `specs/visitor.md`
- **檔案：** `app/models/visitor.py`, `app/routes/admin_visitor.py`, `app/routes/resident_visitor.py`
- **管理員路由（prefix: `/admin/visitors`）：**
  - GET `/today` — 今日訪客列表（支援 status 篩選）
  - GET `/history` — 今天以前的歷史訪客列表（支援 status 篩選，回傳全部）
  - POST `/` — 登記新訪客（觸發推播通知住戶）
  - GET `/<id>` — 訪客詳情 + Status Timeline
  - PUT `/<id>/allow-in` — 允許進入（approved → inside）
  - PUT `/<id>/checkout` — 登記離場（inside → departed）
  - POST `/<id>/resend-notification` — 重送推播給住戶
- **住戶路由（prefix: `/resident/visitors`）：**
  - GET `/today` — 今日訪客記錄
  - GET `/history` — 歷史記錄
  - GET `/<id>` — 訪客詳情
  - PUT `/<id>/approve` — 允許訪客（notified → approved），觸發 `push_admin_notification(visitor_responded)`
  - PUT `/<id>/deny` — 拒絕訪客（notified → denied），觸發 `push_admin_notification(visitor_responded)`
- **狀態機：** `registered` → `notified` → `approved` / `denied` → `inside` → `departed`

### ✅ 訪客停車管理（Visitor Parking）
- **Spec：** `specs/visitor_parking.md`
- **檔案：** `app/models/visitor_parking.py`, `app/routes/admin_visitor_parking.py`, `app/routes/resident_visitor_parking.py`
- **管理員路由（prefix: `/api/admin/visitor-parking`）：**
  - GET `/today` — 今日停車預約列表（支援 status 篩選）
  - GET `/upcoming` — 即將到來的預約（reserved_date >= 今天，支援 status 篩選）✅ Swagger 已同步
  - GET `/history` — 歷史預約（reserved_date < 今天，支援 status 篩選）✅ Swagger 已同步
  - GET `/<pk>` — 詳情（含 status_timeline）
  - PUT `/<pk>/mark-arrived` — 標記已報到（submitted → arrived），觸發 `push_notification(visitor_parking_arrived)` 給住戶
  - PUT `/<pk>/no-show` — 標記未到場（submitted → no_show）
  - PUT `/<pk>/departed` — 標記已離場（arrived → departed）
- **住戶路由（prefix: `/api/resident/visitor-parking`）：**
  - POST `/` — 新增預約，觸發 `push_admin_notification(visitor_parking_new)`
  - GET `/upcoming` — 即將到來的預約（reserved_date >= 今天）
  - GET `/history` — 歷史預約
  - GET `/<pk>` — 詳情
  - PUT `/<pk>/cancel` — 取消（僅限 submitted 狀態）
- **狀態機：** `submitted` → `arrived` → `departed` / `no_show` / `cancelled`

### ✅ 公告系統（Announcement）
- **Spec：** `specs/announcement.md`
- **檔案：** `app/models/announcement.py`, `app/models/announcement_read.py`, `app/routes/admin_announcement.py`, `app/routes/resident_announcement.py`
- 支援置頂（`is_pinned`）、過期時間（`expires_at`）
- 住戶已讀追蹤：`AnnouncementRead` model（`announcement_id` + `resident_id`）

### ✅ 住戶通知系統（Notification）
- **Spec：** `specs/notification.md`
- **檔案：** `app/models/notification.py`, `app/routes/resident_notification.py`, `app/utils/notify.py`
- **住戶路由（prefix: `/resident/notifications`）：**
  - GET `/` — 通知列表（unread_count + 50筆）
  - PATCH `/<id>/read` — 單筆標為已讀
  - PATCH `/read-all` — 全部標為已讀
- Helper：`push_notification(org_id, resident_id, type, title, body, related_type, related_id)`

### ✅ 管理員首頁角標（Admin Dashboard）
- **Spec：** `specs/admin_dashboard.md`
- **檔案：** `app/routes/admin_dashboard.py`
- GET `/api/admin/dashboard/summary` → 7 個欄位：
  - `visitor_pending`（今日訪客待處理）
  - `parcel_pending` / `parcel_overdue`
  - `parking_pending`（submitted + 未到期）
  - `booking_today`（今日已確認預約）
  - `repair_active`（pending + in_progress）
  - `notification_unread`（鈴鐺未讀）
- parcel_overdue 採 lazy update（`arrived_at + 7天 <= now`）

### ✅ 管理員通知系統（Admin Notification）
- **Spec：** `specs/admin_notification.md`
- **檔案：** `app/models/admin_notification.py`, `app/routes/admin_notifications.py`, `app/utils/notify.py`
- **管理員路由（prefix: `/api/admin/notifications`）：**
  - GET `/` — unread_count + 最新 50 筆通知
  - PATCH `/<id>/read` — 單筆標為已讀
  - PATCH `/read-all` — 全部標為已讀（鈴鐺歸零）
- Helper：`push_admin_notification(org_id, type, title, body, related_type, related_id)`
- 觸發點：`repair_submitted`、`visitor_responded`、`visitor_parking_new`

### ✅ 住戶首頁角標（Resident Dashboard）
- **Spec：** `specs/dashboard.md`
- **檔案：** `app/routes/resident_dashboard.py`
- GET `/api/resident/dashboard/summary` → 7 個欄位：
  - `parcel_pending`（pending + overdue）
  - `announcement_unread`（未過期公告中未讀數）
  - `repair_active`（pending + in_progress）
  - `booking_upcoming`（confirmed + 未到期）
  - `notification_unread`
  - `visitor_pending`（status = notified，等待住戶回應）
  - `parking_upcoming`（submitted + reserved_date >= 今天）

### ✅ 日誌系統（Logging）
- **檔案：** `app/utils/logger.py`
- 所有認證事件皆記錄 IP、user_id、org_id
- 不記錄密碼、token 明文或完整個資

---

## 待開發功能

### 🔲 費用管理（Billing）
- 管理費、停車費帳單
- 繳費紀錄查詢

---

## 開發規範

### 1. 資料隔離原則
- **所有查詢必須加上 `organization_id` 過濾。**
- 住戶只能存取自己 `resident_id` 的資料。
- 跨 org 存取視為嚴重安全漏洞。

### 2. 新增 Route 的標準結構

```python
from flask import Blueprint, request, jsonify, g
from ..extensions import db
from ..models.xxx import Xxx
from ..utils.decorators import admin_required
from ..utils.logger import app_logger

xxx_bp = Blueprint('xxx', __name__)

@xxx_bp.route('/xxx', methods=['GET'])
@admin_required          # 或 @jwt_required() + 手動驗 user_type
def list_xxx():
    """
    功能說明
    ---
    tags:
      - Admin - Xxx
    ...
    """
    items = Xxx.query.filter_by(organization_id=g.org_id).all()
    return jsonify({'items': [i.to_dict() for i in items]}), 200
```

### 3. Blueprint 註冊
新增 route 後必須在 `app/__init__.py` 中 import 並 `register_blueprint`，加上 `url_prefix`。

### 4. Model 標準欄位
每個 Model 必須包含：
- `id`（Integer primary key）
- `organization_id`（FK → organizations.id）
- `created_at`（DateTime，使用 `lambda: datetime.now(timezone.utc)`）
- `updated_at`（DateTime，同上 + `onupdate`）
- `to_dict()` 方法，返回 JSON-serializable dict

### 5. Enum 狀態
使用 Python `enum.Enum`，欄位宣告用 `db.Enum(MyEnum)`，`to_dict()` 回傳 `.value`（字串）。

### 6. 錯誤回傳格式
```python
return jsonify({'error': '錯誤說明'}), 4xx
return jsonify({'message': '成功說明', 'data': ...}), 2xx
```

### 7. 時間規範
- 所有 DateTime 欄位使用 UTC：`lambda: datetime.now(timezone.utc)`
- `to_dict()` 中用 `.isoformat()` 序列化
- **禁止使用 `datetime.utcnow()`（已棄用）**

### 8. Migration
**只有改到資料庫結構才需要跑**（新增 model、新增/刪除欄位、改 Enum）。

```bash
# 本地跑，產生 migration 檔
flask --app run db migrate -m "add xxx table"
```

產生後**必須人工檢查** `migrations/versions/` 最新檔案：
- ✅ 保留：你這次真正新增的 table / column 操作
- ❌ 刪除：alembic 誤偵測到的舊 table 雜訊（本地 SQLite 和 EC2 PostgreSQL 不同步造成）

確認無誤後 commit migration 檔，push 到 GitHub。  
EC2 deploy 時 `flask db upgrade` 會**自動套用**，不需要手動進 EC2。

### 9. 日誌規範
```python
app_logger.info(f"[MODULE] Action | key1=val1 | key2=val2")
app_logger.warning(f"[MODULE] Warning | reason=xxx")
```
禁止在 log 中記錄密碼、token 明文、或完整個人資料（僅記錄 id）。

### 10. 安全
- 所有管理員 API 必須套用 `@admin_required`
- 住戶 API 用 `@jwt_required()` 後從 JWT claims 取 `org_id`，再過濾資料
- Input validation：必填欄位缺失回 400，型別錯誤回 400

### 11. Swagger 文件同步規範
**每次新增或修改 API response 欄位，docstring 的 `properties` 必須同步更新。**

Swagger UI（Flasgger）讀的是 docstring 的 `schema.properties`，不是實際 `jsonify()` 的 key。若 docstring 沒更新，Swagger 顯示舊版本，前端看到的文件會是錯的。

新增 route 時 response 格式範例：

```python
responses:
  200:
    description: 說明
    schema:
      type: object
      properties:
        field_a:
          type: integer
        field_b:
          type: string
  403:
    description: 權限不足
```

- 只有 description 沒有 schema 的 endpoint，Swagger 顯示空白 — 至少要補 `schema.properties`。
- 新增欄位到 `jsonify()` 時，同一個 commit 內一定要同步補 docstring。

### 12. 通知寫入規範
- **住戶通知：** `push_notification(org_id, resident_id, type, title, body, related_type, related_id)`
- **管理員通知：** `push_admin_notification(org_id, type, title, body, related_type, related_id)`
- 兩個 helper 皆只做 `session.add`，**不自行 commit** — 由呼叫方的業務 commit 一起帶走。
- 需要 `related_id` 且是新建物件時，必須先 `db.session.flush()` 取得 auto-increment id，再呼叫 helper，最後 commit。

---

## 技術堆疊速查

| 項目 | 版本 |
|------|------|
| Flask | 3.0.3 |
| Flask-SQLAlchemy | 3.1.1 |
| Flask-Migrate | 4.0.7 |
| Flask-JWT-Extended | 4.6.0 |
| Flask-Bcrypt | 1.0.1 |
| Flasgger（Swagger） | 0.9.7.1 |
| 資料庫 | PostgreSQL（psycopg2-binary） |
| 容器 | Docker + Docker Compose |
| 反向代理 | Nginx |
| WSGI | Gunicorn |

---

## 新功能開發 SOP

### 完整流程

```
1. 確認需求（UIUX 圖 + 邏輯確認）
        ↓
2. 寫 Spec（specs/{feature}.md）
        ↓
3. 建 Model（app/models/{feature}.py）+ 註冊到 run.py
        ↓
4. 建 Routes（app/routes/admin_{feature}.py + resident_{feature}.py）
           └─ Swagger docstring properties 與 jsonify() 欄位同步
        ↓
5. 註冊 Blueprint（app/__init__.py）
        ↓
6. 跑 Migration（本地）
        ↓
7. Commit + Push → PR → CI → Self-Review → Merge → EC2 自動 Deploy
        ↓
8. 更新 CLAUDE.md（目錄結構、已完成功能、待開發功能）
```

---

### Step 2 — Spec 格式（specs/{feature}.md）

```markdown
## Requirement: 動作描述
`METHOD /api/路徑`（需 admin/resident JWT）
- 必填：欄位列表
- 成功 → 狀態碼，說明

## Invariant: 規則名稱
- 不可違反的業務規則
```

---

### Step 3 — Model 建立 checklist

- [ ] 放在 `app/models/{feature}.py`
- [ ] 包含標準欄位：`id`, `organization_id`, `created_at`, `updated_at`
- [ ] Enum 用 `python enum.Enum`，欄位用 `db.Enum(MyEnum)`
- [ ] 時間欄位用 `DateTime(timezone=True)` + `lambda: datetime.now(timezone.utc)`
- [ ] 實作 `to_dict()`，所有時間用 `.isoformat()`，Enum 用 `.value`
- [ ] 在 `run.py` 加 import（讓 `init-db` 能發現此 model）

---

### Step 6 — Migration 流程

```bash
# 本地執行
flask --app run db migrate -m "add {feature} table"
```

**跑完必做：** 打開 `migrations/versions/` 最新的 `.py` 檔，刪掉 alembic 誤加的雜訊。

只保留這次真正新增的部分（例如 `op.create_table('xxx', ...)`），刪掉其他 alter_column / drop_index 等不相關的操作（本地 SQLite 與 EC2 PostgreSQL schema 不同步導致）。

**什麼時候需要跑：**

| 操作 | 需要 migrate？ |
|------|--------------|
| 新增 model | ✅ |
| 新增 / 刪除欄位 | ✅ |
| 改 Enum 加新選項 | ✅ |
| 改 route 邏輯 | ❌ |
| 改 `to_dict()` | ❌ |
| 改工具函式 | ❌ |

---

### Step 7 — Commit, PR, Review & Deploy

```bash
# Step 1：建立並切換到 feature branch
git checkout -b feat/{feature}

# Step 2：Add 相關檔案並 Commit
git add specs/{feature}.md \
        app/models/{feature}.py \
        app/routes/admin_{feature}.py \
        app/routes/resident_{feature}.py \
        app/__init__.py \
        run.py \
        migrations/versions/{revision}_{feature}.py \
        CLAUDE.md

git commit -m "feat: add {feature} management feature"
git push origin feat/{feature}

# Step 3：開 PR
gh pr create --title "feat: add {feature} management feature" --body "..."

# Step 4：監控 CI 測試
gh pr checks <PR號> --watch
```

**Step 5：自主 Code Review 迴圈**

```
gh pr diff <PR號>
    ↓ 發現問題（權限隔離、validation、log、安全性、Swagger 同步）
修 code → git commit -m "fix: ..." → git push origin feat/{feature}
    → PR 自動更新 → CI 再跑
    ↓ 無問題
繼續下一步
```

審查重點：
- 所有查詢加 `organization_id` 過濾
- `@admin_required` / `@jwt_required()` 正確套用
- 必填欄位缺失回 400
- 敏感操作有 `app_logger` 記錄
- **Swagger docstring `properties` 與實際 `jsonify()` 回傳欄位一致**（新增欄位必須同步補 docstring）

```bash
# Step 6：CI 通過 + Review 無問題 → merge
gh pr merge <PR號> --squash --delete-branch

# Step 7：監控 deploy
gh run list --limit 1 --json databaseId --jq '.[0].databaseId'
gh run watch <RUN_ID> --exit-status
```

Merge 後 GitHub Actions 自動觸發 deploy job，`flask db upgrade` 自動套用 migration，無需手動進機器。

**Step 8：功能完成後更新 CLAUDE.md**

每個功能 merge 進 main 後，必須同步更新此 `CLAUDE.md`：

| 區塊 | 更新內容 |
|------|---------|
| 目錄結構 | 新增的 model / route 檔案 |
| 已完成功能 | 將新功能從「待開發」移至「已完成」，補上路由列表與設計重點 |
| 待開發功能 | 移除已完成項目 |
| 開發規範 | 若此功能引入新規範或 helper，補上說明 |

更新後以獨立 commit 推上去（可直接 push main，不需要等 deploy）：

```bash
git add backend/CLAUDE.md
git commit -m "docs: update CLAUDE.md after {feature} completion"
git push origin main
```

---

### EC2 Deploy Script（正確版本）

```bash
#!/bin/bash
set -e

REPO="git@github.com:willta981165/Property-Management-System-Backend.git"
TARGET="/home/ubuntu/backend"

if [ -d "$TARGET/.git" ]; then
    git -C "$TARGET" fetch origin main
    git -C "$TARGET" reset --hard origin/main
else
    git clone "$REPO" "$TARGET"
fi

cd "$TARGET/backend"
docker compose down          # 不加 -v，保留資料庫資料
docker compose up -d --build
docker image prune -f
# flask db upgrade 已在 docker-compose.yml command 內自動執行
```

**docker-compose.yml 的 command（不要動）：**
```yaml
command: >
  sh -c "flask --app run db upgrade && gunicorn --bind 0.0.0.0:5000 --workers 4 --timeout 60 run:app"
```

---

## CI/CD 監控 SOP

### 環境資訊

| 項目 | 值 |
|------|-----|
| GitHub Repo | `willta981165/Property-Management-System-Backend` |
| Git remote | HTTPS（`https://github.com/willta981165/Property-Management-System-Backend.git`） |
| EC2 主機 | `ubuntu@ec2-54-186-145-235.us-west-2.compute.amazonaws.com` |
| EC2 私鑰來源 | `/mnt/c/Users/willt/OneDrive/桌面/key/For_backend.pem` |
| EC2 私鑰 WSL2 路徑 | `~/.ssh/ec2_key`（每次新開 WSL2 需重新複製，見下方） |
| Docker container | `backend-backend-1` |
| App log 路徑 | `/home/ubuntu/backend/backend/logs/logging.txt` |

---

### 新視窗開啟時的前置準備

```bash
# 1. 複製私鑰到 WSL2（若 ~/.ssh/ec2_key 不存在）
cp "/mnt/c/Users/willt/OneDrive/桌面/key/For_backend.pem" ~/.ssh/ec2_key
chmod 600 ~/.ssh/ec2_key

# 2. 確認 gh CLI 已登入
gh auth status
# 若未登入：echo "ghp_xxx" | gh auth login --with-token
# Token 需有 repo + workflow + read:org 權限
```

---

### Actions 失敗時的處理流程

```
Actions 失敗
    ├─ test job 失敗   → 看 pytest 錯誤訊息，直接改 code，重新 commit push
    └─ deploy job 失敗 → SSH 進 EC2 看 log
```

**SSH 進 EC2 看 log：**

```bash
EC2="ubuntu@ec2-54-186-145-235.us-west-2.compute.amazonaws.com"
KEY=~/.ssh/ec2_key

# Docker container 狀態
ssh -i $KEY $EC2 "docker ps"

# Container 最新 50 行 log（啟動錯誤、migration 錯誤都在這）
ssh -i $KEY $EC2 "docker logs backend-backend-1 --tail 50"

# App 請求 log（runtime 錯誤）
ssh -i $KEY $EC2 "tail -50 /home/ubuntu/backend/backend/logs/logging.txt"
```

---

## 多 Agent 開發指引

| Agent 角色 | 負責範圍 |
|-----------|---------|
| **Planner Agent** | 讀 UIUX 圖 → 產出 `specs/{feature}.md` |
| **Model Agent** | `app/models/` — 參考現有 model 風格新增 |
| **API Agent** | `app/routes/` — 參考 `resident_booking.py` 或 `admin_repair.py` |
| **Reviewer Agent** | 審查權限隔離、Input validation、日誌、Swagger 同步 |

**跨 Agent 共享方式：**
1. 功能 Spec 寫入 `specs/{feature}.md`
2. 所有 Agent 開始前先讀此 `CLAUDE.md` + 對應 spec 檔案
3. Model 完成後，API Agent 才開始（有依賴關係時循序進行）
