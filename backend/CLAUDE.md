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
│   │   ├── organization.py
│   │   ├── resident.py
│   │   ├── facility.py
│   │   ├── facility_slot.py
│   │   ├── booking.py
│   │   ├── booking_checkin_log.py
│   │   ├── qr_action_token.py
│   │   ├── qr_verification.py
│   │   ├── repair_ticket.py
│   │   ├── repair_category.py
│   │   ├── parcel.py             # ✅ 已完成
│   │   └── visitor.py            # 🔧 開發中
│   ├── routes/
│   │   ├── auth.py
│   │   ├── org.py
│   │   ├── admin.py
│   │   ├── admin_facility.py
│   │   ├── admin_booking.py
│   │   ├── admin_qr.py
│   │   ├── admin_repair.py
│   │   ├── admin_parcel.py       # ✅ 已完成
│   │   ├── admin_visitor.py      # 🔧 開發中
│   │   ├── resident_booking.py
│   │   ├── resident_qr.py
│   │   ├── resident_repair.py
│   │   ├── resident_parcel.py    # ✅ 已完成
│   │   └── resident_visitor.py   # 🔧 開發中
│   └── utils/
│       ├──          # admin_required decorator
│       └── logger.py             # app_logger
├── docs/
│   ├── parcel-spec.md            # ✅ 已完成
│   └── visitor-spec.md           # 🔧 開發中
├── specs/
│   └── visitor.md                # 🔧 開發中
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
- POST `/login` — 管理員與住戶共用登入（by org_code + identifier）
- POST `/refresh` — Refresh Token 換 Access Token
- GET `/me` — 取得當前登入使用者資料
- PUT `/change-password` — 修改密碼（Admin 最少 8 碼，Resident 最少 6 碼）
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
- 同一建案內 unit_code、phone、email 皆唯一

### ✅ 公設管理（Facility）
- **檔案：** `app/models/facility.py`, `app/models/facility_slot.py`
- **管理員路由：** `app/routes/admin_facility.py`
- 公設可自訂時間區段（FacilitySlot），每個區段有 `sort_order`
- 欄位：name, icon, max_capacity, rules, sort_order, current_occupancy

### ✅ 預約系統（Booking）
- **檔案：** `app/models/booking.py`, `app/models/booking_checkin_log.py`
- **住戶路由：** `app/routes/resident_booking.py`
- **管理員路由：** `app/routes/admin_booking.py`
- 狀態流程：`confirmed` → `checked_in` → `departed` / `cancelled`
- 以 `slot_id` 關聯時間區段，以 `booking_date` 記錄日期
- 欄位：num_people, notes, cancelled_by_admin, checked_in_at, departed_at

### ✅ QR Code 系統（QR Check-in/Departure）
- **檔案：** `app/models/qr_action_token.py`, `app/models/qr_verification.py`
- **住戶路由：** `app/routes/resident_qr.py`
- **管理員路由：** `app/routes/admin_qr.py`
- Token TTL：45 秒；驗證後確認 TTL：180 秒
- Token 以 SHA-256 hash 儲存，不存明文
- Purpose prefix：`fci_`（facility_checkin）、`fdp_`（facility_departure）

### ✅ 報修系統（Repair Ticket）
- **檔案：** `app/models/repair_ticket.py`, `app/models/repair_category.py`
- **住戶路由：** `app/routes/resident_repair.py`
- **管理員路由：** `app/routes/admin_repair.py`
- 狀態：`pending` → `in_progress` → `completed`
- 工單編號格式：`REQ-YYYYMM{id:04d}`
- 管理員可回覆、設定維修預約日期與時段
- 支援維修類別（RepairCategory）分類查詢

### ✅ 日誌系統（Logging）
- **檔案：** `app/utils/logger.py`
- 所有認證事件（登入、註冊、改密）皆記錄 IP、user_id、org_id
- 不記錄任何密碼或敏感個資

### ✅ 包裹管理（Parcel）
- **Spec：** `docs/parcel-spec.md`
- **檔案：** `app/models/parcel.py`、`app/routes/admin_parcel.py`、`app/routes/resident_parcel.py`
- **管理員路由（prefix: `/admin/parcels`）：**
  - GET `/` — 列表（支援 `status` 篩選 + `q` 搜尋）
  - POST `/` — 登記新包裹
  - GET `/<parcel_id>` — 詳情（含 status_timeline）
  - POST `/<parcel_id>/pickup` — 確認領取（住戶簽名 base64）
  - PUT `/<parcel_id>/status` — 更新逾期包裹狀態（returned / abnormal）
  - GET `/residents/search` — 搜尋住戶（登記表單用）
