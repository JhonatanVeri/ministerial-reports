"""Spanish e-mails in the app's look. Every value that comes from a user is HTML-escaped.

Layout uses tables and inline styles, which is what mail clients (Gmail, Outlook) understand.
"""

from datetime import date
from functools import lru_cache
from html import escape
from pathlib import Path

from app.core.config import get_settings
from app.services.email import EmailMessage

SITE_NAME = "ICC Distrito Nororiente"
SPAM_HINT = (
    "¿Este mensaje llegó a Spam? Ábrelo y pulsa «No es spam»: así verás el logo y los próximos "
    "correos del sistema llegarán a tu bandeja de entrada."
)
_NAVY = "#1b2a4a"
_FONT = "font-family:'Times New Roman',Times,serif;"
_MONTHS = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()


@lru_cache(maxsize=1)
def _logo_bytes() -> bytes | None:
    """The logo that travels inside every message (None if the file is missing)."""
    path = Path(__file__).resolve().parents[1] / "assets" / "logo-row.png"
    try:
        return path.read_bytes()
    except OSError:
        return None


def month_name(period: date) -> str:
    return f"{_MONTHS[period.month - 1]} de {period.year}"


def long_date(day: date) -> str:
    return f"{day.day} de {month_name(day)}"


def _paragraph(text: str, style: str = "") -> str:
    return (
        f'<p style="margin:0 0 14px;font-size:17px;line-height:1.5;{style}">'
        f"{escape(text).replace(chr(10), '<br>')}</p>"
    )


def compose(
    to: str,
    subject: str,
    title: str,
    paragraphs: list[str],
    *,
    button: tuple[str, str] | None = None,
    quote: str | None = None,
    code: str | None = None,
    note: str | None = None,
    spam_hint: bool = False,
) -> EmailMessage:
    """Build a message with a plain-text body and its HTML version."""
    text = [title, "", *paragraphs]
    inner = "".join(_paragraph(p) for p in paragraphs)
    if quote:
        text += ["", quote]
        inner += (
            f'<div style="border-left:4px solid {_NAVY};background:#f4f5f8;padding:12px 16px;'
            f'margin:0 0 18px;">{_paragraph(quote, "margin:0;")}</div>'
        )
    if code:
        text += ["", code]
        inner += (
            '<p style="margin:8px 0 20px;text-align:center;font-size:38px;letter-spacing:10px;'
            f'font-weight:bold;color:{_NAVY};">{escape(code)}</p>'
        )
    if button:
        label, url = button
        href = escape(url, quote=True)
        text += ["", f"{label}:", url]
        inner += (
            '<p style="margin:22px 0;text-align:center;">'
            f'<a href="{href}" style="display:inline-block;background:{_NAVY};color:#ffffff;'
            'text-decoration:none;font-size:18px;padding:14px 34px;border-radius:30px;">'
            f"{escape(label)}</a></p>"
            '<p style="margin:0 0 14px;font-size:13px;color:#6b7280;word-break:break-all;">'
            "Si el botón no funciona, copia este enlace en el navegador:<br>"
            f'<a href="{href}" style="color:{_NAVY};">{escape(url)}</a></p>'
        )
    if note:
        text += ["", note]
        inner += _paragraph(note, "font-size:14px;color:#6b7280;margin:0;")

    if spam_hint:
        text += ["", SPAM_HINT]
        inner += (
            f'<p style="margin:18px 0 0;padding-top:14px;border-top:1px solid #e3e6ee;'
            f'font-size:13px;line-height:1.45;color:#6b7280;">{escape(SPAM_HINT)}</p>'
        )
    embedded = _logo_bytes()
    # Embedded in the message when possible; otherwise fall back to the public address.
    logo = (
        "cid:logo-row"
        if embedded
        else escape(f"{get_settings().frontend_url}/logo-row.png", quote=True)
    )
    html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#eef0f5;{_FONT}color:#20263a;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#eef0f5;">
<tr><td align="center" style="padding:28px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
 style="max-width:560px;background:#ffffff;border:1px solid #dde1e9;border-radius:18px;{_FONT}">
<tr><td align="center" style="padding:28px 24px 16px;border-bottom:1px solid #c8ceda;">
<img src="{logo}" alt="Iglesia Cuadrangular" width="220"
 style="display:block;width:220px;max-width:100%;height:auto;">
<div style="margin-top:12px;font-size:22px;color:{_NAVY};">{SITE_NAME}</div>
</td></tr>
<tr><td style="padding:26px 32px 28px;">
<h1 style="margin:0 0 18px;font-size:26px;color:{_NAVY};{_FONT}">{escape(title)}</h1>
{inner}
</td></tr>
<tr><td align="center" style="padding:16px 24px 22px;border-top:1px solid #dde1e9;
 font-size:14px;font-style:italic;color:#4b5365;">
«Jesucristo es el mismo ayer, hoy y por los siglos»<br>Hebreos 13:8
</td></tr>
</table></td></tr></table>
</body></html>"""
    text += ["", f"— {SITE_NAME}"]
    return EmailMessage(
        to=to,
        subject=subject,
        body="\n".join(text),
        html=html,
        inline_images={"logo-row": embedded} if embedded else None,
    )
