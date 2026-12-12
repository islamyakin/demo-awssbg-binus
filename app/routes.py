from __future__ import annotations

import hashlib
import hmac
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from math import ceil

from flask import Blueprint, abort, current_app, flash, get_flashed_messages, jsonify, redirect, render_template, request, session, url_for
from flask_wtf.csrf import generate_csrf
from botocore.exceptions import BotoCoreError, ClientError
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError

from . import ratelimit
from .mail import send_cancel_link, send_confirmation
from .models import EmailJob, Registrant, db
from .playground import PlaygroundError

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
        {"posterUrl": poster_url, "posterError": poster_error, "total": total, "csrf": generate_csrf(), "flashes": flashes,
         "emailQueue": current_app.extensions["email_queue"].enabled and bool(current_app.config.get("SMTP_HOST"))},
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
    poster = current_app.extensions["poster_store"].email_image() if cfg.get("SMTP_HOST") else None
    sent = send_confirmation(
        cfg, name, email, poster=poster, site_url=request.url_root.rstrip("/") + "/", cancel_url=_cancel_url(email)
    )
    return _reply(True, f"Terima kasih, {name}. Pendaftaranmu sudah tercatat." + (f" Email konfirmasi dikirim ke {email}." if sent else ""), 200)


def _cancel_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="batal")


def _cancel_url(email: str) -> str:
    return url_for("main.cancel_page", token=_cancel_serializer().dumps(email), _external=True)


def _mask(email: str) -> str:
    user, _, host = email.partition("@")
    return f"{user[:2]}{'*' * max(len(user) - 2, 1)}@{host}"


@bp.post("/batal")
def cancel_request():
    """Minta link pembatalan. Jawabannya selalu sama, supaya orang tidak bisa memeriksa siapa yang sudah terdaftar."""
    cfg = current_app.config
    email = request.form.get("email", "").strip().lower()
    if not EMAIL_RE.fullmatch(email) or len(email) > 120:
        return _reply(False, "Tulis email yang pakai @.", 400)
    digest = hashlib.sha256(email.encode()).hexdigest()[:32]
    wait = ratelimit.hit(
        [(f"cip:{request.remote_addr}", cfg["RATE_LIMIT_CANCEL_IP"]), (f"cem:{digest}", cfg["RATE_LIMIT_CANCEL_EMAIL"])],
        cfg["RATE_WINDOW_SECONDS"],
    )
    if wait:
        return _reply(False, f"Terlalu banyak permintaan. Coba lagi sekitar {ceil(wait / 60)} menit lagi.", 429, {"Retry-After": str(wait)})
    if db.session.scalar(db.select(Registrant.id).where(Registrant.email == email)):
        send_cancel_link(cfg, email, _cancel_url(email))
    return _reply(True, "Kalau email itu terdaftar, link pembatalan sudah dikirim. Cek inbox dan folder spam.", 200)


def _cancel_email(token: str):
    try:
        return _cancel_serializer().loads(token, max_age=3600)
    except BadSignature:
        return None


@bp.get("/batal/<token>")
def cancel_page(token):
    email = _cancel_email(token)
    return render_page({"cancel": {"valid": bool(email), "email": _mask(email) if email else "", "token": token}, "csrf": generate_csrf()})


@bp.post("/batal/<token>")
def cancel_confirm(token):
    email = _cancel_email(token)
    if not email:
        return _reply(False, "Link sudah kedaluwarsa atau tidak valid. Minta link baru dari halaman pendaftaran.", 400)
    db.session.execute(db.delete(Registrant).where(Registrant.email == email))
    db.session.commit()
    return _reply(True, "Pendaftaranmu sudah dibatalkan dan datamu dihapus.", 200)


# ---------- S3 playground ----------

def _visitor() -> str:
    """Tiap browser dapat id acak di cookie sesi, dan hanya melihat prefix S3 miliknya."""
    if "pg" not in session:
        session["pg"] = uuid.uuid4().hex
    return session["pg"]


