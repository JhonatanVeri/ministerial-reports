from app.core.config import get_settings
from app.core.security import create_invitation_token, create_reset_token
from app.models import User
from app.services.email import EmailMessage, get_email_sender


def send_invitation(user: User) -> None:
    settings = get_settings()
    token = create_invitation_token(user.id)
    link = f"{settings.frontend_url}/activate?token={token}"
    get_email_sender().send(
        EmailMessage(
            to=user.email,
            subject="Activate your Ministerial Reports account",
            body=(
                f"Hello {user.full_name},\n\n"
                f"An account was created for you. Set your password within "
                f"{settings.invitation_hours} hours using this link:\n{link}\n"
            ),
        )
    )


def send_password_reset(user: User) -> None:
    settings = get_settings()
    token = create_reset_token(user.id, user.password_hash)
    link = f"{settings.frontend_url}/reset-password?token={token}"
    get_email_sender().send(
        EmailMessage(
            to=user.email,
            subject="Reset your Ministerial Reports password",
            body=(
                f"Hello {user.full_name},\n\n"
                f"Use this link within {settings.password_reset_minutes} minutes to choose a new "
                f"password:\n{link}\n\nIf you did not ask for it, ignore this message.\n"
            ),
        )
    )
