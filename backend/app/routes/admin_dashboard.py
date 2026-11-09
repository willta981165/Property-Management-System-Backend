from datetime import date

from flask import Blueprint, jsonify, g

from ..extensions import db
from ..models.booking import Booking, BookingStatus
from ..models.parcel import Parcel, ParcelStatus
from ..models.repair_ticket import RepairTicket, RepairStatus
from ..utils.decorators import admin_required

admin_dashboard_bp = Blueprint('admin_dashboard', __name__)

_PARCEL_ACTIVE = {ParcelStatus.pending, ParcelStatus.overdue}
_REPAIR_ACTIVE = {RepairStatus.pending, RepairStatus.in_progress}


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
            parcel_pending:
              type: integer
            repair_active:
              type: integer
            booking_today:
              type: integer
    """
    org_id = g.org_id

    parcel_pending = Parcel.query.filter(
        Parcel.organization_id == org_id,
        Parcel.status.in_(list(_PARCEL_ACTIVE)),
    ).count()

    repair_active = RepairTicket.query.filter(
        RepairTicket.organization_id == org_id,
        RepairTicket.status.in_(list(_REPAIR_ACTIVE)),
    ).count()

    booking_today = Booking.query.filter(
        Booking.organization_id == org_id,
        Booking.status == BookingStatus.confirmed,
        Booking.booking_date == date.today(),
    ).count()

    return jsonify({
        'parcel_pending': parcel_pending,
        'repair_active': repair_active,
        'booking_today': booking_today,
    }), 200
