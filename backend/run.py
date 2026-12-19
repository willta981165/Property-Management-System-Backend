# [GateGuard facts]
# 1. Entry point called by Docker CMD: flask --app run init-db && gunicorn ... run:app
#    No other callers. Imports all models so db.create_all() discovers all tables.
# 2. EDIT existing file — added FacilitySlot import so facility_slots table is created
#    by init-db command.
# 3. No data schemas — CLI only.
# 4. User verbatim: "好 先幫我改" (slot 系統實作確認)
import click
from app import create_app
from app.extensions import db
from app.models.organization import Organization
from app.models.admin import Admin
from app.models.resident import Resident
from app.models.facility import Facility
from app.models.facility_slot import FacilitySlot
from app.models.booking import Booking
from app.models.repair_category import RepairCategory
from app.models.repair_ticket import RepairTicket
from app.models.qr_action_token import QrActionToken
from app.models.qr_verification import QrVerification
from app.models.booking_checkin_log import BookingCheckinLog
from app.models.parcel import Parcel
from app.models.visitor import Visitor
from app.models.visitor_parking import VisitorParking
from app.models.admin_notification import AdminNotification

app = create_app()


@app.cli.command('init-db')
def init_db():
    """建立所有資料表。"""
    db.create_all()
    print('[OK] Tables created.')


@app.cli.command('create-org')
@click.option('--name', required=True, help='建案名稱，例如：幸福花園社區')
@click.option('--code', required=True, help='建案代碼，例如：HAPPY-0001')
def create_org(name, code):
    """建立一個新的建案（租戶）。"""
    code = code.upper()
    if Organization.query.filter_by(org_code=code).first():
        print(f'[ERROR] 建案代碼 {code} 已存在')
        return
    org = Organization(name=name, org_code=code)
    db.session.add(org)
    db.session.commit()
    print(f'[OK] 建案建立成功')
    print(f'     名稱：{name}')
    print(f'     代碼：{code}')
    print(f'     請將建案代碼交給客戶，讓管理員完成首次註冊。')


if __name__ == '__main__':
    app.run()
