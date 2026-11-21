"""Compatibility checks for Misoal's additive startup schema upgrades."""
import unittest

from sqlalchemy import create_engine, inspect, text

class MisoalMigrationTests(unittest.TestCase):
    def test_auth_and_privacy_columns_upgrade_is_idempotent_and_preserves_existing_users(self):
        from app.database.migrations import ensure_auth_schema

        engine = create_engine("sqlite+pysqlite:///:memory:")
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, name VARCHAR(120) NOT NULL)"))
                connection.execute(text("INSERT INTO users (id, name) VALUES ('legacy-user', 'Seed User')"))

            ensure_auth_schema(engine)
            ensure_auth_schema(engine)

            columns = {column["name"] for column in inspect(engine).get_columns("users")}
            self.assertIn("password_hash", columns)
            is_private_column = next(column for column in inspect(engine).get_columns("users") if column["name"] == "is_private")
            self.assertFalse(is_private_column["nullable"])
            with engine.connect() as connection:
                user = connection.execute(text("SELECT name, password_hash, is_private FROM users WHERE id='legacy-user'")).one()
            self.assertEqual(user.name, "Seed User")
            self.assertIsNone(user.password_hash)
            self.assertFalse(user.is_private)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
