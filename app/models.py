from __future__ import annotations

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def _now():
    return datetime.now(timezone.utc)


class Registrant(db.Model):
    __tablename__ = "registrants"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_now)


class RateHit(db.Model):
    """Satu percobaan daftar. key berbentuk "fp:<fingerprint>" atau "ip:<alamat>"."""

    __tablename__ = "rate_hits"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_now, index=True)


class EmailJob(db.Model):
    """Satu email dari playground yang lewat antrean SQS. Worker mengisi waktu tiap langkah."""

    __tablename__ = "email_jobs"

    id = db.Column(db.String(32), primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="masuk antrean")
    attempts = db.Column(db.Integer, nullable=False, default=0)
    error = db.Column(db.String(200))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_now, index=True)
    received_at = db.Column(db.DateTime(timezone=True))
    sent_at = db.Column(db.DateTime(timezone=True))
    deleted_at = db.Column(db.DateTime(timezone=True))
