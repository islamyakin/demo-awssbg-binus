from __future__ import annotations

import logging
import smtplib
import ssl
from datetime import timedelta, timezone
from email.message import EmailMessage

from flask import render_template

log = logging.getLogger(__name__)

TOPICS = [
    ("Amazon VPC", "Jaringan terisolasi di AWS. Web server EC2 jalan di public subnet."),
    ("Amazon S3", "Penyimpanan file dalam bucket. Poster disimpan di bucket private."),
    ("AWS IAM", "Atur akses di AWS. Web server baca bucket lewat IAM role, tanpa access key."),
]


def deliver(cfg, msg: EmailMessage) -> str | None:
    """Kirim lewat SMTP (Amazon SES). Return None kalau terkirim, atau teks error singkat."""
    if not cfg.get("SMTP_HOST"):
        return "SMTP belum diatur"
    try:
        # ponytail: timeout 10 detik per percobaan. Di playground yang mengirim adalah worker, bukan request web.
        with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if cfg.get("SMTP_USER"):
                smtp.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
            smtp.send_message(msg)
        return None
    except smtplib.SMTPResponseException as e:
        log.exception("Gagal mengirim email ke %s", msg["To"])
        detail = e.smtp_error.decode(errors="replace") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
        return f"{e.smtp_code} {detail}"[:200]
    except (OSError, smtplib.SMTPException) as e:
        log.exception("Gagal mengirim email ke %s", msg["To"])
        return f"{type(e).__name__}: {e}"[:200]


def _deliver(cfg, msg: EmailMessage) -> bool:
    return deliver(cfg, msg) is None


def send_confirmation(cfg, name: str, email: str, poster: bytes | None = None, site_url: str = "", cancel_url: str = "", subject_prefix: str = "") -> bool:
    """Email konfirmasi pendaftaran: teks biasa dan HTML, dengan poster (JPEG) tertanam kalau ada."""
    if not cfg.get("SMTP_HOST"):
        return False
    ctx = dict(name=name, title=cfg["EVENT_TITLE"], subtitle=cfg["EVENT_SUBTITLE"], topics=TOPICS,
               when=cfg["EVENT_WHEN"], where=cfg["EVENT_WHERE"],
               site_url=site_url, cancel_url=cancel_url, has_poster=bool(poster))
    msg = EmailMessage()
    msg["Subject"] = f"{subject_prefix}Pendaftaran {cfg['EVENT_TITLE']} berhasil"
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = email
    lines = [
        f"Halo {name},", "",
        f"Kamu sudah terdaftar di {cfg['EVENT_TITLE']} ({cfg['EVENT_SUBTITLE']}).",
        "Tiap topik punya live demo di AWS Console.", "",
        f"Kapan: {cfg['EVENT_WHEN']}", f"Di mana: {cfg['EVENT_WHERE']}", "",
        "Yang akan dibahas:", *[f"- {t}. {d}" for t, d in TOPICS], "",
    ]
    if site_url:
        lines += [f"Halaman acara: {site_url}", ""]
    if cancel_url:
        lines += [f"Kalau mau membatalkan pendaftaran: {cancel_url}", ""]
    lines.append("AWS Student Builder Group BINUS University")
    msg.set_content("\n".join(lines) + "\n")
    msg.add_alternative(render_template("email/confirmation.html", **ctx), subtype="html")
    if poster:
        msg.get_payload()[1].add_related(poster, "image", "jpeg", cid="<poster>")
    return _deliver(cfg, msg)


def send_cancel_link(cfg, email: str, cancel_url: str, subject_prefix: str = "") -> bool:
    if not cfg.get("SMTP_HOST"):
        return False
    msg = EmailMessage()
    msg["Subject"] = f"{subject_prefix}Batalkan pendaftaran {cfg['EVENT_TITLE']}"
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = email
    msg.set_content(
        f"Ada permintaan membatalkan pendaftaran {cfg['EVENT_TITLE']} untuk email ini.\n\n"
        f"Buka link ini untuk melanjutkan (berlaku 1 jam):\n{cancel_url}\n\n"
        "Kalau bukan kamu yang meminta, abaikan email ini. Pendaftaranmu tidak berubah.\n"
    )
    msg.add_alternative(render_template("email/cancel.html", title=cfg["EVENT_TITLE"], cancel_url=cancel_url), subtype="html")
    return _deliver(cfg, msg)


WIB = timezone(timedelta(hours=7))


def build_playground_email(cfg, email: str, job_id: str, enqueued_at, now, attempts: int, poster: bytes | None, site_url: str) -> EmailMessage:
    """Email dari playground. Isinya waktu tiap langkah antrean, supaya penerima bisa melihat jalurnya."""
    fmt = lambda d: d.astimezone(WIB).strftime("%H:%M:%S")
    delay = max(0, int((now - enqueued_at).total_seconds()))
    ctx = dict(title=cfg["EVENT_TITLE"], job_id=job_id, enqueued=fmt(enqueued_at), sent=fmt(now), delay=delay,
               attempts=attempts, site_url=site_url, has_poster=bool(poster))
    msg = EmailMessage()
    msg["Subject"] = f"Email uji dari playground {cfg['EVENT_TITLE']}"
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = email
    msg.set_content(
        "Email ini dikirim lewat antrean Amazon SQS dari playground email.\n\n"
        f"Masuk antrean: {ctx['enqueued']} WIB\nDikirim worker: {ctx['sent']} WIB\nSelisih: {delay} detik\n"
        f"Percobaan ke: {attempts}\nID job: {job_id}\n\nAWS Student Builder Group BINUS University\n"
    )
    msg.add_alternative(render_template("email/playground.html", **ctx), subtype="html")
    if poster:
        msg.get_payload()[1].add_related(poster, "image", "jpeg", cid="<poster>")
    return msg
