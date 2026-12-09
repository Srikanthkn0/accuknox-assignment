"""Tests for the CSV user import."""

import sqlite3
from pathlib import Path

import pytest

from p1_csv.import_users import DEFAULT_CSV, SCHEMA, import_csv

SAMPLE_SUMMARY = (
    "inserted 8, skipped 3 "
    "(duplicate email: 1, formula injection: 1, missing name: 1)"
)


def _write_csv(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def test_sample_file_inserts_valid_rows_and_skips_bad_ones(tmp_path):
    db_path = tmp_path / "users.db"
    result = import_csv(DEFAULT_CSV, db_path)

    assert result.summary() == SAMPLE_SUMMARY
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT name, email, age FROM users ORDER BY name"
        ).fetchall()
    finally:
        conn.close()

    assert len(rows) == 8
    assert ("Grace Hopper", "grace@example.com", 85) in rows
    emails = {row[1] for row in rows}
    assert "ada@example.com" in emails
    assert "ADA@example.com" not in emails
    assert "phish@example.com" not in emails
    assert "missing@example.com" not in emails
    blob = db_path.read_bytes()
    assert b"HYPERLINK" not in blob
    assert b"evil.example" not in blob


def test_email_unique_ignores_case(tmp_path):
    db_path = tmp_path / "users.db"
    import_csv(DEFAULT_CSV, db_path)
    conn = sqlite3.connect(db_path)
    try:
        create_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'"
        ).fetchone()[0]
        assert "COLLATE NOCASE" in create_sql
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO users (name, email, age) VALUES (?, ?, ?)",
                ("Someone Else", "Ada@Example.com", 40),
            )
    finally:
        conn.close()
    assert "COLLATE NOCASE" in SCHEMA


def test_importing_twice_does_not_insert_again(tmp_path):
    db_path = tmp_path / "users.db"
    first = import_csv(DEFAULT_CSV, db_path)
    second = import_csv(DEFAULT_CSV, db_path)
    assert first.inserted == 8
    assert second.summary() == (
        "inserted 0, skipped 11 "
        "(duplicate email: 9, formula injection: 1, missing name: 1)"
    )
    conn = sqlite3.connect(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()
    assert count == 8


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@"])
def test_formula_prefixes_are_skipped(tmp_path, prefix):
    csv_path = _write_csv(
        tmp_path / "users.csv",
        f"name,email,age\n{prefix}cmd,person@example.com,30\n",
    )
    result = import_csv(csv_path, tmp_path / "users.db")
    assert result.summary() == "inserted 0, skipped 1 (formula injection: 1)"
    assert result.skipped[0].detail == "formula injection in name"


def test_formula_check_runs_after_stripping_spaces(tmp_path):
    csv_path = _write_csv(
        tmp_path / "users.csv",
        'name,email,age\n" =HYPERLINK()",person@example.com,30\n',
    )
    result = import_csv(csv_path, tmp_path / "users.db")
    assert result.summary() == "inserted 0, skipped 1 (formula injection: 1)"


def test_inserts_share_one_transaction(tmp_path, monkeypatch):
    csv_path = _write_csv(
        tmp_path / "users.csv",
        "name,email,age\nAda,ada@example.com,36\nGrace,grace@example.com,85\n",
    )
    real_connect = sqlite3.connect
    inserts = {"count": 0}
    statements: list[str] = []

    class ConnectionProxy:
        def __init__(self, conn: sqlite3.Connection) -> None:
            object.__setattr__(self, "_conn", conn)

        def execute(self, sql, parameters=()):
            command = sql.lstrip().split(None, 1)[0].upper()
            statements.append(command)
            if command == "INSERT":
                inserts["count"] += 1
                if inserts["count"] == 2:
                    raise RuntimeError("disk full")
            return self._conn.execute(sql, parameters)

        def close(self) -> None:
            self._conn.close()

        def __getattr__(self, name):
            return getattr(self._conn, name)

        def __setattr__(self, name, value) -> None:
            setattr(self._conn, name, value)

    def connect(path, *args, **kwargs):
        return ConnectionProxy(real_connect(path, *args, **kwargs))

    monkeypatch.setattr("p1_csv.import_users.sqlite3.connect", connect)
    with pytest.raises(RuntimeError, match="disk full"):
        import_csv(csv_path, tmp_path / "users.db")

    assert "BEGIN" in statements
    assert "ROLLBACK" in statements
    assert "COMMIT" not in statements
    conn = sqlite3.connect(tmp_path / "users.db")
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()
    assert count == 0
