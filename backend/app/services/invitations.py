from app.core.config import get_settings
from app.core.security import create_invitation_token, create_reset_token
from app.models import User
from app.services.email import get_email_sender
from app.services.email_templates import compose


def send_invitation(user: User) -> None:
    settings = get_settings()
    token = create_invitation_token(user.id, user.email)
    get_email_sender().send(
        compose(
            user.email,
            "Activa tu cuenta de ICC Distrito Nororiente",
            "Activa tu cuenta",
            [
                f"Hola {user.full_name},",
                "Se creó una cuenta para ti en el sistema de informes ministeriales.",
                "Crea tu contraseña para empezar a usarla.",
            ],
            button=("Activar mi cuenta", f"{settings.frontend_url}/activate?token={token}"),
            note=f"El enlace vence en {settings.invitation_hours} horas y solo sirve una vez.",
            spam_hint=True,
        )
    )


def send_password_reset(user: User) -> None:
    settings = get_settings()
    token = create_reset_token(user.id, user.password_hash, user.email)
    get_email_sender().send(
        compose(
            user.email,
            "Restablece tu contraseña",
            "Restablece tu contraseña",
            [f"Hola {user.full_name},", "Pediste elegir una contraseña nueva."],
            button=(
                "Crear contraseña nueva",
                f"{settings.frontend_url}/reset-password?token={token}",
            ),
            note=(
                f"El enlace vence en {settings.password_reset_minutes} minutos. "
                "Si no lo pediste, ignora este mensaje."
            ),
            spam_hint=True,
        )
    )
