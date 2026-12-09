"""Read a user CSV and insert the valid rows into SQLite."""

import argparse
import csv
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CSV = Path(__file__).resolve().parent / "users.csv"
DEFAULT_DB = Path(__file__).resolve().parent / "users.db"

# A spreadsheet treats a cell that starts with one of these as a formula.
FORMULA_PREFIXES = ("=", "+", "-", "@")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    age INTEGER
)
"""

INSERT = "INSERT INTO users (name, email, age) VALUES (?, ?, ?)"


@dataclass(frozen=True)
class User:
    line: int
    name: str
    email: str
    age: int


@dataclass(frozen=True)
class Skip:
    line: int
    reason: str
    detail: str


@dataclass(frozen=True)
class ImportResult:
    inserted: int
    skipped: list[Skip]

    def summary(self) -> str:
        counts = Counter(item.reason for item in self.skipped)
        if counts:
            details = ", ".join(f"{reason}: {counts[reason]}" for reason in sorted(counts))
        else:
            details = "none"
        return f"inserted {self.inserted}, skipped {len(self.skipped)} ({details})"


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    # Autocommit, so BEGIN/COMMIT below is the only transaction.
    conn.isolation_level = None
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(SCHEMA)


class ImportUsersError(Exception):
    """The CSV file could not be read or imported."""


def _clean_row(line_no: int, raw: dict) -> dict[str, str]:
    # DictReader puts leftover fields in a list under the None key.
    if any(isinstance(value, list) for value in raw.values()):
        raise ImportUsersError(
            f"Row {line_no} has an extra column. The file should have name, email, and age only."
        )
    return {
        (key or "").strip(): (value or "").strip()
        for key, value in raw.items()
    }


def read_rows(csv_path: str | Path):
    # utf-8-sig drops an Excel byte-order mark so the first header stays "name".
    try:
        handle = open(csv_path, newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise ImportUsersError(f"Could not read the CSV file {csv_path}: {exc}") from exc
    with handle:
        reader = csv.DictReader(handle)
        try:
            for line_no, raw in enumerate(reader, start=2):
                yield line_no, _clean_row(line_no, raw)
        except UnicodeDecodeError as exc:
            raise ImportUsersError(f"The CSV file is not valid UTF-8: {csv_path}") from exc
        except csv.Error as exc:
            raise ImportUsersError(f"Could not read the CSV file {csv_path}: {exc}") from exc


def _formula_field(row: dict[str, str]) -> str | None:
    for field, value in row.items():
        if value.startswith(FORMULA_PREFIXES):
            return field or "value"
    return None


def _valid_email(email: str) -> bool:
    if email.count("@") != 1:
        return False
    local, domain = email.split("@")
    if not local or not domain or "." not in domain:
        return False
    return not domain.startswith(".") and not domain.endswith(".")


def validate(line_no: int, row: dict[str, str]) -> tuple[User | None, Skip | None]:
    bad_field = _formula_field(row)
    if bad_field is not None:
        return None, Skip(line_no, "formula injection", f"formula injection in {bad_field}")

    name = row.get("name", "")
    email = row.get("email", "")
    age_text = row.get("age", "")
    if not name:
        return None, Skip(line_no, "missing name", "missing name")
    if not _valid_email(email):
        return None, Skip(line_no, "invalid email", "invalid email")
    # isdecimal() rejects superscripts such as "²", which isdigit() would accept.
    if not age_text.isdecimal():
        return None, Skip(line_no, "invalid age", "invalid age")
    age = int(age_text)
    if age > 120:
        return None, Skip(line_no, "invalid age", "invalid age")
    return User(line_no, name, email, age), None


def import_csv(csv_path: str | Path, db_path: str | Path) -> ImportResult:
    pending: list[User] = []
    skipped: list[Skip] = []
    for line_no, row in read_rows(csv_path):
        user, skip = validate(line_no, row)
        if skip is not None:
            skipped.append(skip)
            continue
        assert user is not None
        pending.append(user)

    conn = connect(db_path)
    inserted = 0
    try:
        init_db(conn)
        conn.execute("BEGIN")
        try:
            for user in pending:
                try:
                    conn.execute(INSERT, (user.name, user.email, user.age))
                    inserted += 1
                except sqlite3.IntegrityError:
                    skipped.append(Skip(user.line, "duplicate email", "duplicate email"))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()

    skipped.sort(key=lambda item: item.line)
    return ImportResult(inserted, skipped)


def format_report(result: ImportResult) -> str:
    lines = [f"row {item.line}: {item.detail}" for item in result.skipped]
    lines.append(result.summary())
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Import users from a CSV file into SQLite")
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--db", default=str(DEFAULT_DB))
    args = parser.parse_args()
    try:
        result = import_csv(args.csv, args.db)
    except ImportUsersError as exc:
        raise SystemExit(f"Error: {exc}") from exc
    print(format_report(result))


if __name__ == "__main__":
    main()
