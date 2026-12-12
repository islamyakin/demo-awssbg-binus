from app.models import Registrant, db

from conftest import boot
from test_mail import FakeSMTP, setup_fake

GOOD = {"nama": "Budi", "email": "budi@example.com"}
JSON = {"Accept": "application/json"}


def token_from_mail(msg):
    import re
    return re.search(r"/batal/([\w.\-]+)", msg.get_body(("plain",)).get_content()).group(1)


def test_cancel_flow_deletes_registrant(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    client.post("/daftar", data=GOOD)
    FakeSMTP.sent.clear()
    r = client.post("/batal", data={"email": " BUDI@example.com "}, headers=JSON)
    assert r.status_code == 200 and "link pembatalan sudah dikirim" in r.json["message"]
    _, msg = FakeSMTP.sent[0]
    token = token_from_mail(msg)
    page = boot(client.get(f"/batal/{token}"))
    assert page["cancel"]["valid"] and page["cancel"]["email"] == "bu**@example.com"
    r = client.post(f"/batal/{token}", headers=JSON)
    assert r.status_code == 200 and "dibatalkan" in r.json["message"]
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Registrant.id))) == 0


def test_cancel_request_for_unknown_email_looks_identical_and_sends_nothing(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    known = client.post("/daftar", data=GOOD)
    FakeSMTP.sent.clear()
    r = client.post("/batal", data={"email": "orang@lain.com"}, headers=JSON)
    assert r.status_code == 200 and "link pembatalan sudah dikirim" in r.json["message"]
    assert FakeSMTP.sent == [] and known.status_code in (200, 302)


def test_bad_or_tampered_token_is_rejected_and_deletes_nothing(app, client):
    client.post("/daftar", data=GOOD)
    assert boot(client.get("/batal/ngawur"))["cancel"]["valid"] is False
    r = client.post("/batal/ngawur", headers=JSON)
    assert r.status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Registrant.id))) == 1


def test_expired_token_is_rejected(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    client.post("/daftar", data=GOOD)
    FakeSMTP.sent.clear()
    client.post("/batal", data={"email": GOOD["email"]}, headers=JSON)
    token = token_from_mail(FakeSMTP.sent[0][1])
    from itsdangerous import TimestampSigner
    real = TimestampSigner.get_timestamp
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda self: real(self) + 3601)  # lewat 1 jam
    assert boot(client.get(f"/batal/{token}"))["cancel"]["valid"] is False
    assert client.post(f"/batal/{token}", headers=JSON).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Registrant.id))) == 1


def test_cancel_request_limits_per_email_to_prevent_mail_bombing(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    client.post("/daftar", data=GOOD)
    FakeSMTP.sent.clear()
    codes = [client.post("/batal", data={"email": GOOD["email"]}, headers=JSON).status_code for _ in range(3)]
    assert codes == [200, 200, 429] and len(FakeSMTP.sent) == 2


def test_cancel_request_rejects_invalid_email(client):
    assert client.post("/batal", data={"email": "bukan"}, headers=JSON).status_code == 400
