"""Activity log. The administrator sees account and organisation actions only (never reports);
a zonal pastor also sees what was sent, received and returned in their zone."""

import io
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Response
from openpyxl import Workbook
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, require_roles
from app.models import ActivityLog, Church, Report, ReportEvent, Role, User
from app.services import access

router = APIRouter(tags=["activity"])
AdminOrZonal = Depends(require_roles(Role.ADMIN, Role.ZONAL))
LIMIT = 500
# about what a church reported: not for the administrator
PRIVATE = ("report_deleted", "historical_saved", "historical_deleted", "person_deleted")
REPORT_EVENTS = ("submitted", "update_sent", "received", "returned")
LABELS = {
    "zone_created": "Creó la zona",
    "church_created": "Creó la iglesia",
    "zone_renamed": "Cambió el nombre de la zona",
    "church_edited": "Editó la iglesia",
    "church_deactivated": "Desactivó la iglesia",
    "church_reactivated": "Reactivó la iglesia",
    "user_edited": "Editó los datos de",
    "user_reactivated": "Reactivó la cuenta",
    "report_deleted": "Eliminó un informe sin enviar",
    "security_policy": "Cambió quién recibe código por correo",
    "rubro_edited": "Editó el rubro",
    "zone_deactivated": "Desactivó la zona",
    "zone_reactivated": "Reactivó la zona",
    "zonal_ended": "Terminó el periodo del pastor zonal",
    "rubro_reopened": "Reactivó el rubro",
    "zonal_assigned": "Asignó pastor zonal",
    "pastor_assigned": "Asignó pastor",
    "user_invited": "Invitó",
    "invitation_resent": "Reenvió invitación",
    "user_deactivated": "Desactivó la cuenta",
    "user_unlocked": "Desbloqueó la cuenta",
    "two_factor_reset": "Restableció la doble autenticación",
    "parameter_set": "Cambió un parámetro",
    "rubro_created": "Creó el rubro",
    "rubro_ended": "Terminó el rubro",
    "drive_connected": "Conectó Google Drive",
    "historical_saved": "Guardó meses anteriores",
    "historical_deleted": "Quitó un mes anterior",
    "person_deleted": "Suprimió una persona del directorio",
    "submitted": "Envió informe",
    "update_sent": "Envió actualización",
    "received": "Recibió informe",
    "returned": "Devolvió informe",
}


class ActivityOut(BaseModel):
    at: datetime
    actor: str
    action: str
    label: str
    target: str


def _utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _entries(db, user: User) -> list[ActivityOut]:
    logs = select(ActivityLog, User.full_name).join(User, User.id == ActivityLog.actor_id)
    if user.role == Role.ZONAL:
        logs = logs.where(ActivityLog.zone_id.in_(access.zonal_zone_ids(db, user)))
    else:
        logs = logs.where(ActivityLog.action.not_in(PRIVATE))
    found = [
        ActivityOut(
            at=_utc(log.created_at),
            actor=name,
            action=log.action,
            label=LABELS.get(log.action, log.action),
            target=log.target,
        )
        for log, name in db.execute(logs.order_by(ActivityLog.created_at.desc()).limit(LIMIT))
    ]
    if user.role == Role.ZONAL:
        events = (
            select(ReportEvent, User.full_name, Church.name, Report.period)
            .join(User, User.id == ReportEvent.actor_id)
            .join(Report, Report.id == ReportEvent.report_id)
            .join(Church, Church.id == Report.church_id)
            .where(
                Church.zone_id.in_(access.zonal_zone_ids(db, user)),
                ReportEvent.event_type.in_(REPORT_EVENTS),
            )
            .order_by(ReportEvent.created_at.desc())
            .limit(LIMIT)
        )
        found += [
            ActivityOut(
                at=_utc(event.created_at),
                actor=name,
                action=event.event_type,
                label=LABELS[event.event_type],
                target=f"{church} · {period:%Y-%m}",
            )
            for event, name, church, period in db.execute(events)
        ]
    return sorted(found, key=lambda e: e.at, reverse=True)[:LIMIT]


@router.get("/activity", response_model=list[ActivityOut], dependencies=[AdminOrZonal])
def list_activity(db: DbSession, user: CurrentUser) -> list[ActivityOut]:
    return _entries(db, user)


@router.get("/activity/export", dependencies=[AdminOrZonal])
def export_activity(db: DbSession, user: CurrentUser) -> Response:
    book = Workbook()
    sheet = book.active
    sheet.title = "Actividad"
    sheet.append(["Fecha (Colombia)", "Quién", "Qué hizo", "Sobre"])
    bogota = ZoneInfo("America/Bogota")
    for entry in _entries(db, user):
        when = entry.at.astimezone(bogota).strftime("%Y-%m-%d %H:%M")
        sheet.append([when, entry.actor, entry.label, entry.target])
    for row in sheet.iter_rows():
        for cell in row:
            cell.data_type = "s"  # names typed by people are text, never formulas
    for column, width in zip("ABCD", (18, 30, 34, 50), strict=True):
        sheet.column_dimensions[column].width = width
    buffer = io.BytesIO()
    book.save(buffer)
    return Response(
        buffer.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="actividad.xlsx"'},
    )
