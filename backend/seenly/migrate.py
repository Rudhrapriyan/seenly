"""Flyway-compatible migrations. Reads and writes flyway_schema_history, so a database the Java app already
migrated is left alone, and a database this app migrated can be handed back to the Java app.
Runs db/migration (+ db/seed in dev) in version order; V17 was a Java migration and is ported below."""
import pathlib
import re
import zlib

from . import config, db

ROOT = pathlib.Path(__file__).resolve().parent.parent / "db"

HISTORY = """CREATE TABLE IF NOT EXISTS flyway_schema_history (
  installed_rank INT NOT NULL PRIMARY KEY, version VARCHAR(50), description VARCHAR(200) NOT NULL,
  type VARCHAR(20) NOT NULL, script VARCHAR(1000) NOT NULL, checksum INT, installed_by VARCHAR(100) NOT NULL,
  installed_on TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, execution_time INT NOT NULL, success TINYINT(1) NOT NULL,
  KEY flyway_schema_history_s_idx (success))"""


def _version_key(v):
    return tuple(int(p) for p in v.split("."))


def _ref_base(name, user_id):
    """Payments.refBase as it was when V17 ran. Copied, not called: a migration must give the same result forever."""
    first = re.sub(r"[^A-Z]", "", name.strip().split()[0].upper()) if name.strip() else ""
    return (first or "SEENLY") + str((user_id * 7919 + 4271) % 9000 + 1000)


def _v17(c):
    with c.cursor() as cur:
        cur.execute("SELECT ref_code FROM students")
        taken = {r["ref_code"] for r in cur.fetchall()}
        cur.execute("SELECT s.user_id, u.name, s.ref_code FROM students s JOIN users u ON u.id=s.user_id ORDER BY s.user_id")
        for r in cur.fetchall():
            base = code = _ref_base(r["name"], r["user_id"])
            n = 2
            while code in taken:
                code, n = base + str(n), n + 1
            taken.add(code)
            cur.execute("UPDATE students SET old_ref_code=ref_code, ref_code=%s WHERE user_id=%s", (code, r["user_id"]))


