from app import create_app
from app.models import Registrant, db

from conftest import FakeStore, boot

GOOD = {"nama": "Budi", "email": "budi@example.com"}
JSON = {"Accept": "application/json"}


def test_index_sends_poster_and_zero_count(client):
    r = client.get("/")
    assert r.status_code == 200
    b = boot(r)
    assert b["posterUrl"].startswith("https://bucket.s3.amazonaws.com/poster.png") and b["total"] == 0
    assert b'<div id="root">' in r.data and b"dist/app.js" in r.data and b"dist/app.css" in r.data


def test_index_without_poster_still_works(app, client):
    app.extensions["poster_store"] = FakeStore(error="Cek IAM role di EC2 dan nama bucket.")
    b = boot(client.get("/"))
    assert b["posterUrl"] is None and "IAM role" in b["posterError"]


def test_register_success_form_post_redirects_with_flash(app, client):
    r = client.post("/daftar", data=GOOD, follow_redirects=True)
    assert r.status_code == 200
    b = boot(r)
    assert b["flashes"][0][0] == "ok" and "Terima kasih, Budi" in b["flashes"][0][1] and b["total"] == 1
    with app.app_context():
        assert db.session.scalar(db.select(Registrant.email)) == "budi@example.com"


def test_register_json(client):
    r = client.post("/daftar", data=GOOD, headers=JSON)
    assert r.status_code == 200 and r.json["ok"] is True and "Terima kasih, Budi" in r.json["message"]


def test_email_is_normalized_and_duplicate_rejected(client):
    client.post("/daftar", data=GOOD)
    r = client.post("/daftar", data={"nama": "Budi 2", "email": " BUDI@Example.com "}, headers=JSON)
    assert r.status_code == 409 and r.json == {"ok": False, "message": "Email ini sudah terdaftar."}


def test_invalid_input_rejected(client):
    for data in [{"nama": "", "email": "a@b.co"}, {"nama": "x", "email": "bukan-email"}, {"nama": "x" * 81, "email": "a@b.co"}]:
        assert client.post("/daftar", data=data, headers=JSON).status_code == 400
    r = client.post("/daftar", data={"nama": "", "email": "a@b.co"})  # form biasa: halaman penuh dengan pesan
    assert r.status_code == 400 and "harus diisi" in boot(r)["flashes"][0][1]


def test_name_is_escaped_in_page_data(client):
    client.post("/daftar", data={"nama": "<script>alert(1)</script>", "email": "x@y.co"})
    r = client.get("/")
    assert b"<script>alert(1)</script>" not in r.data


def test_health_ok(client):
    assert client.get("/health").json == {"status": "ok"}


def test_health_503_when_db_down(app, client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("db mati")
    monkeypatch.setattr(db.session, "execute", boom)
    assert client.get("/health").status_code == 503


def test_unknown_page_is_404_with_message(client):
    r = client.get("/tidak-ada")
    assert r.status_code == 404 and boot(r)["error"] == {"code": 404, "message": "Halaman tidak ditemukan."}


def test_security_headers(client):
    h = client.get("/").headers
    assert h["X-Content-Type-Options"] == "nosniff"
    csp = h["Content-Security-Policy"]
    assert "amazonaws.com" in csp
    assert "script-src" not in csp and "unsafe-inline" not in csp  # script dan style tetap dari 'self' saja


def test_csrf_enforced_when_enabled():
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    app.extensions["poster_store"] = FakeStore()
    c = app.test_client()
    assert c.post("/daftar", data=GOOD).status_code == 400  # tanpa token
    token = boot(c.get("/"))["csrf"]
    assert c.post("/daftar", data=GOOD, headers={"X-CSRFToken": token, **JSON}).status_code == 200  # token lewat header, seperti fetch di halaman


def test_export_registrants_cli(app):
    c = app.test_client()
    c.post("/daftar", data=GOOD)
    out = app.test_cli_runner().invoke(args=["export-registrants"]).output
    assert out.splitlines()[0] == "id,nama,email,waktu_daftar_utc"
    assert "Budi,budi@example.com" in out


def test_csrf_failure_answers_json_for_fetch():
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    app.extensions["poster_store"] = FakeStore()
    r = app.test_client().post("/daftar", data=GOOD, headers=JSON)
    assert r.status_code == 400 and r.json["ok"] is False
