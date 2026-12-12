from datetime import datetime, timezone

from app import emailqueue
from app.emailqueue import EmailQueue
from app.models import EmailJob, db

from conftest import FakeSQS, boot
from test_mail import FakeSMTP, setup_fake

JSON = {"Accept": "application/json"}


def send(client, email="budi@example.com", **extra):
    return client.post("/email-playground/send", data={"email": email, **extra}, headers=JSON)


def work_once(app):
    """Satu putaran worker: terima pesan, proses. Mengembalikan jumlah pesan yang diterima."""
    q = app.extensions["email_queue"]
    msgs = q.receive(wait=0)
    for m in msgs:
        emailqueue.process(app, q, m)
    return len(msgs)


def job(app, job_id):
    with app.app_context():
        j = db.session.get(EmailJob, job_id)
        db.session.expunge(j)
        return j


def test_web_only_enqueues_it_never_sends_mail(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    r = send(client)
    assert r.status_code == 200 and r.json["ok"] and r.json["queue"] == "pendaftaran-email"
    assert r.json["ops"][0]["api"] == "SendMessage" and "MessageId=m1" in r.json["ops"][0]["detail"]
    assert FakeSMTP.sent == []  # request web tidak mengirim email
    q = app.extensions["email_queue"].client
    assert len(q.q) == 1 and '"to": "budi@example.com"' in q.q[0]["Body"]
    assert job(app, r.json["job"]).status == "masuk antrean"


def test_worker_sends_email_marks_job_and_deletes_message(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    jid = send(client).json["job"]
    assert work_once(app) == 1
    _, msg = FakeSMTP.sent[0]
    assert msg["To"] == "budi@example.com" and msg["Subject"].startswith("Email uji dari playground")
    html = msg.get_body(("html",)).get_content()
    assert jid in html and "cid:poster" in html and "Masuk antrean" in html and "WIB" in html
    j = job(app, jid)
    assert (j.status, j.attempts, j.error) == ("terkirim", 1, None)
    assert j.received_at and j.sent_at and j.deleted_at
    assert app.extensions["email_queue"].client.q == []  # pesan dihapus setelah email terkirim
    status = client.get(f"/email-playground/jobs/{jid}").json
    assert status["status"] == "terkirim" and status["final"] is True and status["email"] == "bu**@example.com"


def test_failure_is_retried_then_goes_to_dlq_and_message_stays_until_sent(app, client, monkeypatch):
    setup_fake(app, monkeypatch, fail=True)
    jid = send(client).json["job"]
    statuses = []
    for _ in range(3):
        work_once(app)
        statuses.append(job(app, jid).status)
    assert statuses == ["gagal, mencoba lagi", "gagal, mencoba lagi", "gagal"]
    j = job(app, jid)
    assert j.attempts == 3 and "421" in j.error and j.deleted_at is None
    sqs = app.extensions["email_queue"].client
    assert len(sqs.q) == 1  # tidak pernah dihapus karena tidak pernah terkirim
    assert work_once(app) == 0 and len(sqs.dlq) == 1  # penerimaan ke-4: SQS memindahkannya ke DLQ
    assert client.get(f"/email-playground/jobs/{jid}").json["final"] is True


def test_retry_succeeds_after_transient_failure(app, client, monkeypatch):
    setup_fake(app, monkeypatch, fail=True)
    jid = send(client).json["job"]
    work_once(app)
    FakeSMTP.fail = False
    work_once(app)
    j = job(app, jid)
    assert (j.status, j.attempts) == ("terkirim", 2) and j.deleted_at
    assert "2" in FakeSMTP.sent[0][1].get_body(("html",)).get_content()  # email menyebut percobaan ke-2


def test_message_for_missing_job_is_dropped_without_mail(app, monkeypatch):
    setup_fake(app, monkeypatch)
    q = app.extensions["email_queue"]
    q.send({"job": "0" * 32, "to": "x@y.co", "site_url": ""})
    assert work_once(app) == 1 and q.client.q == [] and FakeSMTP.sent == []


def test_rate_limits_per_recipient_ip_and_fingerprint(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    assert send(client, "a@example.com").status_code == 200
    r = send(client, "A@Example.com")  # penerima yang sama, huruf beda
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    app.config.update(RATE_LIMIT_EMAILPG_TO=0, RATE_LIMIT_EMAILPG_FP=2, RATE_LIMIT_EMAILPG_IP=0)
    fp = "f" * 32
    assert [send(client, f"u{i}@example.com", fingerprint=fp).status_code for i in range(3)] == [200, 200, 429]


def test_ip_limit_applies_even_without_fingerprint(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    app.config.update(RATE_LIMIT_EMAILPG_IP=2)
    assert [send(client, f"ip{i}@example.com").status_code for i in range(3)] == [200, 200, 429]


def test_unavailable_without_queue_or_smtp_and_validates_email(app, client, monkeypatch):
    assert send(client).status_code == 503  # SMTP belum diatur
    setup_fake(app, monkeypatch)
    assert send(client, "bukan-email").status_code == 400
    app.extensions["email_queue"] = EmailQueue(None, "")
    assert send(client).status_code == 503  # antrean belum diatur


def test_enqueue_failure_marks_job_failed(app, client, monkeypatch):
    from botocore.exceptions import ClientError
    setup_fake(app, monkeypatch)

    def boom(**kw):
        raise ClientError({"Error": {"Code": "AccessDenied", "Message": "x"}}, "SendMessage")
    monkeypatch.setattr(app.extensions["email_queue"].client, "send_message", boom)
    r = send(client)
    assert r.status_code == 502 and "sqs:SendMessage" in r.json["message"]
    with app.app_context():
        assert db.session.scalar(db.select(EmailJob.status)) == "gagal"


def test_unknown_job_is_404(client):
    assert client.get("/email-playground/jobs/" + "a" * 32).status_code == 404
    assert client.get("/email-playground/jobs/pendek").status_code == 404


def test_page_boot_flag_follows_queue_and_smtp(app, client, monkeypatch):
    assert boot(client.get("/"))["emailQueue"] is False
    setup_fake(app, monkeypatch)
    assert boot(client.get("/"))["emailQueue"] is True


def test_run_loop_processes_messages_then_stops(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    jid = send(client).json["job"]
    ticks = iter([False, True])
    emailqueue.run(app, app.extensions["email_queue"], stop=lambda: next(ticks))
    assert job(app, jid).status == "terkirim"


def test_expired_jobs_are_purged_on_next_send(app, client, monkeypatch):
    setup_fake(app, monkeypatch)
    old = send(client, "lama@example.com").json["job"]
    with app.app_context():
        j = db.session.get(EmailJob, old)
        j.created_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
        db.session.commit()
    send(client, "baru@example.com")
    assert client.get(f"/email-playground/jobs/{old}").status_code == 404
