from datetime import date, datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models.visitor_parking import VisitorParking, VisitorParkingStatus
from ..utils.notify import push_notification

admin_visitor_parking_bp = Blueprint('admin_visitor_parking', __name__)


def _admin_required():
    claims = get_jwt()
    if claims.get('user_type') != 'admin':
        return jsonify({'error': '權限不足'}), 403
    return None, claims


@admin_visitor_parking_bp.get('/today')
@jwt_required()
def today_list():
    """
    管理員：今日停車預約列表
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: status
        in: query
        type: string
        enum: [submitted, arrived, departed, no_show, cancelled]
        description: 狀態過濾，不傳則回傳今日全部
    responses:
      200:
        description: 今日停車預約列表（reserved_date = 今天），依 start_time 升冪
        schema:
          type: array
          items:
            $ref: '#/definitions/VisitorParking'
      400:
        description: 無效的狀態值
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    today = date.today()
    q = VisitorParking.query.filter_by(organization_id=org_id, reserved_date=today)
    status_filter = request.args.get('status')
    if status_filter:
        try:
            q = q.filter_by(status=VisitorParkingStatus(status_filter))
        except ValueError:
            return jsonify({'error': '無效的狀態值'}), 400
    records = q.order_by(VisitorParking.start_time).all()
    return jsonify([r.to_dict() for r in records]), 200


@admin_visitor_parking_bp.get('/<int:pk>')
@jwt_required()
def get_detail(pk):
    """
    管理員：停車預約詳情
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: pk
        in: path
        type: integer
        required: true
        description: visitor_parking.id
    responses:
      200:
        description: 停車預約詳情（含 status_timeline）
        schema:
          $ref: '#/definitions/VisitorParkingWithTimeline'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: 找不到記錄
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    record = VisitorParking.query.filter_by(id=pk, organization_id=org_id).first_or_404()
    return jsonify(record.to_dict(include_timeline=True)), 200


@admin_visitor_parking_bp.put('/<int:pk>/mark-arrived')
@jwt_required()
def mark_arrived(pk):
    """
    管理員：標記已報到
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: pk
        in: path
        type: integer
        required: true
        description: visitor_parking.id（前置條件：status == submitted）
    responses:
      200:
        description: |
          submitted → arrived。arrived_at 寫入 UTC 時間。
          同步送出住戶推播通知（type=visitor_parking_arrived）。
          回傳更新後完整物件，前端不需重查。
        schema:
          $ref: '#/definitions/VisitorParkingWithTimeline'
      400:
        description: 狀態不符（status != submitted）
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: 找不到記錄
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    record = VisitorParking.query.filter_by(id=pk, organization_id=org_id).first_or_404()
    if record.status != VisitorParkingStatus.submitted:
        return jsonify({'error': '只有待確認狀態可以標記報到'}), 400

    now = datetime.now(timezone.utc)
    record.status = VisitorParkingStatus.arrived
    record.arrived_at = now

    push_notification(
        org_id=org_id,
        resident_id=record.resident_id,
        ntype='visitor_parking_arrived',
        title='您的訪客已抵達停車場區',
        body=f"{record.visitor_name}（{record.license_plate}）已抵達，抵達時間：{now.strftime('%H:%M')}",
        related_type='visitor_parking',
        related_id=record.id,
    )
    db.session.commit()
    return jsonify(record.to_dict(include_timeline=True)), 200


@admin_visitor_parking_bp.put('/<int:pk>/no-show')
@jwt_required()
def mark_no_show(pk):
    """
    管理員：標記未到場
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: pk
        in: path
        type: integer
        required: true
        description: visitor_parking.id（前置條件：status == submitted）
    responses:
      200:
        description: submitted → no_show。無推播通知。回傳更新後完整物件。
        schema:
          $ref: '#/definitions/VisitorParkingWithTimeline'
      400:
        description: 狀態不符（status != submitted）
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: 找不到記錄
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    record = VisitorParking.query.filter_by(id=pk, organization_id=org_id).first_or_404()
    if record.status != VisitorParkingStatus.submitted:
        return jsonify({'error': '只有待確認狀態可以標記未到場'}), 400

    record.status = VisitorParkingStatus.no_show
    db.session.commit()
    return jsonify(record.to_dict(include_timeline=True)), 200


@admin_visitor_parking_bp.put('/<int:pk>/departed')
@jwt_required()
def mark_departed(pk):
    """
    管理員：標記已離場
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: pk
        in: path
        type: integer
        required: true
        description: visitor_parking.id（前置條件：status == arrived）
    responses:
      200:
        description: arrived → departed。departed_at 寫入 UTC 時間。回傳更新後完整物件。
        schema:
          $ref: '#/definitions/VisitorParkingWithTimeline'
      400:
        description: 狀態不符（status != arrived）
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: 找不到記錄
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    record = VisitorParking.query.filter_by(id=pk, organization_id=org_id).first_or_404()
    if record.status != VisitorParkingStatus.arrived:
        return jsonify({'error': '只有已報到狀態可以標記離場'}), 400

    record.status = VisitorParkingStatus.departed
    record.departed_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(record.to_dict(include_timeline=True)), 200


@admin_visitor_parking_bp.get('/upcoming')
@jwt_required()
def upcoming_list():
    """
    管理員：即將到來的停車預約列表
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: status
        in: query
        type: string
        enum: [submitted, arrived, departed, no_show, cancelled]
        description: 狀態過濾，不傳則回傳全部未來預約
    responses:
      200:
        description: reserved_date >= 今天的預約列表，依日期+時間升冪
        schema:
          type: array
          items:
            $ref: '#/definitions/VisitorParking'
      400:
        description: 無效的狀態值
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    today = date.today()
    q = VisitorParking.query.filter(
        VisitorParking.organization_id == org_id,
        VisitorParking.reserved_date >= today,
    )
    status_filter = request.args.get('status')
    if status_filter:
        try:
            q = q.filter_by(status=VisitorParkingStatus(status_filter))
        except ValueError:
            return jsonify({'error': '無效的狀態值'}), 400
    records = q.order_by(VisitorParking.reserved_date, VisitorParking.start_time).all()
    return jsonify([r.to_dict() for r in records]), 200


@admin_visitor_parking_bp.get('/history')
@jwt_required()
def history_list():
    """
    管理員：歷史停車預約列表
    ---
    tags:
      - Admin Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: status
        in: query
        type: string
        enum: [submitted, arrived, departed, no_show, cancelled]
        description: 狀態過濾，不傳則回傳全部歷史預約
    responses:
      200:
        description: reserved_date < 今天的預約列表，依日期降冪
        schema:
          type: array
          items:
            $ref: '#/definitions/VisitorParking'
      400:
        description: 無效的狀態值
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    err, claims = _admin_required()
    if err:
        return err
    org_id = claims.get('org_id')
    today = date.today()
    q = VisitorParking.query.filter(
        VisitorParking.organization_id == org_id,
        VisitorParking.reserved_date < today,
    )
    status_filter = request.args.get('status')
    if status_filter:
        try:
            q = q.filter_by(status=VisitorParkingStatus(status_filter))
        except ValueError:
            return jsonify({'error': '無效的狀態值'}), 400
    records = q.order_by(VisitorParking.reserved_date.desc(), VisitorParking.start_time).all()
    return jsonify([r.to_dict() for r in records]), 200
