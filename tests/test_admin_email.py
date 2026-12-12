from app import create_app
from app.models import Registrant, db

from conftest import FakeStore
from test_mail import FakeSMTP, setup_fake

AUTH = {"Authorization": "Bearer rahasia-uji"}


def enable(app, monkeypatch):
    setup_fake(app, monkeypatch)
    app.config.update(ADMIN_TOKEN="rahasia-uji")


def count(app):
    with app.app_context():
        return db.session.scalar(db.select(db.func.count(Registrant.id)))


def test_endpoint_does_not_exist_without_token_configured(client):
    assert client.post("/admin/test-email", data={"email": "a@b.co"}, headers=AUTH).status_code == 404


def test_wrong_or_missing_token_is_rejected_and_sends_nothing(app, client, monkeypatch):
    enable(app, monkeypatch)
    assert client.post("/admin/test-email", data={"email": "a@b.co"}).status_code == 401
    assert client.post("/admin/test-email", data={"email": "a@b.co"}, headers={"Authorization": "Bearer salah"}).status_code == 401
    assert FakeSMTP.sent == []


def test_sends_confirmation_preview_without_registering(app, client, monkeypatch):
    enable(app, monkeypatch)
    r = client.post("/admin/test-email", data={"email": "Panitia@Example.com", "nama": "Panitia"}, headers=AUTH)
    assert r.status_code == 200 and r.json["ok"] and "Tidak ada data yang disimpan" in r.json["message"]
    _, msg = FakeSMTP.sent[0]
    assert msg["To"] == "panitia@example.com" and msg["Subject"].startswith("[Tes] Pendaftaran")
    assert "cid:poster" in msg.get_body(("html",)).get_content()
    assert count(app) == 0


def test_sends_cancel_email_preview(app, client, monkeypatch):
    enable(app, monkeypatch)
    r = client.post("/admin/test-email", data={"email": "a@b.co", "jenis": "batal"}, headers=AUTH)
    assert r.status_code == 200 and FakeSMTP.sent[0][1]["Subject"].startswith("[Tes] Batalkan")
    assert count(app) == 0


def test_validation_and_smtp_failure(app, client, monkeypatch):
    enable(app, monkeypatch)
    assert client.post("/admin/test-email", data={"email": "bukan"}, headers=AUTH).status_code == 400
    assert client.post("/admin/test-email", data={"email": "a@b.co", "jenis": "lain"}, headers=AUTH).status_code == 400
    FakeSMTP.fail = True
    r = client.post("/admin/test-email", data={"email": "a@b.co"}, headers=AUTH)
    assert r.status_code == 502 and r.json["ok"] is False


def test_guessing_the_token_is_rate_limited(app, client, monkeypatch):
    enable(app, monkeypatch)
    app.config.update(RATE_LIMIT_ADMIN=3)
    codes = [client.post("/admin/test-email", data={"email": "a@b.co"}, headers={"Authorization": "Bearer x"}).status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_works_with_csrf_enabled_because_auth_is_a_header():
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://", "ADMIN_TOKEN": "rahasia-uji"})
    app.extensions["poster_store"] = FakeStore()
    assert app.test_client().post("/admin/test-email", data={"email": "bukan"}, headers=AUTH).status_code == 400  # lolos CSRF, ditolak validasi
    assert app.test_client().post("/daftar", data={"nama": "x", "email": "a@b.co"}).status_code == 400  # rute lain tetap kena CSRF
