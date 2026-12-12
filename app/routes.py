from __future__ import annotations

import logging
import re
from math import ceil

from flask import Blueprint, current_app, flash, get_flashed_messages, jsonify, redirect, render_template, request, url_for
from flask_wtf.csrf import generate_csrf
from sqlalchemy.exc import IntegrityError

from . import ratelimit
from .mail import send_confirmation
from .models import Registrant, db

log = logging.getLogger(__name__)
bp = Blueprint("main", __name__)
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
FINGERPRINT_RE = re.compile(r"[0-9a-f]{32}")  # visitorId FingerprintJS: 32 karakter hex


def render_page(boot: dict, status: int = 200):
    """Semua halaman dirender React (Kumo) di browser. Server hanya mengirim datanya lewat JSON di boot."""
    boot = {"title": current_app.config["EVENT_TITLE"], "subtitle": current_app.config["EVENT_SUBTITLE"], **boot}
    return render_template("page.html", boot=boot), status


def _page(status: int = 200):
    poster_url, poster_error = current_app.extensions["poster_store"].url()
    total = db.session.scalar(db.select(db.func.count(Registrant.id)))
    flashes = [list(m) for m in get_flashed_messages(with_categories=True)]
    return render_page(
        {"posterUrl": poster_url, "posterError": poster_error, "total": total, "csrf": generate_csrf(), "flashes": flashes},
        status,
    )


def _reply(ok: bool, message: str, status: int, headers: dict | None = None):
    """JSON untuk fetch dari halaman, atau flash lalu halaman penuh untuk form biasa."""
    if request.accept_mimetypes.best == "application/json":
        resp = jsonify(ok=ok, message=message)
        resp.status_code = status
    else:
        flash(message, "ok" if ok else "error")
        resp = redirect(url_for("main.index")) if ok else current_app.make_response(_page(status))
    for k, v in (headers or {}).items():
        resp.headers[k] = v
    return resp


@bp.get("/")
def index():
    return _page()


@bp.post("/daftar")
def daftar():
    cfg = current_app.config
    # Fingerprint dikirim browser, jadi bisa dipalsukan. Ini batas lunak untuk menahan pengiriman berulang,
    # bukan perlindungan penuh. Tanpa fingerprint yang valid, hanya batas per IP yang berlaku.
    fingerprint = request.form.get("fingerprint", "").strip().lower()
    rules = [(f"ip:{request.remote_addr}", cfg["RATE_LIMIT_IP"])]
    if FINGERPRINT_RE.fullmatch(fingerprint):
        rules.append((f"fp:{fingerprint}", cfg["RATE_LIMIT_FINGERPRINT"]))
    wait = ratelimit.hit(rules, cfg["RATE_WINDOW_SECONDS"])
    if wait:
        return _reply(False, f"Terlalu banyak percobaan. Coba lagi sekitar {ceil(wait / 60)} menit lagi.", 429, {"Retry-After": str(wait)})

    name = request.form.get("nama", "").strip()
    email = request.form.get("email", "").strip().lower()
    if not name or len(name) > 80 or len(email) > 120 or not EMAIL_RE.fullmatch(email):
        return _reply(False, "Nama dan email harus diisi dengan benar.", 400)
    db.session.add(Registrant(name=name, email=email))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _reply(False, "Email ini sudah terdaftar.", 409)
    sent = send_confirmation(cfg, name, email)
    return _reply(True, f"Terima kasih, {name}. Pendaftaranmu sudah tercatat." + (f" Email konfirmasi dikirim ke {email}." if sent else ""), 200)


@bp.get("/health")
def health():
    """Dipakai load balancer atau cek manual. 503 kalau database tidak bisa dihubungi."""
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        log.exception("Health check gagal")
        return {"status": "error"}, 503
    return {"status": "ok"}
