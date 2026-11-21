from sqlalchemy import inspect, text

from app.database import engine


def main() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    tables = inspect(engine).get_table_names()
    expected = {"users", "posts"}
    missing = expected.difference(tables)
    if missing:
        raise RuntimeError(f"Missing database tables: {', '.join(sorted(missing))}")
    print(f"PostgreSQL connection verified; tables present: {', '.join(sorted(expected))}")


if __name__ == "__main__":
    main()
