import re

from sqlglot import exp, parse
from sqlglot.errors import ParseError

from app.core.config import settings
from app.core.exceptions import UnsafeSQLError

FORBIDDEN_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Alter, exp.Create,
    exp.Command, exp.Copy, exp.Merge, exp.Transaction, exp.Into, exp.Lock,
)

UNSAFE_FUNCTIONS = {
    "CALL", "DO", "PG_READ_FILE", "PG_LS_DIR", "DBLINK", "LO_IMPORT", "LO_EXPORT",
    "LO_GET", "LO_PUT", "PG_SLEEP", "PG_TERMINATE_BACKEND", "PG_CANCEL_BACKEND",
    "QUERY_TO_XML", "INET_SERVER_ADDR",
}


def validate_sql(sql: str, max_rows: int | None = None, allowed_tables: set[str] | None = None,
                 max_sql_length: int | None = None, blocked_columns: set[str] | None = None) -> str:
    if not sql or not sql.strip():
        raise UnsafeSQLError("The provider returned empty SQL")
    if len(sql) > (max_sql_length or settings.MAX_SQL_LENGTH):
        raise UnsafeSQLError("Generated SQL exceeds the configured maximum length")
    if "/*" in sql or "*/" in sql or re.search(r"--[^\n\r]*", sql):
        raise UnsafeSQLError("SQL comments are not allowed")
    try:
        statements = [statement for statement in parse(sql, read="postgres") if statement]
    except ParseError as exc:
        raise UnsafeSQLError("Generated SQL could not be parsed") from exc
    if len(statements) != 1:
        raise UnsafeSQLError("Exactly one SQL statement is required")
    statement = statements[0]
    if not isinstance(statement, exp.Query):
        raise UnsafeSQLError("Only read-only SELECT queries are allowed")
    if any(statement.find(node_type) is not None for node_type in FORBIDDEN_NODES):
        raise UnsafeSQLError("Write and administrative SQL statements are not allowed")
    if statement.find(exp.Select) is None:
        raise UnsafeSQLError("Only SELECT queries and WITH ... SELECT queries are allowed")
    for func in statement.find_all(exp.Anonymous):
        if func.name.upper() in UNSAFE_FUNCTIONS:
            raise UnsafeSQLError("Stored procedures and unsafe functions are not allowed")
    for func in statement.find_all(exp.Func):
        if func.sql_name().upper() in UNSAFE_FUNCTIONS:
            raise UnsafeSQLError("Stored procedures and unsafe functions are not allowed")
    effective_blocked = settings.BLOCKED_COLUMNS if blocked_columns is None else blocked_columns
    if effective_blocked:
        blocked = {col.lower() for col in effective_blocked}
        for col in statement.find_all(exp.Column):
            if col.name.lower() in blocked:
                raise UnsafeSQLError(f"SQL references restricted column: {col.name}")
    if allowed_tables is not None:
        cte_names = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}
        referenced = set()
        for table in statement.find_all(exp.Table):
            if table.name.lower() in cte_names:
                continue
            qualified = f"{table.db}.{table.name}".lower() if table.db else table.name.lower()
            referenced.add(qualified)
        unknown = sorted(table for table in referenced if table not in allowed_tables)
        if unknown:
            raise UnsafeSQLError(f"SQL references tables outside the selected schema: {', '.join(unknown)}")

    limit = max_rows or settings.MAX_QUERY_ROWS
    existing = statement.args.get("limit")
    if existing is None:
        statement = statement.limit(limit)
    else:
        expression = existing.expression
        try:
            current = int(expression.this)
        except (AttributeError, TypeError, ValueError) as exc:
            raise UnsafeSQLError("LIMIT must be a positive integer literal") from exc
        if current < 1:
            raise UnsafeSQLError("LIMIT must be positive")
        if current > limit:
            statement = statement.limit(limit, copy=False)
    return statement.sql(dialect="postgres")