- **住戶路由（prefix: `/resident/parcels`）：**
  - GET `/` — 取得我的包裹列表（`status` 篩選）
  - GET `/<parcel_id>` — 取得我的包裹詳情
- **狀態流程：** `pending` → `overdue`（7天 lazy update）→ `picked_up` / `returned` / `abnormal`
- 包裹編號格式：`PCL-YYYYMM{id:04d}`
- 逾期判斷：API 查詢時 lazy update（不需背景排程）
- 簽名以 base64 字串存 DB（`signature_data` 欄位）

---

## 待開發功能

### 🔲 管理員角標與通知系統（Admin Dashboard + Notification）
- **Spec：** `specs/admin_dashboard.md`、`specs/admin_notification.md`
- 預計新增：`app/models/admin_notification.py`、`app/routes/admin_dashboard.py`、`app/routes/admin_notifications.py`
- `push_admin_notification()` helper 寫入 `app/utils/notification.py`
- 觸發點：`resident_repair.py`（提交報修）、`resident_visitor.py`（住戶回應訪客）、`resident_visitor_parking.py`（新增停車預約）

### 🔲 公告系統（Announcement / 布告欄）
- **Spec：** 開發前由 Planner Agent 讀 UIUX 圖後產出 `docs/announcement-spec.md`
- 功能範圍：管理員發布 / 編輯 / 刪除公告，住戶查閱公告列表與詳情
- 支援置頂（is_pinned）、已讀狀態追蹤（per-resident read log）
- 預計新增：`app/models/announcement.py`、`app/models/announcement_read.py`、`app/routes/admin_announcement.py`、`app/routes/resident_announcement.py`

### 🔧 訪客到訪管理（Visitor）— 開發中

**Spec：** `specs/visitor.md`  
**檔案：** `app/models/visitor.py`、`app/routes/admin_visitor.py`、`app/routes/resident_visitor.py`

#### 核心流程（狀態機）

```
registered（已登記）
    ↓ 系統自動推播通知住戶
notified（已通知）       ← 警衛 list 顯示「待審核 Pending」，無按鈕
    ↓ 住戶點允許            ↓ 住戶點拒絕
approved（已允許）        denied（已拒絕）
    ↓ 警衛點「允許進入 Allow In」
inside（已報到）          ← 警衛 list 顯示「已報到 Inside」+「登記離場」按鈕
    ↓ 警衛點「登記離場 Check Out」
departed（已離場）
```

#### Visitor Model 欄位

| 欄位 | 說明 |
|-----|------|
| `visitor_name` | 訪客姓名 |
| `visitor_phone` | 訪客電話 |
| `reason` | 來訪事由（Family Visit 等） |
| `notes` | 備註（可空） |
| `status` | Enum：registered / notified / approved / denied / inside / departed |
| `registered_by_id` | FK → admins.id（登記的警衛/管理員） |
| `resident_id` | FK → residents.id（被通知的住戶） |
| `registered_at` | 警衛登記時間 |
| `notified_at` | 推播發出時間 |
| `responded_at` | 住戶允許/拒絕時間 |
| `arrived_at` | 警衛點允許進入時間 |
| `departed_at` | 警衛點登記離場時間 |

#### 警衛/管理員 Routes（prefix: `/admin/visitors`）

| Method | Path | 說明 |
|--------|------|------|
| `GET` | `/today` | 今日訪客列表（支援 status 篩選） |
| `POST` | `/` | 登記新訪客（觸發推播） |
| `GET` | `/<id>` | 訪客詳情 + Status Timeline |
| `PUT` | `/<id>/allow-in` | 允許進入（approved → inside） |
| `PUT` | `/<id>/checkout` | 登記離場（inside → departed） |
| `POST` | `/<id>/resend-notification` | 重送推播給住戶 |

#### 住戶 Routes（prefix: `/resident/visitors`）

| Method | Path | 說明 |
|--------|------|------|
| `GET` | `/today` | 到訪記錄（registered_at 為今天） |
| `GET` | `/history` | 歷史記錄（registered_at 為今天以前） |
| `GET` | `/<id>` | 訪客詳情 |
| `PUT` | `/<id>/approve` | 允許訪客（notified → approved） |
| `PUT` | `/<id>/deny` | 拒絕訪客（notified → denied） |

#### 住戶「我的訪客」分頁邏輯

