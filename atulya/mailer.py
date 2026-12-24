"""Private SMTP notification helper with branded HTML + plain-text templates.

Recipient and credentials are read strictly from server-side environment
configuration (never rendered in public HTML, templates, or client responses).
"""
from __future__ import annotations

from email.message import EmailMessage
from email.utils import make_msgid
from html import escape
import logging
import smtplib
from typing import Iterable, Optional, Tuple

logger = logging.getLogger(__name__)


def build_email_html(
    *,
    badge: str,
    title: str,
    subtitle: str,
    fields: Iterable[Tuple[str, str]],
    sections: Iterable[Tuple[str, str]],
    reply_email: Optional[str] = None,
    inline_photo_cid: Optional[str] = None,
    photo_caption: Optional[str] = None,
) -> str:
    """Render an inbox-safe, Atulya Yatra branded HTML email."""
    rows_html = []
    for label, value in fields:
        if not value:
            continue
        rows_html.append(
            f'<tr>'
            f'<td style="padding:10px 12px;border-bottom:1px solid #e5e8e2;width:140px;'
            f'font-size:13px;font-weight:600;color:#4a5a50;vertical-align:top;">{escape(label)}</td>'
            f'<td style="padding:10px 12px;border-bottom:1px solid #e5e8e2;'
            f'font-size:14px;color:#17251d;vertical-align:top;">{escape(value)}</td>'
            f'</tr>'
        )

    sections_html = []
    for heading, content in sections:
        if not content:
            continue
        formatted = escape(content).replace("\n", "<br>")
        sections_html.append(
            f'<div style="margin-top:20px;">'
            f'<div style="font-size:12px;font-weight:700;letter-spacing:0.6px;text-transform:uppercase;'
            f'color:#1f6f4a;margin-bottom:8px;">{escape(heading)}</div>'
            f'<div style="padding:16px 18px;background:#f4f6f1;border-left:3px solid #1f6f4a;'
            f'border-radius:0 10px 10px 0;font-size:14px;line-height:1.65;color:#1e2d24;">{formatted}</div>'
            f'</div>'
        )

    photo_html = ""
    if inline_photo_cid:
        cap = escape(photo_caption or "Uploaded photograph")
        photo_html = (
            f'<div style="margin-top:22px;">'
            f'<div style="font-size:12px;font-weight:700;letter-spacing:0.6px;text-transform:uppercase;'
            f'color:#1f6f4a;margin-bottom:8px;">Attached Photograph</div>'
            f'<div style="border:1px solid #dce2da;border-radius:12px;overflow:hidden;background:#f8f9f6;">'
            f'<img src="cid:{inline_photo_cid}" alt="{cap}" '
            f'style="display:block;width:100%;max-height:360px;object-fit:cover;">'
            f'<div style="padding:8px 12px;font-size:12px;color:#5a695f;">{cap} (also attached in full resolution)</div>'
            f'</div></div>'
        )

    reply_html = ""
    if reply_email:
        safe_mail = escape(reply_email)
        reply_html = (
            f'<div style="margin-top:26px;">'
            f'<a href="mailto:{safe_mail}" style="display:inline-block;padding:11px 22px;'
            f'background:#1f6f4a;color:#ffffff;text-decoration:none;border-radius:999px;'
            f'font-size:14px;font-weight:600;">Reply to {safe_mail}</a>'
            f'</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"></head>
<body style="margin:0;padding:0;background:#f2f0e6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#17251d;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f2f0e6;padding:28px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:620px;background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #dde1d8;">
          <tr>
            <td style="background:#14281d;padding:22px 26px;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                <tr>
                  <td>
                    <span style="display:inline-block;width:32px;height:32px;line-height:32px;text-align:center;background:#1f6f4a;color:#ffffff;border-radius:8px;font-size:16px;font-weight:700;vertical-align:middle;margin-right:10px;">अ</span>
                    <span style="font-size:18px;font-weight:700;color:#ffffff;vertical-align:middle;">Atulya Yatra</span>
                  </td>
                  <td align="right">
                    <span style="display:inline-block;padding:5px 12px;border-radius:999px;background:rgba(255,255,255,0.14);color:#cfe4d4;font-size:12px;font-weight:600;">{escape(badge)}</span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:26px;">
              <h1 style="margin:0 0 6px;font-size:22px;line-height:1.25;color:#14281d;font-family:Georgia,'Times New Roman',serif;">{escape(title)}</h1>
              <p style="margin:0 0 20px;font-size:14px;color:#5a695f;">{escape(subtitle)}</p>
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;border-top:1px solid #e5e8e2;">
                {''.join(rows_html)}
              </table>
              {''.join(sections_html)}
              {photo_html}
              {reply_html}
            </td>
          </tr>
          <tr>
            <td style="padding:16px 26px;background:#f8f7f2;border-top:1px solid #e5e8e2;font-size:12px;color:#6c7b71;">
              Sent privately from Atulya Yatra · भारत की अनसुनी कहानियाँ
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def send_notification(
    config: dict,
    *,
    subject: str,
    body: str,
    html_body: Optional[str] = None,
    reply_to: Optional[str] = None,
    attachment: Optional[Tuple[str, bytes, str]] = None,
    inline_photo_cid: Optional[str] = None,
) -> bool:
    """Send a branded multipart notification email to the configured private inbox."""
    recipient = str(config.get("NOTIFY_EMAIL") or "").strip()
    username = str(config.get("SMTP_USERNAME") or "").strip()
    password = str(config.get("SMTP_PASSWORD") or "").strip()
    host = str(config.get("SMTP_HOST") or "smtp.gmail.com").strip()
    try:
        port = int(config.get("SMTP_PORT") or 587)
    except (TypeError, ValueError):
        port = 587

    if not (recipient and username and password and host):
        logger.info("SMTP notification skipped: mail credentials not configured.")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Atulya Yatra <{username}>"
    msg["To"] = recipient
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)

    if html_body:
        msg.add_alternative(html_body, subtype="html")
        if attachment and inline_photo_cid:
            filename, data, mime_type = attachment
            maintype, _, subtype = (mime_type or "image/jpeg").partition("/")
            # Attach inline for the HTML preview card AND as a downloadable attachment.
            msg.get_payload()[1].add_related(
                data,
                maintype=maintype or "image",
                subtype=subtype or "jpeg",
                cid=f"<{inline_photo_cid}>",
                filename=filename,
            )

    if attachment:
        filename, data, mime_type = attachment
        maintype, _, subtype = (mime_type or "application/octet-stream").partition("/")
        msg.add_attachment(
            data,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=filename,
        )

    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(msg)
        return True
    except Exception as exc:  # pragma: no cover - external SMTP network error
        logger.warning("SMTP notification failed (%s).", type(exc).__name__)
        return False


def new_photo_cid() -> str:
    """Generate a clean Content-ID (without angle brackets) for inline email images."""
    return make_msgid(domain="atulya.local").strip("<>")
