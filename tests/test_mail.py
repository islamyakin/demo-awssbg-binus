import smtplib

from app import mail
from app.models import Registrant, db


GOOD = {"nama": "Budi", "email": "budi@example.com"}
SMTP_CFG = {"SMTP_HOST": "smtp.test", "SMTP_PORT": 587, "SMTP_USER": "u", "SMTP_PASSWORD": "p", "MAIL_FROM": "noreply@awssbgbinus.web.id"}


class FakeSMTP:
    sent, fail = [], False

    def __init__(self, host, port, timeout):
        self.host, self.port, self.timeout = host, port, timeout

    def __enter__(self):
        if FakeSMTP.fail:
            raise smtplib.SMTPConnectError(421, "down")
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context):
        self.tls = True

    def login(self, user, password):
        self.creds = (user, password)

    def send_message(self, msg):
        FakeSMTP.sent.append((self, msg))


def setup_fake(app, monkeypatch, fail=False):
    FakeSMTP.sent, FakeSMTP.fail = [], fail
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    app.config.update(SMTP_CFG)


def test_confirmation_email_sent_over_starttls(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    r = client.post("/daftar", data=GOOD, follow_redirects=True)
    assert b"Email konfirmasi dikirim ke budi@example.com" in r.data
    smtp, msg = FakeSMTP.sent[0]
    assert smtp.tls and smtp.creds == ("u", "p") and smtp.timeout == 10
    assert msg["To"] == "budi@example.com" and msg["From"] == "noreply@awssbgbinus.web.id"
    assert "Halo Budi" in msg.get_content()


def test_registration_survives_smtp_failure(app, client, monkeypatch):
    setup_fake(app, monkeypatch, fail=True)
    r = client.post("/daftar", data=GOOD, follow_redirects=True)
    assert b"Terima kasih, Budi" in r.data and b"Email konfirmasi" not in r.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Registrant.id))) == 1


def test_no_smtp_host_means_no_email(app, client, monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    client.post("/daftar", data=GOOD)
    assert FakeSMTP.sent == []


def test_duplicate_email_sends_nothing(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    client.post("/daftar", data=GOOD)
    client.post("/daftar", data=GOOD)
    assert len(FakeSMTP.sent) == 1
