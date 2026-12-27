from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    AssignmentKind,
    Church,
    PastorAssignment,
    Role,
    User,
    Zone,
    ZoneAssignment,
)

PASSWORD = "Sup3rsecret!pass"


def make_user(
    db: Session, email: str, role: Role = Role.PASTOR, password: str | None = PASSWORD
) -> User:
    user = User(
        email=email,
        full_name=email.split("@")[0].title(),
        role=role,
        password_hash=hash_password(password) if password else None,
        data_notice_accepted_at=datetime(2024, 1, 1, tzinfo=UTC),
    )
    db.add(user)
    db.commit()
    return user


def make_zone(db: Session, name: str = "Zona Sur") -> Zone:
    zone = Zone(name=name)
    db.add(zone)
    db.commit()
    return zone


def make_church(db: Session, zone: Zone, name: str = "Iglesia Central") -> Church:
    church = Church(
        zone_id=zone.id, name=name, place="Bucaramanga", created_at=datetime(2024, 1, 1, tzinfo=UTC)
    )
    db.add(church)
    db.commit()
    return church


def assign_zonal(db: Session, user: User, zone: Zone, start: date = date(2024, 1, 1)) -> None:
    db.add(ZoneAssignment(user_id=user.id, zone_id=zone.id, start_date=start))
    db.commit()


def assign_pastor(
    db: Session,
    user: User,
    church: Church,
    kind: AssignmentKind = AssignmentKind.TITULAR,
    start: date = date(2024, 1, 1),
) -> None:
    db.add(PastorAssignment(user_id=user.id, church_id=church.id, kind=kind, start_date=start))
    db.commit()


def login(client, email: str, password: str = PASSWORD) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
