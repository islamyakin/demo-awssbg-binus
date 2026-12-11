from app import create_app


def make(proxy):
    return create_app({"TESTING": True, "SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://", "BEHIND_HTTPS_PROXY": proxy})


def test_forwarded_proto_is_trusted_only_behind_proxy():
    seen = {}
    for proxy in (True, False):
        app = make(proxy)

        @app.get("/scheme")
        def scheme():
            from flask import request
            return request.scheme

        seen[proxy] = app.test_client().get("/scheme", headers={"X-Forwarded-Proto": "https"}).get_data(as_text=True)
    assert seen == {True: "https", False: "http"}


def test_cookie_secure_follows_config():
    from app.config import load_config
    assert load_config({"BEHIND_HTTPS_PROXY": "1", "SECRET_KEY": "x"})["SESSION_COOKIE_SECURE"] is True
    assert load_config({"SECRET_KEY": "x"})["SESSION_COOKIE_SECURE"] is False
