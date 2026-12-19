# Callers: run.py imports create_app from here. All blueprints registered here.
# Change: add logs dir double-check + global before/after_request log hooks.
# User instruction: "建立log機制...在本地產一個資料夾放logging.txt...每天晚上12點撥離成logging0719.txt"
import logging
import os
import time

from flask import Flask, g
from flask import request as flask_request
from flask_cors import CORS
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request
from flasgger import Swagger

from .config import get_config
from .extensions import db, jwt, bcrypt, migrate
from .utils.logger import LOG_DIR, app_logger

_swagger_template = {
    "swagger": "2.0",
    "info": {
        "title": "社區管理系統 API",
        "description": "Civic App 後端 API 文件",
        "version": "1.0.0",
    },
    "securityDefinitions": {
        "Bearer": {
            "type": "apiKey",
            "name": "Authorization",
            "in": "header",
            "description": "格式：Bearer <access_token>",
        }
    },
    "consumes": ["application/json"],
    "produces": ["application/json"],
    "definitions": {
        "VisitorParkingResident": {
            "type": "object",
            "properties": {
                "id":        {"type": "integer", "example": 42},
                "name":      {"type": "string",  "example": "林美玲"},
                "unit_code": {"type": "string",  "example": "A棟301"},
            },
        },
        "VisitorParkingTimelineItem": {
            "type": "object",
            "properties": {
                "status":    {"type": "string",  "example": "submitted"},
                "label":     {"type": "string",  "example": "待確認"},
                "timestamp": {"type": "string",  "example": "2026-12-15T06:30:00+00:00", "x-nullable": True},
                "completed": {"type": "boolean", "example": True},
            },
        },
        "VisitorParking": {
            "type": "object",
            "properties": {
                "id":            {"type": "integer", "example": 1},
                "visitor_name":  {"type": "string",  "example": "王小明"},
                "license_plate": {"type": "string",  "example": "ABC-1234"},
                "reserved_date": {"type": "string",  "example": "2026-12-15"},
                "start_time":    {"type": "string",  "example": "14:00"},
                "end_time":      {"type": "string",  "example": "17:00"},
                "notes":         {"type": "string",  "example": "請停 B2", "x-nullable": True},
                "status": {
                    "type": "string",
                    "enum": ["submitted", "arrived", "departed", "no_show", "cancelled"],
                    "example": "submitted",
                },
                "resident": {"$ref": "#/definitions/VisitorParkingResident"},
                "submitted_at": {"type": "string", "example": "2026-12-13T06:30:00+00:00"},
                "arrived_at":   {"type": "string", "example": None, "x-nullable": True},
                "departed_at":  {"type": "string", "example": None, "x-nullable": True},
                "created_at":   {"type": "string", "example": "2026-12-13T06:30:00+00:00"},
                "updated_at":   {"type": "string", "example": "2026-12-13T06:30:00+00:00"},
            },
        },
        "VisitorParkingWithTimeline": {
            "allOf": [
                {"$ref": "#/definitions/VisitorParking"},
                {
                    "type": "object",
                    "properties": {
                        "status_timeline": {
                            "type": "array",
                            "items": {"$ref": "#/definitions/VisitorParkingTimelineItem"},
                        },
                    },
                },
            ],
        },
        "ErrorResponse": {
            "type": "object",
            "properties": {
                "error": {"type": "string", "example": "只有待確認狀態可以標記報到"},
            },
        },
    },
}

_swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": "apispec",
            "route": "/apispec.json",
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/api/docs",
}


