from __future__ import annotations

import logging

import boto3

from flask import Flask, jsonify, request
from flask_wtf.csrf import CSRFProtect
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .cli import register_cli
from .config import load_config
from .models import db
from .routes import bp, render_page
from .emailqueue import EmailQueue
from .playground import Playground
from .storage import PosterStore

csrf = CSRFProtect()

ERRORS = {
    400: "Permintaan tidak valid. Muat ulang halaman lalu coba lagi.",
    404: "Halaman tidak ditemukan.",
    405: "Metode tidak diizinkan.",
}


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(load_config())
    app.config.update(overrides or {})
    if app.config["BEHIND_HTTPS_PROXY"]:
        # Satu proxy (ALB) di depan. Tanpa ini request.is_secure salah dan CSRF tidak mengecek Referer.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    db.init_app(app)
    csrf.init_app(app)
    app.extensions["poster_store"] = PosterStore(
        app.config["BUCKET"], app.config["POSTER_KEY"], app.config["AWS_REGION"], app.config["POSTER_URL_EXPIRES"]
    )
    app.extensions["playground"] = Playground(
        app.extensions["poster_store"].client,
        app.config["BUCKET"],
        app.config["PLAYGROUND_MAX_FILES"],
        app.config["PLAYGROUND_MAX_BYTES"],
        app.config["PLAYGROUND_URL_EXPIRES"],
    )
    app.extensions["email_queue"] = EmailQueue(
        boto3.client("sqs", region_name=app.config["AWS_REGION"]) if app.config["EMAIL_QUEUE_URL"] else None,
        app.config["EMAIL_QUEUE_URL"],
    )
    app.register_blueprint(bp)
    # Endpoint admin memakai token di header, bukan cookie sesi, jadi CSRF tidak berlaku untuknya.
    csrf.exempt(app.view_functions["main.admin_test_email"])
    register_cli(app)

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        # Poster dimuat dari S3 lewat presigned URL, jadi img-src membolehkan amazonaws.com.
        # data: di img-src untuk ikon CSS kecil bawaan kit tampilan (mask dan panah). Script, style dan font tetap 'self'.
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: https://*.amazonaws.com; "
            # Upload playground dikirim browser langsung ke bucket ini (presigned POST).
            f"connect-src 'self' https://{app.config['BUCKET']}.s3.{app.config['AWS_REGION']}.amazonaws.com; frame-ancestors 'none'",
        )
        return resp

    @app.errorhandler(HTTPException)
    def http_error(e):
        message = ERRORS.get(e.code, "Terjadi kesalahan.")
        if request.accept_mimetypes.best == "application/json":  # fetch dari halaman (misalnya token CSRF salah)
            return jsonify(ok=False, message=message), e.code
        return render_page({"error": {"code": e.code, "message": message}}, e.code)

    @app.errorhandler(Exception)
    def server_error(e):
        app.logger.exception("Unhandled error")
        return render_page({"error": {"code": 500, "message": "Terjadi kesalahan di server."}}, 500)

    with app.app_context():
        db.create_all()  # cukup untuk satu tabel. Pakai Alembic kalau skema mulai berubah.
    return app