| Tab | 顯示內容 |
|-----|---------|
| 到訪記錄 Upcoming | `registered_at` 為**今天**（午夜切分） |
| 歷史記錄 History | `registered_at` 為**今天以前** |

#### 警衛 List 顯示邏輯

| 後端 status | 警衛 list 標籤 | 顯示按鈕 |
|------------|--------------|---------|
| `registered` / `notified` | 待審核 Pending | 無 |
| `approved` | 待審核 Pending | **允許進入 Allow In** |
| `inside` | 已報到 Inside | **登記離場 Check Out** |
| `denied` | 已拒絕 Denied | 無 |
| `departed` | 已離場 Departed | 無 |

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
        ↓
5. 註冊 Blueprint（app/__init__.py）
        ↓
6. 跑 Migration（本地）
        ↓
7. Commit + Push → EC2 自動 Deploy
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
RUN_ID=$(gh run list --repo willta981165/Property-Management-System-Backend --limit 1 --json databaseId -q '.[0].databaseId')
gh run watch $RUN_ID --repo willta981165/Property-Management-System-Backend --exit-status
```

**Step 5：自主 Code Review 迴圈**

```
Reviewer Agent 審查 PR diff
    ↓ 發現問題（權限隔離、validation、log、安全性）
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
gh pr merge --squash --delete-branch
```

Merge 後 GitHub Actions 自動觸發 deploy job，`flask db upgrade` 自動套用 migration，無需手動進機器。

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

### Commit → Push → 監控完整指令

```bash
# Step 1：Commit（只 add 相關檔案，不要 git add .）
cd "/mnt/c/Users/willt/OneDrive/桌面/New_Project"
git add backend/<改動的檔案>
git commit -m "feat/fix/docs: 說明"

# Step 2：Push
git push origin main

# Step 3：取得最新 run ID 並監控
RUN_ID=$(gh run list --repo willta981165/Property-Management-System-Backend --limit 1 --json databaseId -q '.[0].databaseId')
gh run watch $RUN_ID --repo willta981165/Property-Management-System-Backend --exit-status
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

**看完 log 修好 code 後，重新跑 Commit → Push → 監控流程即可。**

---

## 多 Agent 開發指引

| Agent 角色 | 負責範圍 |
|-----------|---------|
| **Planner Agent** | 讀 UIUX 圖 → 產出 `docs/{feature}-spec.md` |
| **Model Agent** | `app/models/` — 參考現有 model 風格新增 |
| **API Agent** | `app/routes/` — 參考 `resident_booking.py` 或 `admin_repair.py` |
| **Reviewer Agent** | 審查權限隔離、Input validation、日誌是否完整 |

**跨 Agent 共享方式：**
1. 功能 Spec 寫入 `docs/{feature}-spec.md`
2. 所有 Agent 開始前先讀此 `CLAUDE.md` + 對應 spec 檔案
3. Model 完成後，API Agent 才開始（有依賴關係時循序進行）

---

## 當前功能：訪客到訪管理（Visitor）

**開發流程：**
1. **Task 1** — 建立 `specs/visitor.md` + `app/models/visitor.py` + migration
2. **Task 2** — 建立 `app/routes/admin_visitor.py`（警衛/管理員端）
3. **Task 3** — 建立 `app/routes/resident_visitor.py`（住戶端）
4. **Task 4** — 補 `tests/test_visitor.py` + 在 `app/__init__.py` 註冊兩個 blueprint

**設計細節參見：** 本文件「待開發功能 → 訪客到訪管理」區塊

---

## 下一個功能（待訪客完成後）：公告系統（Announcement / 布告欄）

**開發前置流程：**
1. **Planner Agent** 讀取 UIUX 圖 → 產出 `docs/announcement-spec.md`
2. **Model Agent** 讀 `CLAUDE.md` + `docs/announcement-spec.md` → 建立 `app/models/announcement.py`、`app/models/announcement_read.py` + migration
3. **API Agent A**（管理員端） 讀 spec → 建立 `app/routes/admin_announcement.py`
4. **API Agent B**（住戶端） 讀 spec → 建立 `app/routes/resident_announcement.py`（可與 Agent A 並行）
5. **Reviewer Agent** 審查權限隔離、input validation、log 完整性

**預期 Blueprint prefix：**
- 管理員：`/admin/announcements`
- 住戶：`/resident/announcements`

**核心設計要點（待 Planner 確認後補充）：**
- 公告需支援置頂（`is_pinned`）與排序
- 已讀追蹤：獨立 `AnnouncementRead` model（`announcement_id` + `resident_id`）
- 資料隔離：所有查詢加 `organization_id` 過濾
