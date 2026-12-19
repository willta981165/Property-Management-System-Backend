from datetime import date, datetime, timezone, timedelta

from flask import Blueprint, jsonify, g

from ..extensions import db
from ..models.admin_notification import AdminNotification
from ..models.booking import Booking, BookingStatus
from ..models.parcel import Parcel, ParcelStatus
from ..models.repair_ticket import RepairTicket, RepairStatus
from ..models.visitor import Visitor, VisitorStatus
from ..models.visitor_parking import VisitorParking, VisitorParkingStatus
from ..utils.decorators import admin_required
from ..utils.parcel_helpers import OVERDUE_DAYS

admin_dashboard_bp = Blueprint('admin_dashboard', __name__)

_VISITOR_PENDING = {VisitorStatus.registered, VisitorStatus.notified, VisitorStatus.approved}


@admin_dashboard_bp.route('/summary', methods=['GET'])
@admin_required
def dashboard_summary():
    """
    管理員首頁數據總覽
    ---
    tags:
      - Admin - Dashboard
    security:
      - Bearer: []
    responses:
      200:
        description: 全社區各模組待處理數量
        schema:
          type: object
          properties:
            visitor_pending:
              type: integer
            parcel_pending:
              type: integer
            parcel_overdue:
              type: integer
            parking_pending:
              type: integer
            booking_today:
              type: integer
            repair_active:
              type: integer
            notification_unread:
              type: integer
    """
    org_id = g.org_id
    today = date.today()

    # lazy-update overdue parcels before counting
    cutoff = datetime.now(timezone.utc) - timedelta(days=OVERDUE_DAYS)
    Parcel.query.filter(
        Parcel.organization_id == org_id,
        Parcel.status == ParcelStatus.pending,
        Parcel.arrived_at <= cutoff,
    ).update({'status': ParcelStatus.overdue}, synchronize_session=False)
    db.session.commit()

    visitor_pending = Visitor.query.filter(
        Visitor.organization_id == org_id,
        Visitor.status.in_(list(_VISITOR_PENDING)),
        db.func.date(Visitor.registered_at) == today,
    ).count()

    parcel_pending = Parcel.query.filter(
        Parcel.organization_id == org_id,
        Parcel.status == ParcelStatus.pending,
    ).count()

    parcel_overdue = Parcel.query.filter(
        Parcel.organization_id == org_id,
        Parcel.status == ParcelStatus.overdue,
    ).count()

    parking_pending = VisitorParking.query.filter(
        VisitorParking.organization_id == org_id,
        VisitorParking.status == VisitorParkingStatus.submitted,
        VisitorParking.reserved_date >= today,
    ).count()

    booking_today = Booking.query.filter(
        Booking.organization_id == org_id,
        Booking.status == BookingStatus.confirmed,
        Booking.booking_date == today,
    ).count()

    repair_active = RepairTicket.query.filter(
        RepairTicket.organization_id == org_id,
        RepairTicket.status.in_([RepairStatus.pending, RepairStatus.in_progress]),
    ).count()

    notification_unread = AdminNotification.query.filter(
        AdminNotification.organization_id == org_id,
        AdminNotification.is_read == False,
    ).count()

    return jsonify({
        'visitor_pending': visitor_pending,
        'parcel_pending': parcel_pending,
        'parcel_overdue': parcel_overdue,
        'parking_pending': parking_pending,
        'booking_today': booking_today,
        'repair_active': repair_active,
        'notification_unread': notification_unread,
    }), 200
