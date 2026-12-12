from datetime import datetime, timedelta, timezone

from app.models import RateHit, db

FP_A = "a" * 32
FP_B = "b" * 32
JSON = {"Accept": "application/json"}
BAD = {"nama": "", "email": "x"}  # ditolak validasi, tetap dihitung sebagai percobaan


def post(client, fp=None, **kw):
    data = {**BAD, **({"fingerprint": fp} if fp is not None else {})}
    return client.post("/daftar", data=data, headers=JSON, **kw)


def test_fingerprint_limit_blocks_after_n_attempts(app, client):
    app.config.update(RATE_LIMIT_FINGERPRINT=3, RATE_LIMIT_IP=0)
    assert [post(client, FP_A).status_code for _ in range(3)] == [400, 400, 400]
    r = post(client, FP_A)
    assert r.status_code == 429 and r.json["ok"] is False and "Terlalu banyak" in r.json["message"]
    assert int(r.headers["Retry-After"]) > 0
    assert post(client, FP_B).status_code == 400  # fingerprint lain tidak ikut terblokir


def test_missing_or_invalid_fingerprint_falls_back_to_ip_only(app, client):
    app.config.update(RATE_LIMIT_FINGERPRINT=1, RATE_LIMIT_IP=3)
    codes = [post(client, fp).status_code for fp in (None, "", "bukan-hex", FP_A)]
    assert codes == [400, 400, 400, 429]  # tiga percobaan pertama tanpa fp valid lolos, batas IP (3) habis di percobaan ke-4


def test_ip_limit_applies_even_with_rotating_fingerprints(app, client):
    app.config.update(RATE_LIMIT_FINGERPRINT=100, RATE_LIMIT_IP=2)
    assert [post(client, c * 32).status_code for c in "abc"] == [400, 400, 429]


def test_blocked_attempts_are_not_recorded_and_window_expires(app, client):
    app.config.update(RATE_LIMIT_FINGERPRINT=2, RATE_LIMIT_IP=0, RATE_WINDOW_SECONDS=600)
    post(client, FP_A), post(client, FP_A)
    assert post(client, FP_A).status_code == 429
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(RateHit.id))) == 2  # percobaan ditolak tidak menambah catatan
        old = datetime.now(timezone.utc) - timedelta(seconds=601)
        for h in db.session.scalars(db.select(RateHit)):
            h.created_at = old
        db.session.commit()
    assert post(client, FP_A).status_code == 400  # jendela sudah lewat


def test_form_post_gets_page_with_message_on_429(app, client):
    app.config.update(RATE_LIMIT_FINGERPRINT=1, RATE_LIMIT_IP=0)
    client.post("/daftar", data={**BAD, "fingerprint": FP_A})
    r = client.post("/daftar", data={**BAD, "fingerprint": FP_A})
    assert r.status_code == 429 and b"Terlalu banyak percobaan" in r.data


def test_zero_disables_limits(app, client):
    app.config.update(RATE_LIMIT_FINGERPRINT=0, RATE_LIMIT_IP=0)
    assert all(post(client, FP_A).status_code == 400 for _ in range(10))
