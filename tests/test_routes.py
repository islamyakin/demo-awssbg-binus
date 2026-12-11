import re

from app import create_app
from app.models import Registrant, db

from conftest import FakeStore

GOOD = {"nama": "Budi", "email": "budi@example.com"}


def test_index_shows_poster_and_hides_zero_count(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"https://bucket.s3.amazonaws.com/poster.png" in r.data
    assert b"orang sudah mendaftar" not in r.data  # jumlah baru tampil kalau sudah ada yang daftar


def test_index_without_poster_still_works(app, client):
    app.extensions["poster_store"] = FakeStore(error="Cek IAM role di EC2 dan nama bucket.")
    r = client.get("/")
    assert r.status_code == 200
    assert b"Poster belum bisa dibuka" in r.data and b"IAM role" in r.data


def test_register_success(app, client):
    r = client.post("/daftar", data=GOOD, follow_redirects=True)
    assert r.status_code == 200
    assert b"Terima kasih, Budi" in r.data
    assert "1 orang sudah mendaftar".encode() in r.data
    with app.app_context():
        assert db.session.scalar(db.select(Registrant.email)) == "budi@example.com"


def test_email_is_normalized_and_duplicate_rejected(client):
    client.post("/daftar", data=GOOD)
    r = client.post("/daftar", data={"nama": "Budi 2", "email": " BUDI@Example.com "})
    assert r.status_code == 409
    assert b"sudah terdaftar" in r.data


def test_invalid_input_rejected(client):
    for data in [{"nama": "", "email": "a@b.co"}, {"nama": "x", "email": "bukan-email"}, {"nama": "x" * 81, "email": "a@b.co"}]:
        assert client.post("/daftar", data=data).status_code == 400


def test_name_is_escaped(client):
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


def test_unknown_page_is_404_html(client):
    r = client.get("/tidak-ada")
    assert r.status_code == 404 and b"Halaman tidak ditemukan" in r.data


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
    token = re.search(rb'name="csrf_token" value="([^"]+)"', c.get("/").data).group(1).decode()
    assert c.post("/daftar", data={**GOOD, "csrf_token": token}).status_code == 302


def test_export_registrants_cli(app):
    c = app.test_client()
    c.post("/daftar", data=GOOD)
    out = app.test_cli_runner().invoke(args=["export-registrants"]).output
    assert out.splitlines()[0] == "id,nama,email,waktu_daftar_utc"
    assert "Budi,budi@example.com" in out
