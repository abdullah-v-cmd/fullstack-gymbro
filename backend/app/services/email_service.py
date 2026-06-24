import logging
from datetime import datetime
from email.message import EmailMessage

import aiosmtplib

from ..config import settings

logger = logging.getLogger("musclebros.email")

# Warm Gym brand palette
ACCENT = "#C2410C"   # terracotta
GREEN = "#166534"    # forest green
INK = "#1C1917"
SAND = "#FBF7F0"


def _shell(title: str, body_html: str) -> str:
    return f"""\
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:{SAND};font-family:Arial,Helvetica,sans-serif;color:{INK};">
  <div style="max-width:600px;margin:0 auto;padding:24px;">
    <div style="background:{ACCENT};border-radius:14px 14px 0 0;padding:28px 32px;">
      <h1 style="margin:0;color:#fff;font-size:26px;letter-spacing:1px;">MUSCLE&nbsp;BROS</h1>
      <p style="margin:6px 0 0;color:#FCE9DF;font-size:13px;">Built in the Gym. Shaped for Life.</p>
    </div>
    <div style="background:#fff;border:1px solid #EDE7DD;border-top:none;border-radius:0 0 14px 14px;padding:32px;">
      <h2 style="margin:0 0 16px;font-size:20px;color:{INK};">{title}</h2>
      {body_html}
      <hr style="border:none;border-top:1px solid #EDE7DD;margin:28px 0;">
      <p style="font-size:12px;color:#8A817C;margin:0;">
        Muscle Bros · UK Youth Empowerment Charity<br>
        This is an automated message. Reply to this email to reach our team.
      </p>
    </div>
  </div>
</body>
</html>"""


def _btn(label: str, color: str = ACCENT) -> str:
    return (
        f'<div style="margin:24px 0;"><a href="{settings.FRONTEND_URL}" '
        f'style="background:{color};color:#fff;text-decoration:none;padding:13px 26px;'
        f'border-radius:8px;font-weight:bold;display:inline-block;">{label}</a></div>'
    )


async def send_email(to: str, subject: str, html_body: str) -> bool:
    """Send an HTML email via Gmail SMTP. Never raises — returns success bool."""
    if not settings.smtp_configured:
        logger.warning("SMTP not configured — skipping email to %s (%s)", to, subject)
        return False

    msg = EmailMessage()
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL or settings.SMTP_USER}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content("This email requires an HTML-capable client.")
    msg.add_alternative(html_body, subtype="html")

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            start_tls=True,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            timeout=20,
        )
        logger.info("Email sent to %s: %s", to, subject)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to send email to %s: %s", to, exc)
        return False


def _fmt(dt: datetime) -> str:
    return dt.strftime("%d %b %Y")


# ---------------------------------------------------------------- templates

async def send_welcome_email(name: str, email: str) -> bool:
    body = (
        f"<p>Hi {name},</p>"
        "<p>Welcome to the Muscle Bros family. Your account is ready. "
        "You can now explore our programmes, choose a membership plan, and "
        "chat with our AI assistant any time.</p>"
        + _btn("Explore Your Account")
    )
    return await send_email(email, "Welcome to Muscle Bros", _shell("You're in.", body))


async def send_subscription_confirmation(name, email, plan_name, price, start, end, features) -> bool:
    feats = "".join(f"<li style='margin:4px 0;'>{f}</li>" for f in (features or []))
    body = (
        f"<p>Hi {name},</p>"
        f"<p>Your <strong>{plan_name}</strong> membership is now active. "
        "Time to put in the work.</p>"
        "<table style='width:100%;border-collapse:collapse;margin:16px 0;'>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Plan</td><td style='text-align:right;'><strong>{plan_name}</strong></td></tr>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Price</td><td style='text-align:right;'>£{price:.2f}</td></tr>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Start</td><td style='text-align:right;'>{_fmt(start)}</td></tr>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Renews / Expires</td><td style='text-align:right;'>{_fmt(end)}</td></tr>"
        "</table>"
        f"<p style='margin-bottom:4px;'><strong>Included:</strong></p><ul style='padding-left:18px;margin-top:0;'>{feats}</ul>"
        + _btn("Go to My Account")
    )
    return await send_email(
        email,
        f"Welcome to Muscle Bros — Your {plan_name} is Active",
        _shell(f"Your {plan_name} membership is active", body),
    )


async def send_admin_new_subscription(admin_email, user_name, user_email, plan_name, price) -> bool:
    body = (
        "<p>A new subscription has just been purchased.</p>"
        "<table style='width:100%;border-collapse:collapse;margin:16px 0;'>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Member</td><td style='text-align:right;'><strong>{user_name}</strong></td></tr>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Email</td><td style='text-align:right;'>{user_email}</td></tr>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Plan</td><td style='text-align:right;'>{plan_name}</td></tr>"
        f"<tr><td style='padding:8px 0;color:#8A817C;'>Price</td><td style='text-align:right;'>£{price:.2f}</td></tr>"
        "</table>"
    )
    return await send_email(
        admin_email,
        f"New Subscription: {user_name} joined {plan_name}",
        _shell("New subscription", body),
    )


async def send_subscription_expired(name, email, plan_name) -> bool:
    body = (
        f"<p>Hi {name},</p>"
        f"<p>Your <strong>{plan_name}</strong> membership has expired. "
        "We'd love to keep you on the path — renew any time to get straight "
        "back to training, supplements and mentorship.</p>"
        + _btn("Renew Membership", GREEN)
    )
    return await send_email(
        email,
        "Your Muscle Bros Membership Has Expired",
        _shell("Your membership has expired", body),
    )


async def send_subscription_cancelled(name, email, plan_name) -> bool:
    body = (
        f"<p>Hi {name},</p>"
        f"<p>Your <strong>{plan_name}</strong> membership has been cancelled. "
        "No hard feelings — the door's always open when you're ready to come back.</p>"
        + _btn("Rejoin Anytime", GREEN)
    )
    return await send_email(
        email,
        "Your Muscle Bros Membership Has Been Cancelled",
        _shell("Membership cancelled", body),
    )


async def send_admin_reply_email(name, email, reply_text) -> bool:
    body = (
        f"<p>Hi {name},</p>"
        f"<div style='background:{SAND};border-left:4px solid {ACCENT};padding:14px 18px;border-radius:6px;'>{reply_text}</div>"
        "<p style='margin-top:18px;'>— The Muscle Bros Team</p>"
    )
    return await send_email(
        email,
        "Re: Your Message to Muscle Bros",
        _shell("A reply from Muscle Bros", body),
    )
