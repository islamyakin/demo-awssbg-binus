from __future__ import annotations

import csv
import sys


from .models import Registrant, db
from . import emailqueue


def register_cli(app):
    @app.cli.command("export-registrants")
    def export_registrants():
        """Cetak daftar pendaftar sebagai CSV, misalnya untuk panitia."""
        out = csv.writer(sys.stdout)
        out.writerow(["id", "nama", "email", "waktu_daftar_utc"])
        for r in db.session.scalars(db.select(Registrant).order_by(Registrant.id)):
            out.writerow([r.id, r.name, r.email, r.created_at.isoformat() if r.created_at else ""])

    @app.cli.command("worker")
    def worker():
        """Worker antrean email: ambil pesan dari SQS dan kirim lewat SMTP."""
        queue = app.extensions["email_queue"]
        if not queue.enabled:
            raise SystemExit("EMAIL_QUEUE_URL belum diisi.")
        emailqueue.run(app, queue)
