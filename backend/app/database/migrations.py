from sqlalchemy import Boolean, false, inspect, text
from sqlalchemy.engine import Engine


def ensure_auth_schema(engine: Engine) -> None:
    """Add authentication/privacy columns to databases created by earlier chunks.

    New installations receive it through SQLAlchemy metadata. Existing databases
    retain their seed users, get a nullable password hash, and default to public
    visibility. Existing rows receive ``is_private = false`` from the column's
    server default. Dialect-specific type/default compilation supports SQLite
    and PostgreSQL.
    """
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("users")}
    missing_password_hash = "password_hash" not in columns
    missing_is_private = "is_private" not in columns
    if missing_password_hash or missing_is_private:
        boolean_type = Boolean().compile(dialect=engine.dialect)
        false_default = false().compile(dialect=engine.dialect)
        with engine.begin() as connection:
            if missing_password_hash:
                connection.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"))
            if missing_is_private:
                connection.execute(text(
                    f"ALTER TABLE users ADD COLUMN is_private {boolean_type} NOT NULL DEFAULT {false_default}"
                ))
