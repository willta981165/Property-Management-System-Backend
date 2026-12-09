import enum
from datetime import datetime, timezone
from ..extensions import db


class VisitorStatus(enum.Enum):
    registered = 'registered'
    notified = 'notified'
    approved = 'approved'
    denied = 'denied'
    inside = 'inside'
    departed = 'departed'


class Visitor(db.Model):
    __tablename__ = 'visitors'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=False)
    resident_id = db.Column(db.Integer, db.ForeignKey('residents.id'), nullable=False)
    registered_by_id = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=False)
    visitor_name = db.Column(db.String(100), nullable=False)
    visitor_phone = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(
        db.Enum(VisitorStatus), nullable=False, default=VisitorStatus.registered,
    )
    registered_at = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    notified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    responded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    arrived_at = db.Column(db.DateTime(timezone=True), nullable=True)
    departed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    resident = db.relationship(
        'Resident', backref=db.backref('visitors', cascade='all, delete-orphan'), lazy=True,
    )
    registered_by = db.relationship('Admin', lazy=True)

    def _build_timeline(self):
        events = [
            {'status': 'registered', 'label': '已登記', 'timestamp': self.registered_at},
            {'status': 'notified', 'label': '已通知', 'timestamp': self.notified_at},
        ]
        if self.responded_at:
            if self.status == VisitorStatus.denied:
                events.append({'status': 'denied', 'label': '已拒絕', 'timestamp': self.responded_at})
            else:
                events.append({'status': 'approved', 'label': '已允許', 'timestamp': self.responded_at})
        if self.arrived_at:
            events.append({'status': 'inside', 'label': '已報到', 'timestamp': self.arrived_at})
        if self.departed_at:
            events.append({'status': 'departed', 'label': '已離場', 'timestamp': self.departed_at})
        return [
            {
                'status': e['status'],
                'label': e['label'],
                'timestamp': e['timestamp'].isoformat() if e['timestamp'] else None,
                'completed': e['timestamp'] is not None,
            }
            for e in events
        ]

    def to_dict(self, include_timeline=False):
        r = self.resident
        data = {
            'id': self.id,
            'visitor_name': self.visitor_name,
            'visitor_phone': self.visitor_phone,
            'reason': self.reason,
            'notes': self.notes,
            'status': self.status.value if self.status else None,
            'resident': {
                'id': r.id,
                'name': r.name,
                'unit_code': r.unit_code,
            } if r else None,
            'registered_by': {
                'id': self.registered_by.id,
                'name': self.registered_by.name,
            } if self.registered_by else None,
            'registered_at': self.registered_at.isoformat() if self.registered_at else None,
            'notified_at': self.notified_at.isoformat() if self.notified_at else None,
            'responded_at': self.responded_at.isoformat() if self.responded_at else None,
            'arrived_at': self.arrived_at.isoformat() if self.arrived_at else None,
            'departed_at': self.departed_at.isoformat() if self.departed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_timeline:
            data['status_timeline'] = self._build_timeline()
        return data
