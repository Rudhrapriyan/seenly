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


def migrate(seed=config.DEV):
    found = {}
    for d in ["migration"] + (["seed"] if seed else []):
        for f in (ROOT / d).glob("V*__*.sql"):
            v, desc = f.stem[1:].split("__", 1)
            found[v.replace("_", ".")] = (desc.replace("_", " "), f)
    found["17"] = ("Ref codes without phone", None)
    c = db.connect(multi=True)
    try:
        with c.cursor() as cur:
            cur.execute(HISTORY)
            # Same as the Java app's repair(): drop failed rows so a fixed migration can re-run.
            cur.execute("DELETE FROM flyway_schema_history WHERE success=0")
            cur.execute("SELECT version FROM flyway_schema_history WHERE version IS NOT NULL")
            done = {r["version"] for r in cur.fetchall()}
            cur.execute("SELECT COALESCE(MAX(installed_rank),0) m FROM flyway_schema_history")
            rank = cur.fetchone()["m"]
        for v in sorted(found, key=_version_key):
            if v in done:
                continue
            desc, f = found[v]
            if f is None:
                _v17(c)
                kind, script, checksum = "JDBC", "db.migration.V17__Ref_codes_without_phone", None
            else:
                sql = f.read_text(encoding="utf-8")
                with c.cursor() as cur:
                    cur.execute(sql)
                    while cur.nextset():
                        pass
                kind, script = "SQL", f.name
                checksum = zlib.crc32(sql.encode()) - (1 << 32 if zlib.crc32(sql.encode()) >= 1 << 31 else 0)
            rank += 1
            with c.cursor() as cur:
                cur.execute("INSERT INTO flyway_schema_history (installed_rank, version, description, type, script, checksum,"
                            " installed_by, execution_time, success) VALUES (%s,%s,%s,%s,%s,%s,'seenly-py',0,1)",
                            (rank, v, desc, kind, script, checksum))
            print(f"migrated V{v} {desc}")
    finally:
        c.close()


if __name__ == "__main__":
    migrate()
