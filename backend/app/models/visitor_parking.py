import enum
from datetime import datetime, timezone
from ..extensions import db


class VisitorParkingStatus(enum.Enum):
    submitted = 'submitted'
    arrived = 'arrived'
    departed = 'departed'
    no_show = 'no_show'
    cancelled = 'cancelled'


class VisitorParking(db.Model):
    __tablename__ = 'visitor_parkings'

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id'), nullable=False)
    resident_id = db.Column(db.Integer, db.ForeignKey('residents.id'), nullable=False)
    visitor_name = db.Column(db.String(100), nullable=False)
    license_plate = db.Column(db.String(20), nullable=False)
    reserved_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(
        db.Enum(VisitorParkingStatus), nullable=False,
        default=VisitorParkingStatus.submitted,
    )
    submitted_at = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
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
        'Resident', backref=db.backref('visitor_parkings', cascade='all, delete-orphan'), lazy=True,
    )

    def _build_timeline(self):
        events = [
            {'status': 'submitted', 'label': '待確認', 'timestamp': self.submitted_at},
        ]
        if self.status == VisitorParkingStatus.arrived:
            events.append({'status': 'arrived', 'label': '已報到', 'timestamp': self.arrived_at})
        elif self.status == VisitorParkingStatus.departed:
            events.append({'status': 'arrived', 'label': '已報到', 'timestamp': self.arrived_at})
            events.append({'status': 'departed', 'label': '已離場', 'timestamp': self.departed_at})
        elif self.status == VisitorParkingStatus.no_show:
            events.append({'status': 'no_show', 'label': '未到場', 'timestamp': None})
        elif self.status == VisitorParkingStatus.cancelled:
            events.append({'status': 'cancelled', 'label': '已取消', 'timestamp': None})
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
            'license_plate': self.license_plate,
            'reserved_date': self.reserved_date.isoformat() if self.reserved_date else None,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'notes': self.notes,
            'status': self.status.value if self.status else None,
            'resident': {
                'id': r.id,
                'name': r.name,
                'unit_code': r.unit_code,
            } if r else None,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
            'arrived_at': self.arrived_at.isoformat() if self.arrived_at else None,
            'departed_at': self.departed_at.isoformat() if self.departed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_timeline:
            data['status_timeline'] = self._build_timeline()
        return data
