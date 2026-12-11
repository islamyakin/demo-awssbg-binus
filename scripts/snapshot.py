"""Bikin salinan statis halaman untuk checker tasteskill (mereka cuma bisa buka file HTML lewat http).

Jalankan dari folder project:
    .venv/bin/python scripts/snapshot.py

Hasil di .taste-skill/site/ (tidak di-commit):
    index.html            halaman dengan poster palsu
    kosong.html           halaman tanpa poster (empty state)
    sukses.html           halaman setelah daftar berhasil (flash ok)
    galat.html            halaman dengan flash error
    static/               salinan app/static, di path yang dirujuk HTML
Poster palsu dibuat sekali di .taste-skill/poster.png (butuh Google Chrome untuk render).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
OUT = ROOT / ".taste-skill"
SITE = OUT / "site"
POSTER = OUT / "poster.png"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
POSTER_HTML = """<!doctype html><meta charset=utf-8><style>
body{margin:0;width:1080px;height:1350px;background:#0f2d5b;color:#edf6ff;font:500 64px/1.1 system-ui;display:flex;flex-direction:column;justify-content:space-between;padding:96px;box-sizing:border-box}
b{color:#ff9900;font-size:40px;letter-spacing:.04em}h1{font-size:150px;margin:0;line-height:1}p{margin:0;font-size:44px;color:#4db2ff}</style>
<b>AWS SBG BINUS</b><div><h1>AWS Core Services 201</h1><p>Amazon VPC &bull; Amazon S3 &bull; AWS IAM</p></div><span>AWS Student Builder Group</span>"""


class FakeStore:
    def __init__(self, url=None, error=None):
        self._url, self._error = url, error

    def url(self):
        return (None, self._error) if self._error else (self._url, None)


def make_poster() -> None:
    if POSTER.exists():
        return
    OUT.mkdir(exist_ok=True)
    html = OUT / "poster.html"
    html.write_text(POSTER_HTML)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--screenshot={POSTER}",
                    "--window-size=1080,1350", html.as_uri()], check=True, capture_output=True)
    html.unlink()


def render(poster_url, poster_error, flashes=()):
    app = create_app({"TESTING": True, "SECRET_KEY": "snapshot", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False})
    app.extensions["poster_store"] = FakeStore(poster_url, poster_error)
    from app.models import Registrant, db
    with app.app_context():
        db.session.add_all([Registrant(name=f"Peserta {i}", email=f"p{i}@example.com") for i in range(24)])
        db.session.commit()
    c = app.test_client()
    with c.session_transaction() as s:
        s["_flashes"] = list(flashes)
    return c.get("/").get_data(as_text=True)


def main() -> None:
    make_poster()
    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir(parents=True)
    shutil.copytree(ROOT / "app" / "static", SITE / "static")
    shutil.copy(POSTER, SITE / "static" / "poster.png")
    ok = "/static/poster.png"
    pages = {
        "index.html": render(ok, None),
        "kosong.html": render(None, "Cek IAM role di EC2 dan nama bucket."),
        "sukses.html": render(ok, None, [("ok", "Terima kasih, Budi. Pendaftaranmu sudah tercatat.")]),
        "galat.html": render(ok, None, [("error", "Email ini sudah terdaftar.")]),
    }
    for name, html in pages.items():
        (SITE / name).write_text(html)
    print("ok:", ", ".join(pages), "->", SITE)


if __name__ == "__main__":
    main()
