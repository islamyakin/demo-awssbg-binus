from urllib.parse import parse_qs, urlparse

from botocore.exceptions import NoCredentialsError

from app.config import load_config
from app.storage import PosterStore
import pytest


def test_presigned_url_has_bucket_key_and_expiry(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    url, err = PosterStore("bkt", "poster/a.png", "ap-southeast-3", 600).url()
    u = urlparse(url)
    assert err is None
    assert u.hostname == "bkt.s3.ap-southeast-3.amazonaws.com" and u.path == "/poster/a.png"
    assert parse_qs(u.query)["X-Amz-Expires"] == ["600"]


def test_missing_credentials_returns_error_not_exception():
    class NoCreds:
        def generate_presigned_url(self, *a, **k):
            raise NoCredentialsError()

    url, err = PosterStore("b", "k", "ap-southeast-3", 600, client=NoCreds()).url()
    assert url is None and "IAM role" in err


def test_production_requires_secret_key():
    with pytest.raises(RuntimeError):
        load_config({"APP_ENV": "production"})
    assert load_config({"APP_ENV": "production", "SECRET_KEY": "s"})["SECRET_KEY"] == "s"
    assert load_config({})["POSTER_URL_EXPIRES"] == 600
