from __future__ import annotations

import logging
import re

from flask import Blueprint, current_app, flash, redirect, render_template, url_for, request
from sqlalchemy.exc import IntegrityError

from .mail import send_confirmation
from .models import Registrant, db

log = logging.getLogger(__name__)
bp = Blueprint("main", __name__)
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _page(status: int = 200):
    poster_url, poster_error = current_app.extensions["poster_store"].url()
    total = db.session.scalar(db.select(db.func.count(Registrant.id)))
    return render_template("index.html", poster_url=poster_url, poster_error=poster_error, total=total), status


@bp.get("/")
def index():
    return _page()


@bp.post("/daftar")
def daftar():
    name = request.form.get("nama", "").strip()
    email = request.form.get("email", "").strip().lower()
    if not name or len(name) > 80 or len(email) > 120 or not EMAIL_RE.fullmatch(email):
        flash("Nama dan email harus diisi dengan benar.", "error")
        return _page(400)
    db.session.add(Registrant(name=name, email=email))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Email ini sudah terdaftar.", "error")
        return _page(409)
    sent = send_confirmation(current_app.config, name, email)
    flash(f"Terima kasih, {name}. Pendaftaranmu sudah tercatat." + (f" Email konfirmasi dikirim ke {email}." if sent else ""), "ok")
    return redirect(url_for("main.index"))


@bp.get("/health")
def health():
    """Dipakai load balancer atau cek manual. 503 kalau database tidak bisa dihubungi."""
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        log.exception("Health check gagal")
        return {"status": "error"}, 503
    return {"status": "ok"}