def _pg_json(**kw):
    return jsonify(ok=True, **kw)


def _pg_error(e: PlaygroundError):
    return jsonify(ok=False, message=e.message), e.status


def _pg_limited():
    cfg = current_app.config
    wait = ratelimit.hit([(f"pg:{request.remote_addr}", cfg["RATE_LIMIT_PLAYGROUND"])], cfg["RATE_WINDOW_SECONDS"])
    if wait:
        resp = jsonify(ok=False, message=f"Terlalu banyak percobaan. Coba lagi sekitar {ceil(wait / 60)} menit lagi.")
        resp.status_code = 429
        resp.headers["Retry-After"] = str(wait)
        return resp
    return None


@bp.get("/playground/files")
def pg_list():
    pg = current_app.extensions["playground"]
    try:
        files, ops = pg.list(_visitor())
    except PlaygroundError as e:
        return _pg_error(e)
    return _pg_json(files=files, ops=ops, bucket=pg.bucket, limits={"files": pg.max_files, "bytes": pg.max_bytes})


@bp.post("/playground/upload-url")
def pg_upload_url():
    """Beri browser izin untuk mengunggah satu file langsung ke S3. File itu sendiri tidak pernah lewat app."""
    if (limited := _pg_limited()) is not None:
        return limited
    pg = current_app.extensions["playground"]
    try:
        size = int(request.form.get("size", "0"))
    except ValueError:
        size = 0
    try:
        name, post, ops = pg.upload_ticket(_visitor(), request.form.get("name", ""), size)
    except PlaygroundError as e:
        return _pg_error(e)
    return _pg_json(name=name, url=post["url"], fields=post["fields"], ops=ops)


@bp.post("/playground/files/delete")
def pg_delete():
    if (limited := _pg_limited()) is not None:
        return limited
    pg = current_app.extensions["playground"]
    try:
        ops = pg.delete(_visitor(), request.form.get("name", ""))
        files, more = pg.list(_visitor())
    except PlaygroundError as e:
        return _pg_error(e)
    return _pg_json(message="File dihapus dari S3.", files=files, ops=ops + more)


# ---------- Playground email: kirim lewat antrean SQS ----------

def _iso(d):
    if d is None:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()


@bp.post("/email-playground/send")
def emailpg_send():
    """Masukkan satu email uji ke antrean SQS. Yang mengirim email nanti worker, bukan request ini."""
    cfg = current_app.config
    queue = current_app.extensions["email_queue"]
    if not queue.enabled or not cfg.get("SMTP_HOST"):
        return jsonify(ok=False, message="Playground email belum aktif."), 503
    email = request.form.get("email", "").strip().lower()
    if not EMAIL_RE.fullmatch(email) or len(email) > 120:
        return jsonify(ok=False, message="Tulis email yang pakai @."), 400
    # Batas per IP, per fingerprint (kalau valid), dan per penerima, supaya form ini tidak bisa dipakai membanjiri inbox orang.
    rules = [
        (f"epi:{request.remote_addr}", cfg["RATE_LIMIT_EMAILPG_IP"]),
        (f"ept:{hashlib.sha256(email.encode()).hexdigest()[:32]}", cfg["RATE_LIMIT_EMAILPG_TO"]),
    ]
    fingerprint = request.form.get("fingerprint", "").strip().lower()
    if FINGERPRINT_RE.fullmatch(fingerprint):
        rules.append((f"epf:{fingerprint}", cfg["RATE_LIMIT_EMAILPG_FP"]))
    wait = ratelimit.hit(rules, cfg["RATE_WINDOW_SECONDS"])
    if wait:
        return jsonify(ok=False, message=f"Terlalu banyak percobaan atau email itu baru saja dikirimi. Coba lagi sekitar {ceil(wait / 60)} menit lagi."), 429, {"Retry-After": str(wait)}
    db.session.execute(db.delete(EmailJob).where(EmailJob.created_at < datetime.now(timezone.utc) - timedelta(days=1)))
    job = EmailJob(id=uuid.uuid4().hex, email=email)
    db.session.add(job)
    db.session.commit()
    try:
        message_id = queue.send({"job": job.id, "to": email, "site_url": request.url_root.rstrip("/") + "/"})
    except (BotoCoreError, ClientError):
        log.exception("SendMessage gagal untuk job %s", job.id)
        job.status, job.error = "gagal", "SendMessage ke SQS gagal"
        db.session.commit()
        return jsonify(ok=False, message="Tidak bisa memasukkan pesan ke antrean. Cek izin sqs:SendMessage di IAM role."), 502
    ops = [{"api": "SendMessage", "detail": f"Queue={queue.name} MessageId={message_id}", "ok": True}]
    return jsonify(ok=True, job=job.id, queue=queue.name, ops=ops, message="Masuk antrean.")


