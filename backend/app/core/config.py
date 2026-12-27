from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Ministerial Reports API"
    database_url: str = "sqlite:///./dev.db"
    secret_key: str = "dev-only-secret-change-me"
    access_token_minutes: int = 720
    invitation_hours: int = 48
    password_reset_minutes: int = 45

    frontend_url: str = "http://localhost:4200"
    cors_origins: str = "http://localhost:4200"
    jobs_token: str = ""

    email_backend: str = "log"  # "log" | "resend" | "smtp"
    email_from: str = ""  # empty: the SMTP account is the sender
    resend_api_key: str = ""
    # Gmail: smtp.gmail.com:587 with an app password (needs 2-step verification on the account)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    storage_backend: str = "memory"  # "memory" | "cloudinary"
    cloudinary_url: str = ""
    max_upload_mb: int = 4  # Vercel rejects bodies over 4.5 MB
    max_attachments_per_item: int = 5
    # Archive of old receipts in Google Drive ("none" disables it)
    drive_backend: str = "none"
    backup_keep: int = 30  # newest backups kept in Drive; older ones are deleted
    archive_after_days: int = 90
    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""
    google_drive_folder_id: str = ""  # root folder of the archive (shared by the zone)
    # Second factor: a 6-digit code e-mailed after the password (needs a real e-mail backend)
    email_login_code: bool = False
    login_code_minutes: int = 10
    login_code_max_attempts: int = 5
    login_code_resend_seconds: int = 30
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    ip_max_failed_logins: int = 30  # per address, in the same lockout window
    backup_passphrase: str = ""  # encrypts database backups; falls back to SECRET_KEY
    logo_path: str = ""  # optional church logo (PNG/JPG) used in the exports

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Make Neon / Heroku style URLs usable with the psycopg 3 driver."""
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
