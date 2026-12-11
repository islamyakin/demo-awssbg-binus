from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

log = logging.getLogger(__name__)


def send_confirmation(cfg, name: str, email: str) -> bool:
    """Kirim email konfirmasi lewat SMTP (Amazon SES). Return True kalau terkirim.

    Tanpa SMTP_HOST email tidak dikirim. Kalau gagal, pendaftaran tetap sah dan errornya hanya dicatat di log.
    """
    if not cfg.get("SMTP_HOST"):
        return False
    msg = EmailMessage()
    msg["Subject"] = f"Pendaftaran {cfg['EVENT_TITLE']} berhasil"
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = email
    msg.set_content(
        f"Halo {name},\n\n"
        f"Kamu sudah terdaftar di {cfg['EVENT_TITLE']} ({cfg['EVENT_SUBTITLE']}).\n"
        "Detail waktu dan tempat akan dikirim lewat email ini juga.\n\n"
        "AWS Student Builder Group BINUS University\n"
    )
    try:
        # ponytail: kirim sinkron dengan timeout 10 detik. Pindah ke antrian kalau pendaftar mulai ramai.
        with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if cfg.get("SMTP_USER"):
                smtp.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException):
        log.exception("Gagal mengirim email konfirmasi ke %s", email)
        return False
