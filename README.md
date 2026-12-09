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

## 1.2 Average scores and a bar chart

`p1_scores/scores.json` has 10 students plus three bad rows (a score above 100, an empty score object, and a non-numeric mark). Each valid score must be a number from 0 to 100. Bad rows are skipped with a warning. The class average is the mean of the student averages.

The same loader accepts a local file or a URL. To fetch it over localhost:

```bash
python -m http.server 8765 --directory p1_scores
python -m p1_scores.scores --source http://127.0.0.1:8765/scores.json
```

Or read the file directly:

```bash
python -m p1_scores.scores
```

The chart is written to `p1_scores/scores.png`. Bars are student averages. The dashed line is the class average.
