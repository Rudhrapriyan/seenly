"""Raw SQL helpers, the Python twin of Spring's JdbcClient.

One connection per thread (FastAPI runs sync handlers in a thread pool), autocommit on.
Placeholders are pymysql's: %s (positional) or %(name)s; a literal % in SQL is written %%.
Lists/tuples as params expand for IN (%s).
ponytail: thread-local connections instead of a pool; fine for one small server.
"""
import contextlib
import threading

import pymysql
from pymysql.constants import CLIENT

from . import config

_local = threading.local()
_INT = {pymysql.constants.FIELD_TYPE.TINY, pymysql.constants.FIELD_TYPE.LONG, pymysql.constants.FIELD_TYPE.LONGLONG}


class Cursor(pymysql.cursors.DictCursor):
    """Rows as dicts, with one-digit integer columns as True/False: TINYINT(1) flags and expressions like EXISTS(...) or
    `x IS NULL`, which Java read with getBoolean. Without this React prints a stray "0" for {flag && ...}."""

    def _conv_row(self, row):
        r = super()._conv_row(row)
        flags = getattr(self, "_flags", None)
        if flags is None:
            flags = self._flags = [d[0] for d in self.description or () if d[1] in _INT and d[3] == 1]
        for k in flags:
            if r[k] is not None:
                r[k] = bool(r[k])
        return r

    def _do_get_result(self):
        self._flags = None
        super()._do_get_result()


def connect(database=None, multi=False):
    return pymysql.connect(**{**config.DB, **({"database": database} if database else {})}, autocommit=True,
                           charset="utf8mb4", cursorclass=Cursor,
                           init_command="SET time_zone='+05:30'",  # every time in the app is IST, like the Java pool
                           # FOUND_ROWS: an UPDATE reports matched rows, like the Java driver, not only changed ones.
                           client_flag=CLIENT.FOUND_ROWS | (CLIENT.MULTI_STATEMENTS if multi else 0))


def conn():
    c = getattr(_local, "conn", None)
    if c is None or not c.open:
        c = _local.conn = connect()
    else:
        try:
            c.ping()
        except pymysql.err.Error:  # the server dropped it (idle timeout, restart): open a fresh one
            c = _local.conn = connect()
    return c


def _cur(sql, params):
    cur = conn().cursor()
    cur.execute(sql, params if params else None)
    return cur


def rows(sql, *params):
    with _cur(sql, params) as cur:
        return list(cur.fetchall())


def row(sql, *params):
    with _cur(sql, params) as cur:
        return cur.fetchone()


def val(sql, *params):
    """First column of the first row, or None."""
    r = row(sql, *params)
    return None if r is None else next(iter(r.values()))


def col(sql, *params):
    """First column of every row."""
    return [next(iter(r.values())) for r in rows(sql, *params)]


def run(sql, *params):
    """INSERT/UPDATE/DELETE. Returns lastrowid for an insert that made one, else rowcount."""
    with _cur(sql, params) as cur:
        return cur.lastrowid or cur.rowcount


@contextlib.contextmanager
def tx():
    """Everything inside runs in one transaction on this thread's connection (Spring's @Transactional)."""
    c = conn()
    if getattr(_local, "in_tx", False):
        yield
        return
    _local.in_tx = True
    c.begin()
    try:
        yield
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        _local.in_tx = False
