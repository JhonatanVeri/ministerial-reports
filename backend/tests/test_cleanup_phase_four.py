"""Regression tests for the fourth phase of the forensic audit."""

import io
from datetime import timedelta

from PIL import Image

from app.api.branding import _prepare
from app.models import LoginThrottle
from app.models.common import utcnow
from app.services import throttle


def test_a_sideways_phone_photo_is_turned_upright():
    picture = Image.new("RGB", (40, 20))
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees
    raw = io.BytesIO()
    picture.save(raw, format="JPEG", exif=exif)
    assert Image.open(io.BytesIO(_prepare(raw.getvalue(), "background"))).size == (20, 40)


def test_old_sign_in_counters_are_dropped(db_session):
    old = utcnow() - timedelta(days=30)
    db_session.add(LoginThrottle(key="e:old", failures=1, updated_at=old))
    db_session.add(LoginThrottle(key="e:new", failures=1))
    db_session.add(
        LoginThrottle(
            key="e:locked", failures=0, updated_at=old, locked_until=utcnow() + timedelta(hours=1)
        )
    )
    db_session.commit()
    throttle.purge(db_session)
    assert sorted(row.key for row in db_session.query(LoginThrottle)) == ["e:locked", "e:new"]
