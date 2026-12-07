import re
import sqlite3

def extract_sql(answer: str) -> str | None:
    """Return the SQL when the answer contains exactly one SQL code block."""
    blocks = re.findall(
        r"^```sql[ \t]*\r?\n(.*?)^```[ \t]*\r?$",
        answer,
        flags=re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )

    if len(blocks) == 1:
        return blocks[0].strip() or None

    return None

ALLOWED_FUNCTIONS = {
    "avg", "coalesce", "count", "length", "lower",
    "max", "min", "round", "sum", "upper",
}


def authorize_query(action, arg1, arg2, database, trigger):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ):
        return sqlite3.SQLITE_OK

    if action == sqlite3.SQLITE_FUNCTION and arg2 in ALLOWED_FUNCTIONS:
        return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY


def run_readonly_query(db_bytes, sql):
    """Run one query and return column names, up to 100 rows, and a more-rows flag."""
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(db_bytes)
        db.execute("PRAGMA query_only = ON")
        db.set_authorizer(authorize_query)

        cursor = db.execute(sql)
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(101)
        return columns, rows[:100], len(rows) > 100
    finally:
        db.close()