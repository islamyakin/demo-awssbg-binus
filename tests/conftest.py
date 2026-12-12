import json
import re

import pytest

from app import create_app
from app.models import db


class FakeStore:
    def __init__(self, url="https://bucket.s3.amazonaws.com/poster.png?sig=x", error=None):
        self._url, self._error = url, error

    def url(self):
        return (None, self._error) if self._error else (self._url, None)


def boot(resp):
    """Data yang dikirim server ke halaman React, dari <script id="boot">."""
    m = re.search(rb'<script id="boot" type="application/json">(.*?)</script>', resp.data, re.S)
    return json.loads(m.group(1))


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False})
    app.extensions["poster_store"] = FakeStore()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
