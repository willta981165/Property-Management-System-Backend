from datetime import datetime, timezone, timedelta

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity

from ..extensions import db
from ..models.visitor import Visitor, VisitorStatus
from ..models.resident import Resident
from ..utils.notify import push_admin_notification

resident_visitor_bp = Blueprint('resident_visitor', __name__)


def _utc_now():
    return datetime.now(timezone.utc)


def _today_range():
    now = _utc_now()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start, end


def _get_resident():
    claims = get_jwt()
    if claims.get('user_type') != 'resident':
        return None, None
    return db.session.get(Resident, int(get_jwt_identity())), claims.get('org_id')


@resident_visitor_bp.route('/today', methods=['GET'])
@jwt_required()
def list_today_visitors():
    """
    取得今日到訪記錄（住戶）
    ---
    tags:
      - Resident - Visitor
    security:
      - Bearer: []
    responses:
      200:
        description: 今日到訪記錄列表
      403:
        description: 僅住戶可使用
    """
    resident, org_id = _get_resident()
    if not resident:
        return jsonify({'error': '僅住戶可使用此功能'}), 403

    start, end = _today_range()
    visitors = (
        Visitor.query
        .filter(
            Visitor.resident_id == resident.id,
            Visitor.organization_id == org_id,
            Visitor.registered_at >= start,
            Visitor.registered_at < end,
        )
        .order_by(Visitor.registered_at.desc())
        .all()
    )
    return jsonify({'visitors': [v.to_dict() for v in visitors]}), 200


@resident_visitor_bp.route('/history', methods=['GET'])
@jwt_required()
def list_history_visitors():
    """
    取得歷史訪客記錄（住戶）
    ---
    tags:
      - Resident - Visitor
    security:
      - Bearer: []
    responses:
      200:
        description: 歷史訪客記錄列表（今天以前，倒序）
      403:
        description: 僅住戶可使用
    """
    resident, org_id = _get_resident()
    if not resident:
        return jsonify({'error': '僅住戶可使用此功能'}), 403

    today_start, _ = _today_range()
    visitors = (
        Visitor.query
        .filter(
            Visitor.resident_id == resident.id,
            Visitor.organization_id == org_id,
            Visitor.registered_at < today_start,
        )
        .order_by(Visitor.registered_at.desc())
        .all()
    )
    return jsonify({'visitors': [v.to_dict() for v in visitors]}), 200


@resident_visitor_bp.route('/<int:visitor_id>', methods=['GET'])
@jwt_required()
def get_visitor(visitor_id):
    """
    取得訪客詳情（住戶）
    ---
    tags:
      - Resident - Visitor
    security:
      - Bearer: []
    parameters:
      - in: path
        name: visitor_id
        type: integer
        required: true
    responses:
      200:
        description: 訪客詳情含 status_timeline
      403:
        description: 僅住戶可使用
      404:
        description: 找不到訪客
    """
    resident, org_id = _get_resident()
    if not resident:
        return jsonify({'error': '僅住戶可使用此功能'}), 403

    visitor = Visitor.query.filter_by(
        id=visitor_id, resident_id=resident.id, organization_id=org_id,
    ).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404

    return jsonify({'visitor': visitor.to_dict(include_timeline=True)}), 200


@resident_visitor_bp.route('/<int:visitor_id>/approve', methods=['PUT'])
@jwt_required()
def approve_visitor(visitor_id):
    """
    允許訪客進入（住戶）
    ---
    tags:
      - Resident - Visitor
    security:
      - Bearer: []
    parameters:
      - in: path
        name: visitor_id
        type: integer
        required: true
    responses:
      200:
        description: 已允許訪客，管理員可放行
      400:
        description: 狀態不符（需為 notified）
      403:
        description: 僅住戶可使用
      404:
        description: 找不到訪客
    """
    resident, org_id = _get_resident()
    if not resident:
        return jsonify({'error': '僅住戶可使用此功能'}), 403

    visitor = Visitor.query.filter_by(
        id=visitor_id, resident_id=resident.id, organization_id=org_id,
    ).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404

    if visitor.status != VisitorStatus.notified:
        return jsonify({'error': f'無法操作：目前狀態為 {visitor.status.value}，需為 notified'}), 400

    visitor.status = VisitorStatus.approved
    visitor.responded_at = _utc_now()
    push_admin_notification(
        org_id, 'visitor_responded', '訪客已獲允許',
        f'住戶 {resident.unit_code} 已允許訪客 {visitor.visitor_name} 進入，請協助放行',
        'visitor', visitor.id,
    )
    db.session.commit()

    return jsonify({'message': '已允許訪客，管理員可放行', 'visitor': visitor.to_dict(include_timeline=True)}), 200


@resident_visitor_bp.route('/<int:visitor_id>/deny', methods=['PUT'])
@jwt_required()
def deny_visitor(visitor_id):
    """
    拒絕訪客進入（住戶）
    ---
    tags:
      - Resident - Visitor
    security:
      - Bearer: []
    parameters:
      - in: path
        name: visitor_id
        type: integer
        required: true
    responses:
      200:
        description: 已拒絕訪客
      400:
        description: 狀態不符（需為 notified）
      403:
        description: 僅住戶可使用
      404:
        description: 找不到訪客
    """
    resident, org_id = _get_resident()
    if not resident:
        return jsonify({'error': '僅住戶可使用此功能'}), 403

    visitor = Visitor.query.filter_by(
        id=visitor_id, resident_id=resident.id, organization_id=org_id,
    ).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404

    if visitor.status != VisitorStatus.notified:
        return jsonify({'error': f'無法操作：目前狀態為 {visitor.status.value}，需為 notified'}), 400

    visitor.status = VisitorStatus.denied
    visitor.responded_at = _utc_now()
    push_admin_notification(
        org_id, 'visitor_responded', '訪客已被拒絕',
        f'住戶 {resident.unit_code} 已拒絕訪客 {visitor.visitor_name} 進入',
        'visitor', visitor.id,
    )
    db.session.commit()

    return jsonify({'message': '已拒絕訪客', 'visitor': visitor.to_dict(include_timeline=True)}), 200
