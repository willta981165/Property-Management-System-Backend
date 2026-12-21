from flask import Blueprint, jsonify, g

from ..extensions import db
from ..models.admin_notification import AdminNotification
from ..utils.decorators import admin_required

admin_notifications_bp = Blueprint('admin_notifications', __name__)


@admin_notifications_bp.route('', methods=['GET'])
@admin_required
def list_notifications():
    """
    管理員鈴鐺通知列表
    ---
    tags:
      - Admin - Notifications
    security:
      - Bearer: []
    responses:
      200:
        description: 最新 50 筆通知及未讀數量
        schema:
          type: object
          properties:
            unread_count:
              type: integer
            notifications:
              type: array
              items:
                type: object
                properties:
                  id:
                    type: integer
                  type:
                    type: string
                    example: repair_submitted
                  title:
                    type: string
                  body:
                    type: string
                  is_read:
                    type: boolean
                  related_type:
                    type: string
                  related_id:
                    type: integer
                  created_at:
                    type: string
      403:
        description: 非管理員 token
    """
    org_id = g.org_id

    notifications = (
        AdminNotification.query
        .filter_by(organization_id=org_id)
        .order_by(AdminNotification.created_at.desc())
        .limit(50)
        .all()
    )
    unread_count = AdminNotification.query.filter_by(
        organization_id=org_id, is_read=False
    ).count()

    return jsonify({
        'unread_count': unread_count,
        'notifications': [n.to_dict() for n in notifications],
    }), 200


@admin_notifications_bp.route('/<int:notification_id>/read', methods=['PATCH'])
@admin_required
def mark_one_read(notification_id):
    """
    單筆通知標為已讀（管理員）
    ---
    tags:
      - Admin - Notifications
    security:
      - Bearer: []
    parameters:
      - in: path
        name: notification_id
        type: integer
        required: true
    responses:
      200:
        description: 已標為已讀
        schema:
          type: object
          properties:
            message:
              type: string
      403:
        description: 非管理員 token
      404:
        description: 找不到該通知
    """
    notification = AdminNotification.query.filter_by(
        id=notification_id,
        organization_id=g.org_id,
    ).first()
    if not notification:
        return jsonify({'error': '找不到該通知'}), 404

    notification.is_read = True
    db.session.commit()
    return jsonify({'message': '已標為已讀'}), 200


@admin_notifications_bp.route('/read-all', methods=['PATCH'])
@admin_required
def mark_all_read():
    """
    全部標為已讀（鈴鐺歸零）
    ---
    tags:
      - Admin - Notifications
    security:
      - Bearer: []
    responses:
      200:
        description: 全部標為已讀成功
        schema:
          type: object
          properties:
            message:
              type: string
              example: 全部通知已標為已讀
      403:
        description: 非管理員 token
    """
    org_id = g.org_id

    AdminNotification.query.filter_by(
        organization_id=org_id, is_read=False
    ).update({'is_read': True}, synchronize_session=False)
    db.session.commit()

    return jsonify({'message': '全部通知已標為已讀'}), 200
