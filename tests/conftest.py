import json
import re
from datetime import datetime, timezone

import pytest

from app import create_app
from app.models import db
from app.emailqueue import EmailQueue
from app.playground import Playground


# JPEG 1x1 yang valid, cukup untuk lampiran poster di email.
TINY_JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720"
    "222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100000000000000000102030405"
    "060708090a0bffc400b5100002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1f0243362728209"
    "0a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a929394959697"
    "98999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda0008010100"
    "003f00fbfcffd9"
)


class FakeStore:
    def __init__(self, url="https://bucket.s3.amazonaws.com/poster.png?sig=x", error=None, email_image=TINY_JPEG):
        self._url, self._error, self._email_image = url, error, email_image

    def email_image(self):
        return self._email_image

    def url(self):
        return (None, self._error) if self._error else (self._url, None)


class FakeS3:
    """Cukup untuk Playground: put, list, delete, dan presigned URL, disimpan di memori."""

    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[Key] = {"Body": Body, "ContentType": ContentType, "LastModified": datetime.now(timezone.utc)}

    def list_objects_v2(self, Bucket, Prefix, MaxKeys):
        items = [{"Key": k, "Size": len(v["Body"]), "LastModified": v["LastModified"]} for k, v in sorted(self.objects.items()) if k.startswith(Prefix)]
        return {"Contents": items[:MaxKeys]}

    def generate_presigned_post(self, Bucket, Key, Fields, Conditions, ExpiresIn):
        self.last_post = dict(Bucket=Bucket, Key=Key, Fields=Fields, Conditions=Conditions, ExpiresIn=ExpiresIn)
        return {"url": f"https://{Bucket}.s3.amazonaws.com/", "fields": {"key": Key, **Fields, "policy": "p", "x-amz-signature": "s"}}

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None)

    def generate_presigned_url(self, op, Params, ExpiresIn):
        return f"https://{Bucket_name(Params)}.s3.amazonaws.com/{Params['Key']}?exp={ExpiresIn}&cd={Params['ResponseContentDisposition']}"


def Bucket_name(params):
    return params["Bucket"]


class FakeSQS:
    """Antrean di memori: menghitung berapa kali pesan diterima dan memindahkannya ke DLQ setelah 3 kali, seperti redrive SQS."""

    def __init__(self, max_receive=3):
        self.q, self.counts, self.dlq, self.n, self.max_receive = [], {}, [], 0, max_receive

    def send_message(self, QueueUrl, MessageBody):
        self.n += 1
        m = {"MessageId": f"m{self.n}", "Body": MessageBody, "ReceiptHandle": f"r{self.n}"}
        self.q.append(m)
        self.counts[m["MessageId"]] = 0
        return {"MessageId": m["MessageId"]}

    def receive_message(self, QueueUrl, MaxNumberOfMessages, WaitTimeSeconds, AttributeNames):
        out = []
        for m in list(self.q)[:MaxNumberOfMessages]:
            self.counts[m["MessageId"]] += 1
            if self.counts[m["MessageId"]] > self.max_receive:
                self.q.remove(m)
                self.dlq.append(m)
                continue
            out.append({**m, "Attributes": {"ApproximateReceiveCount": str(self.counts[m["MessageId"]])}})
        return {"Messages": out}

    def delete_message(self, QueueUrl, ReceiptHandle):
        self.q = [m for m in self.q if m["ReceiptHandle"] != ReceiptHandle]

    def get_queue_attributes(self, QueueUrl, AttributeNames):
        return {"Attributes": {"ApproximateNumberOfMessages": str(len(self.q))}}


def boot(resp):
    """Data yang dikirim server ke halaman React, dari <script id="boot">."""
    m = re.search(rb'<script id="boot" type="application/json">(.*?)</script>', resp.data, re.S)
    return json.loads(m.group(1))


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False})
    app.extensions["poster_store"] = FakeStore()
    app.extensions["playground"] = Playground(FakeS3(), "bkt", max_files=3, max_bytes=1000, url_expires=300)
    app.extensions["email_queue"] = EmailQueue(FakeSQS(), "https://sqs.ap-southeast-1.amazonaws.com/123456789012/pendaftaran-email")
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
