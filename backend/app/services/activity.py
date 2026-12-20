import uuid

from sqlalchemy.orm import Session

from app.models import ActivityLog, User


def record(
    db: Session, actor: User, action: str, target: str, zone_id: uuid.UUID | None = None
) -> None:
    """Add one entry; the caller commits it together with the change it describes."""
    db.add(ActivityLog(actor_id=actor.id, action=action, target=target[:255], zone_id=zone_id))


def device_name(user_agent: str) -> str:
    """A short "browser on system" label; the full header is not kept."""
    browsers = (
        ("Edg/", "Edge"),
        ("Firefox/", "Firefox"),
        ("Chrome/", "Chrome"),
        ("Safari/", "Safari"),
    )
    systems = (
        ("Android", "Android"),
        ("iPhone", "iPhone"),
        ("iPad", "iPad"),
        ("Windows", "Windows"),
        ("Mac OS", "Mac"),
        ("Linux", "Linux"),
    )
    browser = next((name for key, name in browsers if key in user_agent), "Navegador")
    system = next((name for key, name in systems if key in user_agent), "equipo desconocido")
    return f"{browser} en {system}"
