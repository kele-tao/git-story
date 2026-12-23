"""The Markdown narrative: sections, tables, escaping and determinism."""

from __future__ import annotations

from gitstory.markdown import _cell, render_markdown


def test_markdown_has_the_expected_sections(small_history):
    text = render_markdown(small_history)
    for heading in (
        "## Findings",
        "## Commit themes",
        "## Bus factor by directory",
        "## Hotspots",
        "## Hidden coupling",
        "## Read these first",
        "## Commits per month",
    ):
        assert heading in text


def test_markdown_starts_with_the_requested_title(small_history):
    text = render_markdown(small_history, title="Sample story")
    assert text.startswith("# Sample story\n")


def test_markdown_tables_are_well_formed(small_history):
    text = render_markdown(small_history)
    table_lines = [line for line in text.splitlines() if line.startswith("|")]
    assert len(table_lines) > 10
    for line in table_lines:
        assert line.endswith("|")
        assert line.count("|") >= 3


def test_markdown_is_deterministic(small_history):
    assert render_markdown(small_history) == render_markdown(small_history)


def test_markdown_reports_real_numbers(small_history):
    text = render_markdown(small_history)
    assert f"{len(small_history.commits):,} commits" in text
    assert "Ada" in text
    assert "## Findings" in text


def test_cells_escape_pipes_and_newlines():
    assert _cell("a|b\nc") == "a\\|b c"
