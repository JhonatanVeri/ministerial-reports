"""Encrypted backup of the whole database, kept in the zone's Google Drive.

The dump is plain JSON (every table, every row), compressed and sealed with AES-256-GCM using
BACKUP_PASSPHRASE (or SECRET_KEY when it is not set). Keep the passphrase somewhere other than
Vercel: without it the backup cannot be opened. Receipts are not copied here: they already live in
Cloudinary or in the Drive archive.
"""

import base64
import enum
import gzip
import hashlib
import json
import logging
import os
import uuid
from datetime import date, datetime
from decimal import Decimal

import sqlalchemy as sa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import Base
from app.models import Zone
from app.models.common import utcnow
from app.services import app_settings
from app.services.drive import get_archive

MAGIC = b"MRB1"
SKIP = {"login_throttles"}


def _default(value: object) -> object:
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, uuid.UUID | Decimal):
        return str(value)
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, bytes):
        return base64.b64encode(value).decode()
    raise TypeError(f"Cannot serialise {type(value)}")


def _key() -> bytes:
    settings = get_settings()
    secret = settings.backup_passphrase or settings.secret_key
    return hashlib.sha256(b"ministerial-reports/backup/" + secret.encode()).digest()


def dump(db: Session) -> dict:
    tables = {}
    for table in Base.metadata.sorted_tables:
        if table.name in SKIP:
            continue
        rows = db.execute(select(table)).mappings().all()
        tables[table.name] = [dict(row) for row in rows]
    return {"created_at": utcnow().isoformat(), "tables": tables}


def seal(payload: dict) -> bytes:
    raw = gzip.compress(json.dumps(payload, default=_default).encode())
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(_key()).encrypt(nonce, raw, None)


def open_sealed(blob: bytes) -> dict:
    if not blob.startswith(MAGIC):
        raise ValueError("Not a backup file")
    nonce, sealed = blob[4:16], blob[16:]
    return json.loads(gzip.decompress(AESGCM(_key()).decrypt(nonce, sealed, None)))


def _coerce(column: sa.Column, value: object) -> object:
    """Gives a value read from the JSON file the type the column expects."""
    if value is None:
        return None
    kind = column.type
    if isinstance(kind, sa.Enum) and kind.enum_class is not None:
        return kind.enum_class(value)
    if isinstance(kind, sa.DateTime):
        return datetime.fromisoformat(str(value))
    if isinstance(kind, sa.Date):
        return date.fromisoformat(str(value))
    if isinstance(kind, sa.Uuid):
        return uuid.UUID(str(value))
    if isinstance(kind, sa.LargeBinary):
        return base64.b64decode(str(value))
    if isinstance(kind, sa.Numeric):
        return Decimal(str(value))
    return value


def restore(db: Session, payload: dict) -> int:
    """Load a backup into an EMPTY database (same schema). Returns the rows written.

    It never overwrites: if any table already has rows it stops, so a restore cannot damage
    live data by mistake.
    """
    known = {table.name: table for table in Base.metadata.sorted_tables}
    unknown = set(payload["tables"]) - set(known)
    if unknown:
        raise ValueError(f"The backup has tables this version does not know: {sorted(unknown)}")
    for table in known.values():
        if db.scalar(select(sa.func.count()).select_from(table)):
            raise ValueError(f"The database is not empty ({table.name}); restore needs a new one")
    written = 0
    for table in Base.metadata.sorted_tables:
        rows = payload["tables"].get(table.name, [])
        if rows:
            db.execute(
                table.insert(),
                # columns added after the backup keep their database default
                [
                    {c.name: _coerce(c, row[c.name]) for c in table.columns if c.name in row}
                    for row in rows
                ],
            )
            written += len(rows)
    db.commit()
    return written


def run_backup(db: Session) -> dict[str, object]:
    """Upload today's backup to the first zone (or the deployment) that has a Drive configured."""
    archive = get_archive(None)
    if archive is None:
        for zone in db.scalars(select(Zone)):
            archive = get_archive(zone)
            if archive is not None:
                break
    if archive is None:
        return {"status": "skipped", "reason": "no Drive configured"}
    payload = dump(db)
    blob = seal(payload)
    name = f"respaldo-{utcnow():%Y-%m-%d-%H%M}.mrb"
    stored = archive.upload(["Respaldos"], name, "application/octet-stream", blob)
    rows = sum(len(r) for r in payload["tables"].values())
    app_settings.record_backup(db, name, rows)
    removed = 0
    prune = getattr(archive, "prune", None)
    if prune is not None:
        try:  # an old copy that cannot be deleted must never fail today's backup
            removed = prune(["Respaldos"], get_settings().backup_keep)
        except Exception:  # noqa: BLE001
            logging.getLogger("backup").exception("could not prune old backups")
    return {
        "status": "ok",
        "pruned": removed,
        "file": name,
        "bytes": len(blob),
        "rows": rows,
        "drive_id": stored.file_id,
    }
