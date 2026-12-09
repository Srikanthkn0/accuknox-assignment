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
