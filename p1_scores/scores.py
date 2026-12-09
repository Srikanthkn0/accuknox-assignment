"""Load student scores, average them, and save a bar chart."""

import argparse
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests

logger = logging.getLogger(__name__)

DEFAULT_JSON = Path(__file__).resolve().parent / "scores.json"
DEFAULT_PNG = Path(__file__).resolve().parent / "scores.png"


class ScoresLoadError(RuntimeError):
    """The scores file or URL could not be read."""


@dataclass(frozen=True)
class StudentAverage:
    name: str
    average: float


@dataclass(frozen=True)
class ScoreSummary:
    students: list[StudentAverage]
    class_average: float | None
    skipped: int


def load_scores(source: str | Path) -> list[Any]:
    text_source = str(source)
    if text_source.startswith(("http://", "https://")):
        try:
            response = requests.get(text_source, timeout=10)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            raise ScoresLoadError(f"Failed to fetch scores from {text_source}: {exc}") from exc
        except ValueError as exc:
            raise ScoresLoadError(
                f"Scores URL returned invalid JSON from {text_source}: {exc}"
            ) from exc
    else:
        try:
            payload = json.loads(Path(text_source).read_text(encoding="utf-8-sig"))
        except OSError as exc:
            raise ScoresLoadError(f"Failed to read scores from {text_source}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise ScoresLoadError(f"Scores file is invalid JSON ({text_source}): {exc}") from exc

    if isinstance(payload, dict):
        payload = payload.get("students")
    if not isinstance(payload, list):
        raise ScoresLoadError("Scores payload must be a list of students")
    return payload


def _parse_student(row: Any) -> tuple[StudentAverage | None, str | None]:
    if not isinstance(row, dict):
        return None, "row is not an object"
    name = str(row.get("name") or "").strip()
    if not name:
        return None, "missing name"
    scores = row.get("scores")
    if not isinstance(scores, dict) or not scores:
        return None, "no scores"
    numbers: list[float] = []
    for subject, value in scores.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, f"{subject} is not a number"
        if not 0 <= value <= 100:
            return None, f"{subject} is outside 0-100"
        numbers.append(float(value))
    return StudentAverage(name, sum(numbers) / len(numbers)), None


def summarize(rows: list[Any]) -> ScoreSummary:
    students: list[StudentAverage] = []
    skipped = 0
    for index, row in enumerate(rows, start=1):
        student, reason = _parse_student(row)
        if reason is not None:
            skipped += 1
            label = row.get("name") if isinstance(row, dict) else None
            who = str(label).strip() if label else f"row {index}"
            logger.warning("Skipping %s: %s", who, reason)
            continue
        assert student is not None
        students.append(student)
    class_average = (
        sum(student.average for student in students) / len(students) if students else None
    )
    return ScoreSummary(students, class_average, skipped)


def save_chart(summary: ScoreSummary, output: str | Path) -> None:
    if summary.class_average is None:
        raise ScoresLoadError("No valid student scores to chart")
    names = [student.name for student in summary.students]
    values = [student.average for student in summary.students]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(names, values, color="#2f6f9f")
    ax.axhline(
        summary.class_average,
        color="#b03a2e",
        linestyle="--",
        linewidth=1.5,
        label=f"Class average ({summary.class_average:.1f})",
    )
    ax.set_xlabel("Student")
    ax.set_ylabel("Average score")
    ax.set_title("Student average test scores")
    ax.set_ylim(0, 100)
    ax.legend()
    fig.tight_layout()
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destination, dpi=120)
    plt.close(fig)


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Average student scores and save a bar chart")
    parser.add_argument(
        "--source",
        default=str(DEFAULT_JSON),
        help="Path to scores.json, or an http(s) URL such as http://127.0.0.1:8765/scores.json",
    )
    parser.add_argument("--output", default=str(DEFAULT_PNG))
    args = parser.parse_args()
    try:
        summary = summarize(load_scores(args.source))
    except ScoresLoadError as exc:
        raise SystemExit(f"Error: {exc}") from exc
    for student in summary.students:
        print(f"{student.name}: {student.average:.2f}")
    if summary.class_average is None:
        raise SystemExit("No valid student scores to chart")
    print(f"class average: {summary.class_average:.2f}")
    print(f"skipped {summary.skipped} row(s)")
    save_chart(summary, args.output)
    print(f"saved chart to {args.output}")


if __name__ == "__main__":
    main()
