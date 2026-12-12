import base64
import json

import boto3
from botocore.config import Config

from app.playground import Playground
from conftest import boot

PNG_SIZE = 28


def ticket(client, name="a.png", size=PNG_SIZE):
    return client.post("/playground/upload-url", data={"name": name, "size": str(size)})


def browser_uploads(app, t):
    """Yang dilakukan browser: kirim file langsung ke S3 dengan field izin dari app. App tidak ikut."""
    app.extensions["playground"].client.put_object(Bucket="bkt", Key=t.json["fields"]["key"], Body=b"x" * PNG_SIZE, ContentType=t.json["fields"]["Content-Type"])


def test_upload_goes_directly_to_s3_app_only_signs(app, client):
    t = ticket(client)
    assert t.status_code == 200 and t.json["ok"]
    assert t.json["url"] == "https://bkt.s3.amazonaws.com/"  # tujuan upload adalah S3, bukan app
    assert t.json["fields"]["key"].startswith("playground/") and t.json["fields"]["key"].endswith("/a.png")
    assert t.json["fields"]["Content-Type"] == "image/png"  # ditentukan server dari ekstensi
    s3 = app.extensions["playground"].client
    assert s3.objects == {}  # app belum dan tidak akan menyimpan file
    post = s3.last_post
    assert ["content-length-range", 1, 1000] in post["Conditions"] and {"Content-Type": "image/png"} in post["Conditions"]
    assert post["ExpiresIn"] == 60
    assert "GeneratePresignedPost" in [o["api"] for o in t.json["ops"]]
    browser_uploads(app, t)
    listing = client.get("/playground/files").json
    f = listing["files"][0]
    assert f["name"] == "a.png" and f["image"] is True and f["key"].endswith("/a.png")
    assert "cd=attachment" in f["url"] and "cd=inline" in f["view"]  # unduh dan lihat dipisah
    r = client.post("/playground/files/delete", data={"name": "a.png"})
    assert r.status_code == 200 and r.json["files"] == [] and s3.objects == {}


def test_old_proxy_upload_route_is_gone(client):
    assert client.post("/playground/files", data={"file": (__import__("io").BytesIO(b"x"), "a.png")}, content_type="multipart/form-data").status_code == 405


def test_each_browser_only_sees_its_own_prefix(app):
    a, b = app.test_client(), app.test_client()
    browser_uploads(app, ticket(a, "milik-a.png"))
    assert b.get("/playground/files").json["files"] == []
    assert [f["name"] for f in a.get("/playground/files").json["files"]] == ["milik-a.png"]


def test_ticket_refused_for_bad_type_empty_big_and_too_many(app, client):
    assert ticket(client, "x.html").status_code == 400
    assert ticket(client, "x.png", 0).status_code == 400
    assert ticket(client, "x.png", 1001).status_code == 413
    assert client.post("/playground/upload-url", data={"name": "x.png", "size": "abc"}).status_code == 400
    for n in ("1.png", "2.png", "3.png"):
        browser_uploads(app, ticket(client, n))
    r = ticket(client, "4.png")
    assert r.status_code == 409 and "Maksimal 3" in r.json["message"]
    assert ticket(client, "1.png").status_code == 200  # menimpa file yang sama tetap boleh


def test_filename_cannot_escape_prefix(client):
    key = ticket(client, "../../poster/tech-talk-201.png").json["fields"]["key"]
    assert key.count("/") == 2 and ".." not in key and key.startswith("playground/")


def test_ticket_is_rate_limited(app, client):
    app.config.update(RATE_LIMIT_PLAYGROUND=2)
    assert [ticket(client).status_code for _ in range(3)] == [200, 200, 429]


def test_real_boto_policy_enforces_key_type_size_and_expiry():
    """Tanpa jaringan: tanda tangan asli boto3, lalu baca policy yang akan dipaksa S3."""
    s3 = boto3.client("s3", region_name="ap-southeast-1", aws_access_key_id="AKIAFAKE", aws_secret_access_key="fake",
                      config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
    pg = Playground(s3, "bkt", max_files=5, max_bytes=1000, url_expires=300)
    pg.list = lambda v: ([], [])  # tidak memanggil S3 untuk list
    name, post, _ = pg.upload_ticket("abc", "Foto Saya.PNG", 500)
    assert post["url"] == "https://bkt.s3.ap-southeast-1.amazonaws.com/"  # host regional, langsung ke S3
    policy = json.loads(base64.b64decode(post["fields"]["policy"]))
    conds = policy["conditions"]
    assert {"key": "playground/abc/Foto_Saya.PNG"} in conds and {"Content-Type": "image/png"} in conds
    assert ["content-length-range", 1, 1000] in conds and {"bucket": "bkt"} in conds
    assert post["fields"]["x-amz-signature"]


def test_csp_allows_only_this_bucket_for_direct_upload(app, client):
    csp = client.get("/").headers["Content-Security-Policy"]
    assert f"connect-src 'self' https://{app.config['BUCKET']}.s3.{app.config['AWS_REGION']}.amazonaws.com" in csp
    assert "connect-src *" not in csp and "*.amazonaws.com;" not in csp.split("connect-src")[1]


def test_page_boot_still_renders(client):
    assert boot(client.get("/"))["total"] == 0
