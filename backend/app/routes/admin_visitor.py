from datetime import datetime, timezone, timedelta

from flask import Blueprint, request, jsonify, g
from flask_jwt_extended import get_jwt_identity

from ..extensions import db
from ..models.visitor import Visitor, VisitorStatus
from ..models.resident import Resident
from ..utils.decorators import admin_required
from ..utils.logger import app_logger
from ..utils.notify import push_notification

admin_visitor_bp = Blueprint('admin_visitor', __name__)


def _utc_now():
    return datetime.now(timezone.utc)


def _today_range():
    now = _utc_now()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start, end


@admin_visitor_bp.route('/today', methods=['GET'])
@admin_required
def list_today_visitors():
    """
    取得今日訪客列表（管理員）
    ---
    tags:
      - Admin - Visitor
    security:
      - Bearer: []
    parameters:
      - in: query
        name: status
        type: string
        description: 篩選狀態（registered/notified/approved/denied/inside/departed）
    responses:
      200:
        description: 今日訪客列表
    """
    start, end = _today_range()
    query = Visitor.query.filter(
        Visitor.organization_id == g.org_id,
        Visitor.registered_at >= start,
        Visitor.registered_at < end,
    )

    status_filter = request.args.get('status')
    if status_filter:
        try:
            query = query.filter(Visitor.status == VisitorStatus(status_filter))
        except ValueError:
            return jsonify({'error': f'無效的狀態值：{status_filter}'}), 400

    visitors = query.order_by(Visitor.registered_at.desc()).all()
    return jsonify({'visitors': [v.to_dict() for v in visitors]}), 200


@admin_visitor_bp.route('/history', methods=['GET'])
@admin_required
def list_history_visitors():
    """
    取得歷史訪客列表（管理員）
    ---
    tags:
      - Admin - Visitor
    security:
      - Bearer: []
    parameters:
      - in: query
        name: status
        type: string
        description: 篩選狀態（registered/notified/approved/denied/inside/departed）
    responses:
      200:
        description: 今天以前的訪客記錄，依 registered_at 倒序，回傳全部
        schema:
          type: object
          properties:
            visitors:
              type: array
              items:
                type: object
      400:
        description: 無效的狀態值
    """
    start, _ = _today_range()
    query = Visitor.query.filter(
        Visitor.organization_id == g.org_id,
        Visitor.registered_at < start,
    )

    status_filter = request.args.get('status')
    if status_filter:
        try:
            query = query.filter(Visitor.status == VisitorStatus(status_filter))
        except ValueError:
            return jsonify({'error': f'無效的狀態值：{status_filter}'}), 400

    visitors = query.order_by(Visitor.registered_at.desc()).all()
    return jsonify({'visitors': [v.to_dict() for v in visitors]}), 200


@admin_visitor_bp.route('', methods=['POST'])
@admin_required
def register_visitor():
    """
    登記新訪客（管理員）
    ---
    tags:
      - Admin - Visitor
    security:
      - Bearer: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - visitor_name
            - visitor_phone
            - reason
            - resident_id
          properties:
            visitor_name:
              type: string
            visitor_phone:
              type: string
            reason:
              type: string
            resident_id:
              type: integer
            notes:
              type: string
    responses:
      201:
        description: 訪客登記成功，通知已發送
      400:
        description: 缺少必填欄位或住戶不存在
    """
    data = request.get_json() or {}
    visitor_name = data.get('visitor_name', '').strip()
    visitor_phone = data.get('visitor_phone', '').strip()
    reason = data.get('reason', '').strip()
    resident_id = data.get('resident_id')
    notes = data.get('notes', '').strip() or None

    if not visitor_name or not visitor_phone or not reason or not resident_id:
        return jsonify({'error': 'visitor_name、visitor_phone、reason、resident_id 為必填'}), 400

    resident = Resident.query.filter_by(id=resident_id, organization_id=g.org_id).first()
    if not resident:
        return jsonify({'error': '找不到該住戶'}), 400

    now = _utc_now()
    admin_id = int(get_jwt_identity())

    visitor = Visitor(
        organization_id=g.org_id,
        resident_id=resident.id,
        registered_by_id=admin_id,
        visitor_name=visitor_name,
        visitor_phone=visitor_phone,
        reason=reason,
        notes=notes,
        status=VisitorStatus.notified,
        registered_at=now,
        notified_at=now,
    )
    db.session.add(visitor)
    db.session.flush()

    push_notification(
        org_id=g.org_id,
        resident_id=resident.id,
        ntype='visitor_notification',
        title='有訪客抵達大廳',
        body=f'{visitor_name} 在大廳等候，來訪事由：{reason}',
        related_type='visitor',
        related_id=visitor.id,
    )
    db.session.commit()

    app_logger.info(
        f'[VISITOR] registered | visitor_id={visitor.id} | resident_id={resident.id} | org_id={g.org_id}',
    )
    return jsonify({'message': '訪客登記成功，通知已發送', 'visitor': visitor.to_dict(include_timeline=True)}), 201


