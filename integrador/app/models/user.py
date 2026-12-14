from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db

class RoleConstants:
    NURSE = "nurse"
    DOCTOR = "doctor"
    AREA_MANAGER = "area_manager"
    DIRECTOR = "director"
    ADMIN = "admin"

    ALL_ROLES = [NURSE, DOCTOR, AREA_MANAGER, DIRECTOR, ADMIN]

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), nullable=False, default=RoleConstants.NURSE)
    specialty = db.Column(db.String(100), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_role(self, required_role):
        return self.role == required_role

    def has_any_role(self, *roles):
        return self.role in roles

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "full_name": self.full_name,
            "role": self.role,
            "specialty": self.specialty,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

