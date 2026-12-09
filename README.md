# accuknox-assignment

Python 3.10+. From the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

`.venv` is local. Database files are gitignored.

## 1.1 Books

Fetches 20 Python books from Open Library and stores them in `p1_books/books.db`.

```bash
python -m p1_books.books
```

This needs the network. It prints the table at the end. Running it a second time does not add rows: `work_key` is unique and the insert does `ON CONFLICT(work_key) DO UPDATE`. If `author_name` is missing, the author is stored as Unknown. If `first_publish_year` is empty, the year is NULL.

`--url` and `--db` change the defaults.

## 1.2 Scores

`p1_scores/scores.json` has 10 students plus a few bad rows. A mark has to be a number from 0 to 100. Bad rows are skipped and a warning is logged. The class average is the average of those student averages, drawn as a dashed line.

From the file:

```bash
python -m p1_scores.scores
```

Same file over localhost:

```bash
python -m http.server 8765 --directory p1_scores
python -m p1_scores.scores --source http://127.0.0.1:8765/scores.json
```

The chart is saved to `p1_scores/scores.png`.

## 1.3 CSV

`p1_csv/users.csv` has name, email, and age. Three rows are bad on purpose: `ADA@example.com` (same address, different case), a missing name, and a name that starts with `=HYPERLINK(...)`.

```bash
python -m p1_csv.import_users
```

The last line looks like this:

```text
inserted 8, skipped 3 (duplicate email: 1, formula injection: 1, missing name: 1)
```

`email` is `UNIQUE COLLATE NOCASE`, so the second Ada does not get another row. The inserts that pass the checks go in one transaction.

Cells that start with `=`, `+`, `-`, or `@` are skipped. Spreadsheets treat those as formulas when the file is opened, and a formula can leak data or call a URL.

## 1.4 Most complex Python code

https://github.com/Srikanthkn0/guardrail-gateway

Input rules plus an ML injection check run before the model is called. The reply is checked again, and blocked output is redacted. The awkward part is keeping allow, warn, and block consistent across both scans. There are about 1,667 rules.

## 1.5 Most complex database code

https://github.com/Srikanthkn0/llm-eval-pipeline/blob/main/backend/app/database.py

One set of helpers talks to both SQLite and Postgres. The placeholders are different (`?` and `%s`), and `trace_id` and `phase` are added later onto a database that already has data.

## Assumptions

- The commands above are run from the repo root, so `python -m ...` can see the packages.
- Python 3.10 or newer. Matplotlib 3.11 does not install on 3.10, so `requirements.txt` gives 3.10 the 3.10.9 release.
- The live books fetch needs the internet. The tests mock the request.
- Only the first author is stored.
- 0 and 100 are valid scores. A mark outside that range, or one that is not a number, drops the whole student.
- Class average means the mean of the student averages, not the mean of every single mark.
- The CSV headers are `name`, `email`, `age`. An extra column stops the import. A UTF-8 BOM from Excel is ok.
- Age is a whole number from 0 to 120. Something like `²` is skipped.
- Duplicate emails are caught by SQLite. Case does not matter.
- A value that looks like a spreadsheet formula is not written to the database.
