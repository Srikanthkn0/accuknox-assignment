# AccuKnox assignment

Three short programs: load books from the Open Library API into SQLite, average student test scores and chart them, and import a user CSV into SQLite.

Python 3.10+.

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

`p1_books/books.py` calls `https://openlibrary.org/search.json?q=python&limit=20` with `timeout=10` and `raise_for_status()`. Each `docs` item stores `key`, `title`, the first `author_name` (or `Unknown`), and `first_publish_year` (or NULL). `work_key` is unique, and the insert uses `ON CONFLICT(work_key) DO UPDATE`, so a second run updates the existing rows.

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

## 1.3 CSV into SQLite

`p1_csv/users.csv` has name, email, and age. Three rows are bad on purpose: the same email in a different case, a missing name, and a name that starts with `=HYPERLINK(...)`. `email` is `TEXT NOT NULL UNIQUE COLLATE NOCASE`, so the case variant is rejected by SQLite. Fields are stripped, checked, and inserted in one transaction.

```bash
python -m p1_csv.import_users
```

The script prints a line such as `inserted 8, skipped 3 (duplicate email: 1, formula injection: 1, missing name: 1)`.

Values that start with `=`, `+`, `-`, or `@` are rejected because spreadsheet programs treat those leading characters as formulas when the CSV is opened, which can leak data or run commands (CSV formula injection).

## 1.4 Most complex Python code

[Guardrail Gateway](https://github.com/Srikanthkn0/guardrail-gateway)

The hard part is running 1,667 phrase and regex rules plus an ML injection classifier on the way in, routing the prompt to a provider, and redacting the reply when an output rule blocks it, without letting allow, warn, and block decisions drift apart.

## 1.5 Most complex database code

[database.py](https://github.com/Srikanthkn0/llm-eval-pipeline/blob/main/backend/app/database.py)

The hard part is one data layer for both SQLite and Postgres: different schemas and placeholders, small additive migrations for `trace_id` and `phase`, and shared helpers that still return plain dicts from either driver.
