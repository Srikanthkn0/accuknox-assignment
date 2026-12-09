"""Tests for the Open Library books loader."""

import sqlite3
from unittest.mock import Mock, patch

import pytest
import requests

from p1_books.books import (
    BooksFetchError,
    connect,
    fetch_payload,
    format_table,
    list_books,
    parse_docs,
    sync_books,
)

SAMPLE_URL = "https://openlibrary.org/search.json?q=python&limit=20"


def _payload(*docs: dict) -> dict:
    return {"docs": list(docs)}


def test_missing_author_falls_back_to_unknown():
    books = parse_docs(
        _payload(
            {"key": "/works/OL1W", "title": "No Author", "first_publish_year": 1999},
            {"key": "/works/OL2W", "title": "Empty List", "author_name": [], "first_publish_year": 2001},
            {"key": "/works/OL3W", "title": "Blank Name", "author_name": ["  "], "first_publish_year": 2002},
        )
    )
    assert [book.author for book in books] == ["Unknown", "Unknown", "Unknown"]


def test_empty_year_is_stored_as_null(tmp_path):
    books = parse_docs(
        _payload(
            {"key": "/works/OL3W", "title": "Undated", "author_name": ["Ada"], "first_publish_year": None},
            {"key": "/works/OL4W", "title": "Blank Year", "author_name": ["Ada"]},
            {"key": "/works/OL5W", "title": "Empty String", "author_name": ["Ada"], "first_publish_year": ""},
        )
    )
    assert [book.year for book in books] == [None, None, None]

    db_path = tmp_path / "books.db"
    with patch("p1_books.books.fetch_payload", return_value=_payload(
        {"key": "/works/OL3W", "title": "Undated", "author_name": ["Ada"], "first_publish_year": None},
    )):
        rows = sync_books(db_path, SAMPLE_URL)
    assert rows[0]["year"] is None
    assert rows[0]["author"] == "Ada"


def test_running_twice_does_not_add_rows(tmp_path):
    db_path = tmp_path / "books.db"
    first = _payload(
        {"key": "/works/OL1W", "title": "Old Title", "author_name": ["Ann"], "first_publish_year": 1990},
        {"key": "/works/OL2W", "title": "Other", "author_name": ["Bob"], "first_publish_year": 2001},
    )
    second = _payload(
        {"key": "/works/OL1W", "title": "New Title", "author_name": ["Ann"], "first_publish_year": 1991},
        {"key": "/works/OL2W", "title": "Other", "author_name": ["Bob"], "first_publish_year": 2001},
    )
    with patch("p1_books.books.fetch_payload", side_effect=[first, second]):
        sync_books(db_path, SAMPLE_URL)
        rows = sync_books(db_path, SAMPLE_URL)

    assert len(rows) == 2
    updated = rows[0]
    assert updated["id"] == 1
    assert updated["title"] == "New Title"
    assert updated["year"] == 1991

    conn = connect(db_path)
    try:
        assert len(list_books(conn)) == 2
    finally:
        conn.close()


def test_network_failure_has_a_clear_message():
    with patch("p1_books.books.requests.get", side_effect=requests.ConnectionError("connection refused")):
        with pytest.raises(BooksFetchError, match="Failed to fetch books from") as caught:
            fetch_payload(SAMPLE_URL)
    message = str(caught.value)
    assert SAMPLE_URL in message
    assert "connection refused" in message


def test_http_error_calls_raise_for_status_and_uses_timeout():
    response = Mock()
    response.raise_for_status.side_effect = requests.HTTPError("500 Server Error: Internal Server Error")
    with patch("p1_books.books.requests.get", return_value=response) as get:
        with pytest.raises(BooksFetchError, match="Failed to fetch books from"):
            fetch_payload(SAMPLE_URL, timeout=10)
    get.assert_called_once_with(SAMPLE_URL, timeout=10)
    response.raise_for_status.assert_called_once()


def test_format_table_lines_up_columns():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE books (
            id INTEGER PRIMARY KEY,
            work_key TEXT,
            title TEXT,
            author TEXT,
            year INTEGER
        )
        """
    )
    conn.execute(
        "INSERT INTO books (work_key, title, author, year) VALUES (?, ?, ?, ?)",
        ("/works/OL1W", "Python", "Unknown", None),
    )
    row = conn.execute("SELECT id, work_key, title, author, year FROM books").fetchone()
    table = format_table([row])
    lines = table.splitlines()
    assert lines[0] == "id | work_key    | title  | author  | year"
    assert "1  | /works/OL1W | Python | Unknown |     " in lines[2]
    conn.close()
