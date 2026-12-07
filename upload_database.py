import math
import sqlite3


def quote_identifier(name):
    """Quote a table or column name for SQLite."""
    return '"' + name.replace('"', '""') + '"'


def convert_value(value, sql_type):
    """Convert a spreadsheet cell using the student's selected SQL type."""
    if value is None or value == "":
        return None

    if sql_type == "TEXT":
        return str(value)

    if sql_type == "INTEGER":
        number = int(str(value).strip())
        if not -(2**63) <= number < 2**63:
            raise ValueError("Integer exceeds SQLite's supported range")
        return number

    if sql_type == "REAL":
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Expected a finite number")
        return number

    raise ValueError(f"Unsupported SQL type: {sql_type}")


def import_table(connection, table_name, frame, column_types):
    """Create and populate one table inside the caller's transaction."""
    columns = list(frame.columns)
    definitions = []

    for column in columns:
        sql_type = column_types[column]
        if sql_type not in {"TEXT", "INTEGER", "REAL"}:
            raise ValueError(f"Unsupported type for {column}: {sql_type}")
        definitions.append(f"{quote_identifier(column)} {sql_type}")

    table = quote_identifier(table_name)
    connection.execute(f"CREATE TABLE {table} ({', '.join(definitions)})")
    placeholders = ", ".join("?" for _ in columns)

    for row_number, row in enumerate(frame.itertuples(index=False, name=None), start=2):
        values = []
        for column, value in zip(columns, row):
            try:
                values.append(convert_value(value, column_types[column]))
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"{table_name}, row {row_number}, column {column}: "
                    f"{value!r} cannot be stored as {column_types[column]}."
                ) from error

        connection.execute(f"INSERT INTO {table} VALUES ({placeholders})", values)