def create_app(env=None):
    # --- logs 目錄 double-check（已存在則不重建，參考 energy-dashboard application.py 模式）---
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR, exist_ok=True)

    upload_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads', 'announcements')
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir, exist_ok=True)

    app = Flask(__name__)
    app.config.from_object(get_config(env))

    CORS(app)
    Swagger(app, config=_swagger_config, template=_swagger_template)

    db.init_app(app)
    jwt.init_app(app)
    bcrypt.init_app(app)
    migrate.init_app(app, db)

    # --- 全域 request log ---
    @app.before_request
    def _before():
        g.req_start = time.time()
        try:
            verify_jwt_in_request(optional=True)
            claims = get_jwt()
            g.log_user_id   = get_jwt_identity()
            g.log_user_type = claims.get('user_type', '-')
            g.log_org_id    = claims.get('org_id', '-')
        except Exception:
            g.log_user_id   = '-'
            g.log_user_type = '-'
            g.log_org_id    = '-'

    @app.after_request
    def _after(response):
        ms  = int((time.time() - g.get('req_start', time.time())) * 1000)
        ip  = flask_request.headers.get('X-Forwarded-For', flask_request.remote_addr)
        uid = g.get('log_user_id', '-') or '-'
        ut  = g.get('log_user_type', '-') or '-'
        oid = g.get('log_org_id', '-') or '-'
        lvl = logging.WARNING if response.status_code >= 400 else logging.INFO
        app_logger.log(
            lvl,
            f"[REQUEST] {flask_request.method} {flask_request.path} | "
            f"ip={ip} | user_id={uid} | user_type={ut} | org_id={oid} | "
            f"status={response.status_code} | ms={ms}ms",
        )
        return response

    from .routes.auth import auth_bp
    from .routes.admin import admin_bp
    from .routes.org import org_bp
    from .routes.admin_facility import admin_facility_bp
    from .routes.admin_booking import admin_booking_bp
    from .routes.admin_repair import admin_repair_bp
    from .routes.admin_qr import admin_qr_bp
    from .routes.admin_parcel import admin_parcel_bp
    from .routes.resident_booking import resident_booking_bp
    from .routes.resident_repair import resident_repair_bp
    from .routes.resident_qr import resident_qr_bp
    from .routes.resident_parcel import resident_parcel_bp
    from .routes.admin_announcement import admin_announcement_bp, admin_announcement_category_bp
    from .routes.resident_announcement import resident_announcement_bp
    from .routes.resident_dashboard import resident_dashboard_bp
    from .routes.resident_notification import resident_notification_bp
    from .routes.admin_dashboard import admin_dashboard_bp
    from .routes.admin_notifications import admin_notifications_bp
    from .routes.admin_visitor import admin_visitor_bp
    from .routes.resident_visitor import resident_visitor_bp
    from .routes.admin_visitor_parking import admin_visitor_parking_bp
    from .routes.resident_visitor_parking import resident_visitor_parking_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(org_bp, url_prefix='/api/org')
    app.register_blueprint(admin_facility_bp, url_prefix='/api/admin/facilities')
    app.register_blueprint(admin_booking_bp, url_prefix='/api/admin')
    app.register_blueprint(admin_repair_bp, url_prefix='/api/admin')
    app.register_blueprint(admin_qr_bp, url_prefix='/api/admin')
    app.register_blueprint(admin_parcel_bp, url_prefix='/api/admin/parcels')
    app.register_blueprint(resident_booking_bp, url_prefix='/api')
    app.register_blueprint(resident_repair_bp, url_prefix='/api')
    app.register_blueprint(resident_qr_bp, url_prefix='/api')
    app.register_blueprint(resident_parcel_bp, url_prefix='/api/resident/parcels')
    app.register_blueprint(admin_announcement_bp,          url_prefix='/api/admin/announcements')
    app.register_blueprint(admin_announcement_category_bp, url_prefix='/api/admin/announcement-categories')
    app.register_blueprint(resident_announcement_bp,       url_prefix='/api/resident/announcements')
    app.register_blueprint(resident_dashboard_bp,          url_prefix='/api/resident/dashboard')
    app.register_blueprint(resident_notification_bp,       url_prefix='/api/resident/notifications')
    app.register_blueprint(admin_dashboard_bp,             url_prefix='/api/admin/dashboard')
    app.register_blueprint(admin_notifications_bp,         url_prefix='/api/admin/notifications')
    app.register_blueprint(admin_visitor_bp,               url_prefix='/api/admin/visitors')
    app.register_blueprint(resident_visitor_bp,            url_prefix='/api/resident/visitors')
    app.register_blueprint(admin_visitor_parking_bp,       url_prefix='/api/admin/visitor-parking')
    app.register_blueprint(resident_visitor_parking_bp,    url_prefix='/api/resident/visitor-parking')

    @app.get('/health')
    def health():
        """
        健康檢查
        ---
        tags:
          - System
        responses:
          200:
            description: 服務正常運作
            schema:
              type: object
              properties:
                status:
                  type: string
                  example: ok
        """
        return {'status': 'ok'}, 200

    return app
