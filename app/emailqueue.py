from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

from botocore.exceptions import BotoCoreError, ClientError

from .mail import build_playground_email, deliver
from .models import EmailJob, db

log = logging.getLogger(__name__)


class EmailQueue:
    """Pembungkus tipis Amazon SQS. Web hanya mengirim pesan, worker yang menerima, memproses, dan menghapusnya."""

    def __init__(self, client, url: str):
        self.client, self.url = client, url

    @property
    def enabled(self) -> bool:
        return bool(self.client and self.url)

    @property
    def name(self) -> str:
        return self.url.rsplit("/", 1)[-1]

    def send(self, body: dict) -> str:
        return self.client.send_message(QueueUrl=self.url, MessageBody=json.dumps(body))["MessageId"]

    def depth(self):
        """Jumlah pesan yang menunggu, atau None kalau tidak bisa dibaca."""
        try:
            a = self.client.get_queue_attributes(QueueUrl=self.url, AttributeNames=["ApproximateNumberOfMessages"])
            return int(a["Attributes"]["ApproximateNumberOfMessages"])
        except (BotoCoreError, ClientError, KeyError, ValueError):
            return None

    def receive(self, wait: int = 20):
        resp = self.client.receive_message(
            QueueUrl=self.url, MaxNumberOfMessages=5, WaitTimeSeconds=wait, AttributeNames=["ApproximateReceiveCount"]
        )
        return resp.get("Messages", [])

    def delete(self, receipt: str):
        self.client.delete_message(QueueUrl=self.url, ReceiptHandle=receipt)


def _now():
    return datetime.now(timezone.utc)


def process(app, queue: EmailQueue, msg: dict) -> None:
    """Proses satu pesan: kirim email, lalu hapus pesan HANYA kalau terkirim. Kalau gagal, pesan muncul lagi setelah
    visibility timeout dan SQS memindahkannya ke dead-letter queue setelah EMAIL_MAX_ATTEMPTS kali diterima."""
    cfg = app.config
    body = json.loads(msg["Body"])
    attempts = int(msg.get("Attributes", {}).get("ApproximateReceiveCount", "1"))
    with app.app_context():
        job = db.session.get(EmailJob, body["job"])
        if job is None:  # job sudah dibersihkan, pesan tidak berguna lagi
            queue.delete(msg["ReceiptHandle"])
            return
        job.received_at, job.attempts, job.status = _now(), attempts, "mengirim"
        db.session.commit()
        poster = app.extensions["poster_store"].email_image()
        with app.test_request_context():
            email = build_playground_email(
                cfg, body["to"], job.id, job.created_at.replace(tzinfo=job.created_at.tzinfo or timezone.utc), _now(), attempts, poster, body.get("site_url", "")
            )
        error = deliver(cfg, email)
        if error:
            job.error = error
            job.status = "gagal" if attempts >= cfg["EMAIL_MAX_ATTEMPTS"] else "gagal, mencoba lagi"
            db.session.commit()
            return
        job.sent_at, job.status, job.error = _now(), "terkirim", None
        db.session.commit()
        try:
            queue.delete(msg["ReceiptHandle"])
        except (BotoCoreError, ClientError):
            log.exception("DeleteMessage gagal untuk job %s", job.id)
            return
        job.deleted_at = _now()
        db.session.commit()


def run(app, queue: EmailQueue, stop=lambda: False) -> None:
    """Loop worker: long polling ke SQS, proses tiap pesan. Dijalankan oleh `flask worker`."""
    log.info("Worker email jalan untuk antrean %s", queue.name)
    while not stop():
        try:
            messages = queue.receive()
        except (BotoCoreError, ClientError):
            log.exception("ReceiveMessage gagal, coba lagi sebentar lagi")
            time.sleep(5)
            continue
        for m in messages:
            try:
                process(app, queue, m)
            except Exception:  # satu pesan buruk tidak boleh mematikan worker
                log.exception("Gagal memproses pesan %s", m.get("MessageId"))
