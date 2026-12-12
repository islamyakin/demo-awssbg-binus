from __future__ import annotations

import os


def load_config(env=os.environ) -> dict:
    """Baca konfigurasi dari environment saat dipanggil, bukan saat import, supaya mudah dites."""
    app_env = env.get("APP_ENV", "development")
    secret = env.get("SECRET_KEY")
    if not secret:
        if app_env == "production":
            raise RuntimeError("SECRET_KEY wajib diisi kalau APP_ENV=production")
        secret = "dev-only-secret"
    # Di belakang load balancer yang mengakhiri TLS: percaya header X-Forwarded-* dan kirim cookie hanya lewat HTTPS.
    https_proxy = env.get("BEHIND_HTTPS_PROXY") == "1"
    return {
        "APP_ENV": app_env,
        "BEHIND_HTTPS_PROXY": https_proxy,
        "SESSION_COOKIE_SECURE": https_proxy,
        "SECRET_KEY": secret,
        "BUCKET": env.get("BUCKET", "pendaftaran-sbg-binus"),
        "AWS_REGION": env.get("AWS_REGION", "ap-southeast-1"),
        "POSTER_KEY": env.get("POSTER_KEY", "poster/tech-talk-201.png"),
        "POSTER_URL_EXPIRES": int(env.get("POSTER_URL_EXPIRES", "600")),  # 10 menit, sama seperti demo S3
        "SQLALCHEMY_DATABASE_URI": env.get("DATABASE_URL", "sqlite:///pendaftaran.db"),
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        "EVENT_TITLE": env.get("EVENT_TITLE", "AWS Tech Talk: AWS Core Services 201"),
        "EVENT_SUBTITLE": env.get("EVENT_SUBTITLE", "Amazon VPC, Amazon S3, dan AWS IAM"),
        # Email konfirmasi lewat SMTP (Amazon SES). Kosongkan SMTP_HOST untuk mematikannya.
        "SMTP_HOST": env.get("SMTP_HOST", ""),
        "SMTP_PORT": int(env.get("SMTP_PORT", "587")),
        "SMTP_USER": env.get("SMTP_USER", ""),
        "SMTP_PASSWORD": env.get("SMTP_PASSWORD", ""),
        "MAIL_FROM": env.get("MAIL_FROM", "noreply@awssbgbinus.web.id"),
        # Batas percobaan daftar per jendela waktu. 0 mematikan batas itu.
        # IP dibuat longgar karena satu WiFi kampus bisa dipakai banyak orang sekaligus.
        "RATE_WINDOW_SECONDS": int(env.get("RATE_WINDOW_SECONDS", "600")),
        "RATE_LIMIT_FINGERPRINT": int(env.get("RATE_LIMIT_FINGERPRINT", "5")),
        "RATE_LIMIT_IP": int(env.get("RATE_LIMIT_IP", "60")),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
    }
