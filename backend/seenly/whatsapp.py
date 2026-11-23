"""WhatsApp to the admin's own number via Meta's Cloud API (WhatsApp.java). With a template (body = one {{1}}) it arrives
any time; without one Meta only delivers free text inside a 24h window after you last messaged the bot."""
import logging
import re
import threading

import httpx

from . import config

log = logging.getLogger(__name__)


def to_admin(text):
    """Off the request thread; a failure is logged, never thrown. Meta refuses a newline in a template parameter."""
    to = re.sub(r"\D", "", config.WHATSAPP_ADMIN_TO)
    if not (config.WHATSAPP_PHONE_NUMBER_ID and config.WHATSAPP_TOKEN and to):
        log.warning("WhatsApp not configured, not sent: %s", text)
        return
    line = re.sub(r"\s*\n\s*", " ", text)
    body = ({"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": line}} if not config.WHATSAPP_TEMPLATE else
            {"messaging_product": "whatsapp", "to": to, "type": "template", "template": {
                "name": config.WHATSAPP_TEMPLATE, "language": {"code": config.WHATSAPP_TEMPLATE_LANG},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": line}]}]}})

    def send():
        try:
            httpx.post(f"https://graph.facebook.com/v21.0/{config.WHATSAPP_PHONE_NUMBER_ID}/messages", json=body,
                       headers={"Authorization": "Bearer " + config.WHATSAPP_TOKEN}, timeout=30).raise_for_status()
        except Exception as e:
            log.error("WhatsApp to admin failed: %s", e)

    threading.Thread(target=send, daemon=True).start()
