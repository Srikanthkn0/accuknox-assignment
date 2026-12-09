# AccuKnox assignment

Three short programs: load books from the Open Library API into SQLite, average student test scores and chart them, and import a user CSV into SQLite.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Run the commands below from the repository root.

## Layout

| Path | What it does |
| --- | --- |
| `p1_books/` | Fetch books and store them in SQLite |
| `p1_scores/` | Average scores and draw a bar chart |
| `p1_csv/` | Import users from a CSV file |
| `tests/` | pytest suite |

The virtual environment lives in `.venv` and is not committed.

## 1.1 Books API into SQLite

`p1_books/books.py` calls `https://openlibrary.org/search.json?q=python&limit=20` with `timeout=10` and `raise_for_status()`. Each `docs` item stores `key`, `title`, the first `author_name` (or `Unknown`), and `first_publish_year` (or NULL). `work_key` is unique, and the insert uses `ON CONFLICT(work_key) DO UPDATE`, so a second run updates rows instead of duplicating them.

```bash
python -m p1_books.books
```

The database file is `p1_books/books.db` (gitignored). The script prints the stored rows as a table.