@admin_visitor_bp.route('/<int:visitor_id>', methods=['GET'])
@admin_required
def get_visitor(visitor_id):
    """
    取得訪客詳情（管理員）
    ---
    tags:
      - Admin - Visitor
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
      404:
        description: 找不到訪客
    """
    visitor = Visitor.query.filter_by(id=visitor_id, organization_id=g.org_id).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404
    return jsonify({'visitor': visitor.to_dict(include_timeline=True)}), 200


@admin_visitor_bp.route('/<int:visitor_id>/allow-in', methods=['PUT'])
@admin_required
def allow_visitor_in(visitor_id):
    """
    允許訪客進入（管理員）
    ---
    tags:
      - Admin - Visitor
    security:
      - Bearer: []
    parameters:
      - in: path
        name: visitor_id
        type: integer
        required: true
    responses:
      200:
        description: 訪客已報到
      400:
        description: 狀態不符（需為 approved）
      404:
        description: 找不到訪客
    """
    visitor = Visitor.query.filter_by(id=visitor_id, organization_id=g.org_id).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404

    if visitor.status != VisitorStatus.approved:
        return jsonify({'error': f'無法操作：目前狀態為 {visitor.status.value}，需為 approved'}), 400

    visitor.status = VisitorStatus.inside
    visitor.arrived_at = _utc_now()
    db.session.commit()

    app_logger.info(f'[VISITOR] allow-in | visitor_id={visitor.id} | org_id={g.org_id}')
    return jsonify({'message': '訪客已報到', 'visitor': visitor.to_dict(include_timeline=True)}), 200


@admin_visitor_bp.route('/<int:visitor_id>/checkout', methods=['PUT'])
@admin_required
def checkout_visitor(visitor_id):
    """
    登記訪客離場（管理員）
    ---
    tags:
      - Admin - Visitor
    security:
      - Bearer: []
    parameters:
      - in: path
        name: visitor_id
        type: integer
        required: true
    responses:
      200:
        description: 訪客已離場
      400:
        description: 狀態不符（需為 inside）
      404:
        description: 找不到訪客
    """
    visitor = Visitor.query.filter_by(id=visitor_id, organization_id=g.org_id).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404

    if visitor.status != VisitorStatus.inside:
        return jsonify({'error': f'無法操作：目前狀態為 {visitor.status.value}，需為 inside'}), 400

    visitor.status = VisitorStatus.departed
    visitor.departed_at = _utc_now()
    db.session.commit()

    app_logger.info(f'[VISITOR] checkout | visitor_id={visitor.id} | org_id={g.org_id}')
    return jsonify({'message': '訪客已離場', 'visitor': visitor.to_dict(include_timeline=True)}), 200


@admin_visitor_bp.route('/<int:visitor_id>/resend-notification', methods=['POST'])
@admin_required
def resend_notification(visitor_id):
    """
    重送訪客通知給住戶（管理員）
    ---
    tags:
      - Admin - Visitor
    security:
      - Bearer: []
    parameters:
      - in: path
        name: visitor_id
        type: integer
        required: true
    responses:
      200:
        description: 通知已重送
      400:
        description: 狀態不符（需為 notified 或 approved）
      404:
        description: 找不到訪客
    """
    visitor = Visitor.query.filter_by(id=visitor_id, organization_id=g.org_id).first()
    if not visitor:
        return jsonify({'error': '找不到該訪客記錄'}), 404

    if visitor.status not in (VisitorStatus.notified, VisitorStatus.approved):
        return jsonify({'error': f'無法重送：目前狀態為 {visitor.status.value}'}), 400

    visitor.notified_at = _utc_now()
    push_notification(
        org_id=g.org_id,
        resident_id=visitor.resident_id,
        ntype='visitor_notification',
        title='有訪客抵達大廳',
        body=f'{visitor.visitor_name} 在大廳等候，來訪事由：{visitor.reason}',
        related_type='visitor',
        related_id=visitor.id,
    )
    db.session.commit()

    app_logger.info(f'[VISITOR] resend-notification | visitor_id={visitor.id} | org_id={g.org_id}')
    return jsonify({'message': '通知已重送'}), 200
