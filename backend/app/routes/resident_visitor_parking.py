from datetime import date, datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models.visitor_parking import VisitorParking, VisitorParkingStatus
from ..utils.notify import push_admin_notification

resident_visitor_parking_bp = Blueprint('resident_visitor_parking', __name__)


def _get_resident_claims():
    claims = get_jwt()
    if claims.get('user_type') != 'resident':
        return None, None, (jsonify({'error': '權限不足'}), 403)
    return claims.get('org_id'), claims.get('sub'), (None, None)


@resident_visitor_parking_bp.post('/')
@jwt_required()
def create_reservation():
    """
    住戶：新增停車預約
    ---
    tags:
      - Resident Visitor Parking
    security:
      - Bearer: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [visitor_name, license_plate, reserved_date, start_time, end_time]
          properties:
            visitor_name:
              type: string
            license_plate:
              type: string
            reserved_date:
              type: string
              example: "2026-12-15"
            start_time:
              type: string
              example: "14:00"
            end_time:
              type: string
              example: "17:00"
            notes:
              type: string
    responses:
      201:
        description: 預約建立成功，status = submitted（不含 status_timeline）
        schema:
          $ref: '#/definitions/VisitorParking'
      400:
        description: 缺少必填欄位或日期格式錯誤
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    org_id, resident_id, err = _get_resident_claims()
    if err[0]:
        return err
    data = request.get_json() or {}
    required = ['visitor_name', 'license_plate', 'reserved_date', 'start_time', 'end_time']
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({'error': f"缺少必填欄位：{', '.join(missing)}"}), 400
    try:
        reserved_date = date.fromisoformat(data['reserved_date'])
    except ValueError:
        return jsonify({'error': '日期格式錯誤，請使用 YYYY-MM-DD'}), 400

    record = VisitorParking(
        organization_id=org_id,
        resident_id=resident_id,
        visitor_name=data['visitor_name'],
        license_plate=data['license_plate'],
        reserved_date=reserved_date,
        start_time=data['start_time'],
        end_time=data['end_time'],
        notes=data.get('notes'),
    )
    db.session.add(record)
    db.session.flush()
    push_admin_notification(
        org_id, 'visitor_parking_new', '新停車預約',
        f'{record.visitor_name}（{record.license_plate}）預約 {record.reserved_date} 停車，請注意確認',
        'visitor_parking', record.id,
    )
    db.session.commit()
    return jsonify(record.to_dict()), 201


@resident_visitor_parking_bp.get('/upcoming')
@jwt_required()
def upcoming():
    """
    住戶：即將到來的停車預約（reserved_date >= 今天）
    ---
    tags:
      - Resident Visitor Parking
    security:
      - Bearer: []
    responses:
      200:
        description: 即將到來的預約列表，依 reserved_date + start_time 升冪；無資料回傳 []
        schema:
          type: array
          items:
            $ref: '#/definitions/VisitorParking'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    org_id, resident_id, err = _get_resident_claims()
    if err[0]:
        return err
    today = date.today()
    records = (
        VisitorParking.query
        .filter_by(organization_id=org_id, resident_id=resident_id)
        .filter(VisitorParking.reserved_date >= today)
        .order_by(VisitorParking.reserved_date.asc(), VisitorParking.start_time.asc())
        .all()
    )
    return jsonify([r.to_dict() for r in records]), 200


@resident_visitor_parking_bp.get('/history')
@jwt_required()
def history():
    """
    住戶：歷史停車預約（reserved_date < 今天）
    ---
    tags:
      - Resident Visitor Parking
    security:
      - Bearer: []
    responses:
      200:
        description: 歷史預約列表，依 reserved_date + start_time 降冪；無資料回傳 []
        schema:
          type: array
          items:
            $ref: '#/definitions/VisitorParking'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    org_id, resident_id, err = _get_resident_claims()
    if err[0]:
        return err
    today = date.today()
    records = (
        VisitorParking.query
        .filter_by(organization_id=org_id, resident_id=resident_id)
        .filter(VisitorParking.reserved_date < today)
        .order_by(VisitorParking.reserved_date.desc(), VisitorParking.start_time.desc())
        .all()
    )
    return jsonify([r.to_dict() for r in records]), 200


@resident_visitor_parking_bp.get('/<int:pk>')
@jwt_required()
def get_detail(pk):
    """
    住戶：停車預約詳情
    ---
    tags:
      - Resident Visitor Parking
    security:
      - Bearer: []
    parameters:
      - name: pk
        in: path
        type: integer
        required: true
        description: visitor_parking.id（只能查詢自己的記錄）
    responses:
      200:
        description: 預約詳情（含 status_timeline）
        schema:
          $ref: '#/definitions/VisitorParkingWithTimeline'
      403:
        description: 權限不足
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: 找不到記錄（或不屬於此住戶）
    """
    org_id, resident_id, err = _get_resident_claims()
    if err[0]:
        return err
    record = VisitorParking.query.filter_by(
        id=pk, organization_id=org_id, resident_id=resident_id,
    ).first_or_404()
    return jsonify(record.to_dict(include_timeline=True)), 200


@resident_visitor_parking_bp.put('/<int:pk>/cancel')
@jwt_required()
def cancel_reservation(pk):
    """
    住戶：取消停車預約（僅限 submitted 狀態）
    ---
    tags:
      - Resident Visitor Parking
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
        description: submitted → cancelled。回傳更新後完整物件，前端不需重查。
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
        description: 找不到記錄（或不屬於此住戶）
    """
    org_id, resident_id, err = _get_resident_claims()
    if err[0]:
        return err
    record = VisitorParking.query.filter_by(
        id=pk, organization_id=org_id, resident_id=resident_id,
    ).first_or_404()
    if record.status != VisitorParkingStatus.submitted:
        return jsonify({'error': '只有待確認狀態可以取消'}), 400

    record.status = VisitorParkingStatus.cancelled
    db.session.commit()
    return jsonify(record.to_dict(include_timeline=True)), 200
