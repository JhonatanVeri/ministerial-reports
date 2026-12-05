# ruff: noqa: F811, F401
import io

from PIL import Image

from app.models import Role
from app.services.storage import MemoryStorage, set_storage
from tests.factories import make_user
from tests.test_login_protection import _login


def _picture(fmt="PNG", size=(1200, 800)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, format=fmt)
    return buffer.getvalue()


def _headers(client, db_session, email="admin@example.org", role=Role.ADMIN):
    make_user(db_session, email, role)
    token = _login(client, email).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _upload(client, headers, slot="gallery", data=None, name="a.png"):
    return client.post(
        "/api/login-images",
        data={"slot": slot},
        files={"file": (name, data or _picture(), "image/png")},
        headers=headers,
    )


def test_anyone_can_list_and_fetch_the_pictures_without_signing_in(client, db_session):
    set_storage(MemoryStorage())
    headers = _headers(client, db_session)
    created = _upload(client, headers).json()
    listing = client.get("/api/public/login-images")
    assert [i["id"] for i in listing.json()] == [created["id"]]
    file = client.get(created["url"])
    assert file.status_code == 200 and file.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(file.content)).width <= 900  # resized for the gallery


def test_zonal_pastors_can_manage_but_pastors_cannot(client, db_session):
    set_storage(MemoryStorage())
    zonal = _headers(client, db_session, "zonal@example.org", Role.ZONAL)
    pastor = _headers(client, db_session, "pastor@example.org", Role.PASTOR)
    assert _upload(client, zonal).status_code == 201
    assert _upload(client, pastor).status_code == 403
    assert (
        client.delete(
            "/api/login-images/00000000-0000-0000-0000-000000000000", headers=pastor
        ).status_code
        == 403
    )


def test_the_gallery_holds_twelve_and_the_background_is_replaced(client, db_session):
    set_storage(MemoryStorage())
    headers = _headers(client, db_session)
    for _ in range(12):
        assert _upload(client, headers).status_code == 201
    assert _upload(client, headers).status_code == 409
    first = _upload(client, headers, slot="background").json()
    second = _upload(client, headers, slot="background").json()
    ids = [
        i["id"] for i in client.get("/api/public/login-images").json() if i["slot"] == "background"
    ]
    assert ids == [second["id"]] and first["id"] != second["id"]


def test_only_real_pictures_are_accepted(client, db_session):
    set_storage(MemoryStorage())
    headers = _headers(client, db_session)
    assert _upload(client, headers, data=b"%PDF-1.4 not a picture", name="x.png").status_code == 415
    assert _upload(client, headers, slot="nope").status_code == 400


def test_deleting_a_picture_removes_it(client, db_session):
    storage = MemoryStorage()
    set_storage(storage)
    headers = _headers(client, db_session)
    created = _upload(client, headers).json()
    assert client.delete(f"/api/login-images/{created['id']}", headers=headers).status_code == 204
    assert client.get("/api/public/login-images").json() == []
    assert storage.files == {}
