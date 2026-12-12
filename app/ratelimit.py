from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import ceil

from .models import RateHit, db


def hit(rules, window: int) -> int:
    """Catat satu percobaan untuk tiap (key, batas) di rules.

    Return 0 kalau semua masih di bawah batas (percobaan dicatat), atau jumlah detik yang harus ditunggu.
    Percobaan yang ditolak tidak dicatat, jadi menunggu selalu ada ujungnya.
    """
    rules = [(k, n) for k, n in rules if n > 0]
    if not rules or window <= 0:
        return 0
    now = datetime.now(timezone.utc)
    since = now - timedelta(seconds=window)
    db.session.execute(db.delete(RateHit).where(RateHit.created_at < since))
    wait = 0
    for key, limit in rules:
        times = db.session.scalars(
            db.select(RateHit.created_at).where(RateHit.key == key, RateHit.created_at >= since).order_by(RateHit.created_at)
        ).all()
        if len(times) >= limit:
            # Slot kosong lagi saat hit ke-(len-limit+1) lewat dari jendela.
            frees_at = times[len(times) - limit]
            if frees_at.tzinfo is None:  # SQLite mengembalikan waktu tanpa zona
                frees_at = frees_at.replace(tzinfo=timezone.utc)
            wait = max(wait, ceil((frees_at + timedelta(seconds=window) - now).total_seconds()))
    if wait:
        db.session.commit()
        return max(wait, 1)
    # ponytail: baca lalu tulis tanpa lock, dua request bersamaan bisa lolos sekali. Cukup untuk batas lunak ini.
    db.session.add_all(RateHit(key=k) for k, _ in rules)
    db.session.commit()
    return 0
