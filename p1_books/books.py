"""Fetch Open Library search results and store them in SQLite."""

import argparse
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

DEFAULT_URL = "https://openlibrary.org/search.json?q=python&limit=20"
DEFAULT_DB = Path(__file__).resolve().parent / "books.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY,
    work_key TEXT UNIQUE,
    title TEXT NOT NULL,
    author TEXT,
    year INTEGER
)
"""

# work_key is UNIQUE, so a second run updates the same row instead of inserting another.
UPSERT = """
INSERT INTO books (work_key, title, author, year)
VALUES (?, ?, ?, ?)
ON CONFLICT(work_key) DO UPDATE SET
    title = excluded.title,
    author = excluded.author,
    year = excluded.year
"""


class BooksFetchError(RuntimeError):
    """The books API could not be reached or did not return JSON."""


@dataclass(frozen=True)
class Book:
    work_key: str
    title: str
    author: str
    year: int | None


def fetch_payload(url: str = DEFAULT_URL, timeout: float = 10) -> dict[str, Any]:
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise BooksFetchError(f"Failed to fetch books from {url}: {exc}") from exc
    except ValueError as exc:
        raise BooksFetchError(f"Books API returned invalid JSON from {url}: {exc}") from exc
    if not isinstance(payload, dict):
        raise BooksFetchError(f"Books API returned an unexpected payload from {url}")
    return payload


def _author(doc: dict[str, Any]) -> str:
    names = doc.get("author_name")
    if isinstance(names, list):
        for name in names:
            text = str(name).strip()
            if text:
                return text
    return "Unknown"


def _year(value: Any) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_docs(payload: dict[str, Any]) -> list[Book]:
    books: list[Book] = []
    for doc in payload.get("docs") or []:
        if not isinstance(doc, dict):
            continue
        work_key = str(doc.get("key") or "").strip()
        title = str(doc.get("title") or "").strip()
        if not work_key or not title:
            continue
        books.append(Book(work_key, title, _author(doc), _year(doc.get("first_publish_year"))))
    return books


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(SCHEMA)
    conn.commit()


def upsert_books(conn: sqlite3.Connection, books: list[Book]) -> None:
    conn.executemany(
        UPSERT,
        [(book.work_key, book.title, book.author, book.year) for book in books],
    )
    conn.commit()


def list_books(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT id, work_key, title, author, year FROM books ORDER BY id"
        )
    )


def format_table(rows: list[sqlite3.Row]) -> str:
    headers = ("id", "work_key", "title", "author", "year")
    records = [
        (
            str(row["id"]),
            str(row["work_key"]),
            str(row["title"]),
            str(row["author"] or ""),
            "" if row["year"] is None else str(row["year"]),
        )
        for row in rows
    ]
    widths = [len(header) for header in headers]
    for record in records:
        for index, cell in enumerate(record):
            widths[index] = max(widths[index], len(cell))

    def line(cells: tuple[str, ...] | list[str]) -> str:
        return " | ".join(cell.ljust(widths[index]) for index, cell in enumerate(cells))

    divider = "-+-".join("-" * width for width in widths)
    return "\n".join([line(headers), divider, *(line(record) for record in records)])


def sync_books(db_path: str | Path, url: str = DEFAULT_URL) -> list[sqlite3.Row]:
    books = parse_docs(fetch_payload(url))
    conn = connect(db_path)
    try:
        init_db(conn)
        upsert_books(conn, books)
        return list_books(conn)
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Open Library books into SQLite")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--db", default=str(DEFAULT_DB))
    args = parser.parse_args()
    try:
        rows = sync_books(args.db, args.url)
    except BooksFetchError as exc:
        raise SystemExit(f"Error: {exc}") from exc
    print(format_table(rows))
    print(f"\n{len(rows)} book(s) stored in {args.db}")


if __name__ == "__main__":
    main()
