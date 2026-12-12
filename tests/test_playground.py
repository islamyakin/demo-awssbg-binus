from conftest import boot

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 20
JSON = {"Accept": "application/json"}


def upload(client, name="a.png", data=PNG):
    return client.post("/playground/files", data={"file": (__import__("io").BytesIO(data), name)}, content_type="multipart/form-data")


def test_upload_list_delete_roundtrip(app, client):
    r = upload(client)
    assert r.status_code == 200 and r.json["ok"]
    assert [f["name"] for f in r.json["files"]] == ["a.png"]
    apis = [o["api"] for o in r.json["ops"]]
    assert apis[0] == "ListObjectsV2" and "PutObject" in apis and "GeneratePresignedUrl" in apis
    url = r.json["files"][0]["url"]
    assert "cd=attachment" in url  # unduhan dipaksa attachment
    s3 = app.extensions["playground"].client
    key = next(iter(s3.objects))
    assert key.startswith("playground/") and key.endswith("/a.png") and s3.objects[key]["ContentType"] == "image/png"
    r = client.post("/playground/files/delete", data={"name": "a.png"})
    assert r.status_code == 200 and r.json["files"] == [] and s3.objects == {}


def test_each_browser_only_sees_its_own_prefix(app):
    a, b = app.test_client(), app.test_client()
    upload(a, "milik-a.png")
    assert b.get("/playground/files").json["files"] == []
    assert [f["name"] for f in a.get("/playground/files").json["files"]] == ["milik-a.png"]


def test_rejects_bad_type_empty_big_and_too_many(client):
    assert upload(client, "x.html").status_code == 400
    assert upload(client, "x.png", b"").status_code == 400
    assert upload(client, "x.png", b"y" * 1001).status_code == 413
    for n in ("1.png", "2.png", "3.png"):
        assert upload(client, n).status_code == 200
    r = upload(client, "4.png")
    assert r.status_code == 409 and "Maksimal 3" in r.json["message"]
    assert upload(client, "1.png").status_code == 200  # menimpa file yang sama tetap boleh


def test_filename_cannot_escape_prefix(app, client):
    upload(client, "../../poster/tech-talk-201.png")
    keys = list(app.extensions["playground"].client.objects)
    assert len(keys) == 1 and keys[0].count("/") == 2 and ".." not in keys[0]


def test_upload_is_rate_limited(app, client):
    app.config.update(RATE_LIMIT_PLAYGROUND=2)
    assert [upload(client).status_code for _ in range(3)] == [200, 200, 429]


def test_page_boot_still_renders(client):
    assert boot(client.get("/"))["total"] == 0
