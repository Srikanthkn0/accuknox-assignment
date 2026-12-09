"""Tests for student averages and the bar chart."""

import logging
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from p1_scores.scores import DEFAULT_JSON, load_scores, save_chart, summarize

EXPECTED = {
    "Asha": 80.0,
    "Ben": 100.0,
    "Cara": 70.0,
    "Dev": 50.0,
    "Eva": 88.0,
    "Farah": 75.0,
    "Gio": 50.0,
    "Hana": 90.0,
    "Ivan": 69.0,
    "Jade": 84.0,
}


def test_averages_and_class_average_are_correct():
    summary = summarize(
        [
            {"name": "Asha", "scores": {"math": 80, "science": 90, "english": 70}},
            {"name": "Ben", "scores": {"math": 100, "science": 100, "english": 100}},
        ]
    )
    assert [(student.name, student.average) for student in summary.students] == [
        ("Asha", 80.0),
        ("Ben", 100.0),
    ]
    assert summary.class_average == 90.0
    assert summary.skipped == 0


def test_boundary_scores_of_zero_and_one_hundred_are_kept():
    summary = summarize(
        [{"name": "Dev", "scores": {"math": 0, "science": 50, "english": 100}}]
    )
    assert summary.students[0].average == 50.0
    assert summary.skipped == 0


def test_empty_or_invalid_rows_are_skipped(caplog):
    caplog.set_level(logging.WARNING)
    summary = summarize(
        [
            {"name": "Ok", "scores": {"math": 10, "science": 20, "english": 30}},
            {},
            {"name": "High", "scores": {"math": 101, "science": 1, "english": 1}},
            {"name": "Text", "scores": {"math": "eighty", "science": 1, "english": 1}},
            {"name": "Blank", "scores": {}},
            {"name": "Flag", "scores": {"math": True, "science": 1, "english": 1}},
        ]
    )
    assert [student.name for student in summary.students] == ["Ok"]
    assert summary.students[0].average == 20.0
    assert summary.skipped == 5
    assert "Skipping High: math is outside 0-100" in caplog.text
    assert "Skipping Text: math is not a number" in caplog.text
    assert "Skipping row 2: missing name" in caplog.text


def test_sample_file_matches_expected_averages():
    summary = summarize(load_scores(DEFAULT_JSON))
    assert {student.name: student.average for student in summary.students} == EXPECTED
    assert summary.class_average == pytest.approx(75.6)
    assert summary.skipped == 3


def test_chart_is_a_png(tmp_path):
    summary = summarize(load_scores(DEFAULT_JSON))
    output = tmp_path / "scores.png"
    save_chart(summary, output)
    assert output.read_bytes().startswith(b"\x89PNG")


def test_scores_file_with_bom_loads(tmp_path):
    path = tmp_path / "scores.json"
    body = b'[{"name": "Asha", "scores": {"math": 80, "science": 90, "english": 70}}]'
    path.write_bytes(b"\xef\xbb\xbf" + body)
    summary = summarize(load_scores(path))
    assert summary.students[0].name == "Asha"
    assert summary.students[0].average == 80
    assert summary.skipped == 0


def test_load_scores_from_localhost():
    directory = Path(DEFAULT_JSON).parent

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            return

    handler = partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        summary = summarize(load_scores(f"http://127.0.0.1:{port}/scores.json"))
    finally:
        server.shutdown()
        server.server_close()
    assert {student.name: student.average for student in summary.students} == EXPECTED
    assert summary.class_average == pytest.approx(75.6)