@bp.get("/email-playground/jobs/<job_id>")
def emailpg_job(job_id):
    job = db.session.get(EmailJob, job_id) if len(job_id) == 32 else None
    if job is None:
        return jsonify(ok=False, message="Job tidak ditemukan."), 404
    final = job.status == "gagal" or job.deleted_at is not None
    return jsonify(
        ok=True, id=job.id, email=_mask(job.email), status=job.status, attempts=job.attempts, error=job.error,
        maxAttempts=current_app.config["EMAIL_MAX_ATTEMPTS"], created=_iso(job.created_at), received=_iso(job.received_at),
        sent=_iso(job.sent_at), deleted=_iso(job.deleted_at), final=final,
        depth=None if final else current_app.extensions["email_queue"].depth(),
    )


@bp.post("/admin/test-email")
def admin_test_email():
    """Kirim email uji ke satu alamat tanpa mendaftarkannya dan tanpa menyentuh database.

    Butuh header `Authorization: Bearer <ADMIN_TOKEN>`. Tanpa ADMIN_TOKEN di environment, endpoint ini tidak ada (404).
    Percobaan dihitung per IP sebelum token diperiksa, jadi menebak token juga dibatasi.
    """
    cfg = current_app.config
    if not cfg["ADMIN_TOKEN"]:
        abort(404)
    wait = ratelimit.hit([(f"adm:{request.remote_addr}", cfg["RATE_LIMIT_ADMIN"])], cfg["RATE_WINDOW_SECONDS"])
    if wait:
        return jsonify(ok=False, message=f"Terlalu banyak percobaan. Coba lagi sekitar {ceil(wait / 60)} menit lagi."), 429, {"Retry-After": str(wait)}
    given = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), cfg["ADMIN_TOKEN"].encode()):
        return jsonify(ok=False, message="Token salah."), 401
    email = request.form.get("email", "").strip().lower()
    if not EMAIL_RE.fullmatch(email) or len(email) > 120:
        return jsonify(ok=False, message="Email tidak valid."), 400
    kind = request.form.get("jenis", "konfirmasi")
    if kind == "batal":
        sent = send_cancel_link(cfg, email, _cancel_url(email), subject_prefix="[Tes] ")
    elif kind == "konfirmasi":
        poster = current_app.extensions["poster_store"].email_image()
        sent = send_confirmation(
            cfg, request.form.get("nama", "Tes").strip()[:80] or "Tes", email, poster=poster,
            site_url=request.url_root.rstrip("/") + "/", cancel_url=_cancel_url(email), subject_prefix="[Tes] ",
        )
    else:
        return jsonify(ok=False, message="jenis harus konfirmasi atau batal."), 400
    if not sent:
        return jsonify(ok=False, message="Email gagal dikirim. Cek SMTP_HOST dan kredensial SMTP, lalu lihat log app."), 502
    return jsonify(ok=True, message=f"Email {kind} uji terkirim ke {email}. Tidak ada data yang disimpan.")


@bp.get("/health")
def health():
    """Dipakai load balancer atau cek manual. 503 kalau database tidak bisa dihubungi."""
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        log.exception("Health check gagal")
        return {"status": "error"}, 503
    return {"status": "ok"}
