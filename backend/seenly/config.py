"""Settings from the environment. Same variable names as the Java app (see README)."""
import os
from urllib.parse import urlparse

DEV = os.environ.get("SEENLY_DEV", "") == "1"


def _db():
    # DB_URL accepts the Java form (jdbc:mysql://host:3306/seenly) or mysql://host:3306/seenly.
    u = urlparse(os.environ.get("DB_URL", "mysql://localhost:3306/seenly").removeprefix("jdbc:"))
    return dict(host=u.hostname or "localhost", port=u.port or 3306, database=(u.path or "/seenly").lstrip("/").split("?")[0],
                user=os.environ.get("DB_USER", "root"), password=os.environ.get("DB_PASSWORD", ""))


DB = _db()
# Dev-only key so the app boots without setup (same value as application-dev.properties). Production must set it.
ENC_KEY = os.environ.get("SEENLY_ENC_KEY") or ("ZGV2LW9ubHkta2V5LWRvLW5vdC11c2UtaW4tcHJvZCE=" if DEV else "")
BASE_URL = os.environ.get("SEENLY_BASE_URL", "http://localhost:8091").rstrip("/")
MAIL_FROM = os.environ.get("MAIL_FROM", "no-reply@seenly.in")
MAILJET_KEY = os.environ.get("MAILJET_API_KEY", "")
MAILJET_SECRET = os.environ.get("MAILJET_SECRET_KEY", "")
FIRST_ADMIN_EMAIL = os.environ.get("SEENLY_ADMIN_EMAIL", "")
PUBLORA_URL = "https://api.publora.com/api/v1"
PUBLORA_WORKSPACE_KEY = os.environ.get("POSTING_WORKSPACE_KEY", "")
BOT_TOKEN = os.environ.get("SEENLY_BOT_TOKEN", "")
DAILY_CRON = os.environ.get("SEENLY_DAILY_CRON", "0 8 * * *")  # ponytail: knob only so a test server can run the daily job every minute
PORT = int(os.environ.get("PORT", "8091"))
MAX_FILE = 5 * 1024 * 1024
MAX_REQUEST = 40 * 1024 * 1024
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_TEMPLATE = os.environ.get("WHATSAPP_TEMPLATE", "")
WHATSAPP_TEMPLATE_LANG = os.environ.get("WHATSAPP_TEMPLATE_LANG", "en")
WHATSAPP_ADMIN_TO = os.environ.get("WHATSAPP_ADMIN_TO", "")
