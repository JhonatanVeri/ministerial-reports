"""Sign-in page pictures: public to view, managed by the administrator and zonal pastors."""

import io
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.models import LoginImage, Role
from app.models.branding import BACKGROUND, GALLERY
from app.services.attachments import delete_files
from app.services.storage import get_storage

router = APIRouter(tags=["branding"])
# one sign-in page for every zone, so only the administrator changes it
Managers = Depends(require_roles(Role.ADMIN))
MAX_GALLERY = 12
ALLOWED = {"JPEG", "PNG", "WEBP"}
LIMITS = {BACKGROUND: 2000, GALLERY: 900}  # longest side in pixels after resizing


class LoginImageOut(BaseModel):
    id: uuid.UUID
    slot: str
    position: int
    url: str


def _out(image: LoginImage) -> LoginImageOut:
    return LoginImageOut(
        id=image.id,
        slot=image.slot,
        position=image.position,
        url=f"/api/public/login-images/{image.id}/file",
    )


def _prepare(data: bytes, slot: str) -> bytes:
    """Check it is a real picture and re-encode it smaller (fast pages, no metadata)."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        image = Image.open(io.BytesIO(data))
        if image.format not in ALLOWED:
            raise HTTPException(415, "Only JPEG, PNG or WebP pictures are accepted")
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(415, "That file is not a valid picture") from exc
    image = ImageOps.exif_transpose(image).convert("RGB")  # phones store the rotation apart
    image.thumbnail((LIMITS[slot], LIMITS[slot]))
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=82, optimize=True)
    return out.getvalue()


@router.get("/public/login-images", response_model=list[LoginImageOut])
def list_login_images(db: DbSession, response: Response) -> list[LoginImageOut]:
    response.headers["Cache-Control"] = "no-cache"  # the list changes; the files are immutable
    rows = db.scalars(select(LoginImage).order_by(LoginImage.slot, LoginImage.position)).all()
    return [_out(row) for row in rows]


@router.get("/public/login-images/{image_id}/file")
def login_image_file(image_id: uuid.UUID, db: DbSession) -> Response:
    image = db.get(LoginImage, image_id)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    data = get_storage().read(image.storage_key, image.resource_type, image.file_format)
    # The id changes whenever the picture is replaced, so it can be cached for a long time.
    return Response(
        data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400, immutable"}
    )


@router.post(
    "/login-images", response_model=LoginImageOut, status_code=201, dependencies=[Managers]
)
def add_login_image(
    db: DbSession,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
    slot: Annotated[str, Form()],
) -> LoginImageOut:
    if slot not in (BACKGROUND, GALLERY):
        raise HTTPException(400, "slot must be 'background' or 'gallery'")
    settings = get_settings()
    raw = file.file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(413, f"The picture is larger than {settings.max_upload_mb} MB")
    existing = db.scalars(select(LoginImage).where(LoginImage.slot == slot)).all()
    if slot == GALLERY and len(existing) >= MAX_GALLERY:
        raise HTTPException(
            409, f"The gallery holds at most {MAX_GALLERY} pictures; remove one first"
        )
    data = _prepare(raw, slot)
    stored = get_storage().upload(data, "ministerial-reports/login", "jpg")
    position = (
        db.scalar(
            select(func.coalesce(func.max(LoginImage.position), -1)).where(LoginImage.slot == slot)
        )
        + 1
    )
    image = LoginImage(
        slot=slot,
        position=position,
        storage_key=stored.key,
        resource_type=stored.resource_type,
        file_format=stored.file_format,
        size_bytes=stored.size,
        created_by=user.id,
    )
    db.add(image)
    if slot == BACKGROUND:  # a single background: the new one replaces the old
        for old in existing:
            db.delete(old)
    db.commit()
    if slot == BACKGROUND:
        delete_files([(old.storage_key, old.resource_type) for old in existing])
    return _out(image)


class OrderIn(BaseModel):
    ids: list[uuid.UUID]


@router.put("/login-images/order", response_model=list[LoginImageOut], dependencies=[Managers])
def reorder_gallery(payload: OrderIn, db: DbSession) -> list[LoginImageOut]:
    """Sets the order of the gallery: `ids` must be every gallery picture, once each."""
    gallery = {
        row.id: row for row in db.scalars(select(LoginImage).where(LoginImage.slot == GALLERY))
    }
    if len(set(payload.ids)) != len(payload.ids) or set(payload.ids) != set(gallery):
        raise HTTPException(400, "The list must contain every gallery picture exactly once")
    for position, image_id in enumerate(payload.ids):
        gallery[image_id].position = position
    db.commit()
    return [_out(gallery[image_id]) for image_id in payload.ids]


@router.put("/login-images/{image_id}/file", response_model=LoginImageOut, dependencies=[Managers])
def replace_login_image(
    image_id: uuid.UUID, db: DbSession, user: CurrentUser, file: Annotated[UploadFile, File()]
) -> LoginImageOut:
    """Swaps the picture and keeps its place. It gets a new id: the old one is cached for a day."""
    old = db.get(LoginImage, image_id)
    if old is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    settings = get_settings()
    raw = file.file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(413, f"The picture is larger than {settings.max_upload_mb} MB")
    data = _prepare(raw, old.slot)
    stored = get_storage().upload(data, "ministerial-reports/login", "jpg")
    new = LoginImage(
        slot=old.slot,
        position=old.position,
        storage_key=stored.key,
        resource_type=stored.resource_type,
        file_format=stored.file_format,
        size_bytes=stored.size,
        created_by=user.id,
    )
    db.add(new)
    db.delete(old)
    db.commit()
    delete_files([(old.storage_key, old.resource_type)])
    return _out(new)


@router.delete("/login-images/{image_id}", status_code=204, dependencies=[Managers])
def delete_login_image(image_id: uuid.UUID, db: DbSession) -> Response:
    image = db.get(LoginImage, image_id)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    db.delete(image)
    db.commit()
    delete_files([(image.storage_key, image.resource_type)])
    return Response(status_code=204)
