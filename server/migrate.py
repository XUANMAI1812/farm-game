"""Chạy các file migrations/*.sql chưa chạy, theo thứ tự tên file.
Mỗi file chạy trong một transaction: lỗi giữa chừng thì không có gì thay đổi."""
from pathlib import Path

import psycopg

import config


def migrate(url):
    folder = Path(__file__).parent / "migrations"
    with psycopg.connect(url, autocommit=True) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                           name TEXT PRIMARY KEY,
                           applied_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
        done = {row[0] for row in con.execute("SELECT name FROM schema_migrations")}
        for f in sorted(folder.glob("*.sql")):
            if f.name in done:
                continue
            with con.transaction():
                con.execute(f.read_text(encoding="utf-8"))
                con.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
            print(f"migrated {f.name}")


if __name__ == "__main__":
    migrate(config.DATABASE_URL)
