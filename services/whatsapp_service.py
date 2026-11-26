import requests
from flask import current_app
from models import WhatsAppLog, db


def build_renewal_message(member) -> str:
    gym_name = current_app.config.get("GYM_NAME", "IRONFORGE FITNESS")
    return (
        f"Hi {member.name}, your {member.plan_duration}-Month membership at "
        f"{gym_name} is expiring in 2 days on {member.expiry_date.strftime('%d %b %Y')}. "
        f"Renew at the counter via Cash or UPI to keep your access uninterrupted!"
    )


def dispatch_whatsapp_message(member, message_body: str) -> WhatsAppLog:
    """
    Dispatch a WhatsApp reminder via Meta Cloud API, Twilio, or Simulation mode.
    Logs every attempt in the whatsapp_logs table.
    """
    provider = current_app.config.get("WHATSAPP_PROVIDER", "simulation")
    to_phone = member.wa_phone
    delivery_status = "Simulated"

    if provider == "meta":
        token = current_app.config.get("META_WA_TOKEN")
        phone_id = current_app.config.get("META_WA_PHONE_NUMBER_ID")
        template_name = current_app.config.get("META_WA_TEMPLATE_NAME")
        if token and phone_id:
            url = f"https://graph.facebook.com/v19.0/{phone_id}/messages"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            payload = {
                "messaging_product": "whatsapp",
                "to": to_phone,
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": "en"},
                },
            }
            try:
                resp = requests.post(url, json=payload, headers=headers, timeout=10)
                delivery_status = "Sent" if resp.ok else f"Failed ({resp.status_code})"
            except requests.RequestException:
                delivery_status = "Network Error"
        else:
            delivery_status = "Missing Meta Credentials"

    elif provider == "twilio":
        sid = current_app.config.get("TWILIO_ACCOUNT_SID")
        auth_token = current_app.config.get("TWILIO_AUTH_TOKEN")
        from_num = current_app.config.get("TWILIO_WHATSAPP_FROM")
        if sid and auth_token:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
            data = {
                "From": from_num,
                "To": f"whatsapp:+{to_phone}",
                "Body": message_body,
            }
            try:
                resp = requests.post(url, data=data, auth=(sid, auth_token), timeout=10)
                delivery_status = "Sent" if resp.ok else f"Failed ({resp.status_code})"
            except requests.RequestException:
                delivery_status = "Network Error"
        else:
            delivery_status = "Missing Twilio Credentials"

    log = WhatsAppLog(
        user_id=member.id,
        phone=member.phone,
        message_body=message_body,
        provider=provider,
        delivery_status=delivery_status,
    )
    db.session.add(log)
    db.session.commit()
    return log
