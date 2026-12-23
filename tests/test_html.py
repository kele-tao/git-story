"""The generated HTML page: structure, self-containment, theme and controls."""

from __future__ import annotations

import re

import pytest

from gitstory.html import StoryOptions, _initials, render_story


def render(small_history, **kwargs):
    return render_story(small_history, StoryOptions(**kwargs))


def test_page_is_self_contained(small_history):
    page = render(small_history)
    assert page.startswith("<!doctype html>")
    assert "http://" not in page
    assert "https://" not in page
    assert "<link" not in page
    assert "@import" not in page
    assert "<style>" in page
    assert "<script>" in page


def test_every_nav_anchor_points_at_a_section(small_history):
    page = render(small_history)
    for anchor in ("findings", "activity", "ownership", "risk", "reading", "timeline"):
        assert f'<section id="{anchor}">' in page
        assert f'href="#{anchor}"' in page


def test_auto_theme_leaves_the_choice_to_the_browser(small_history):
    head = render(small_history).split("<style>")[0]
    assert "data-theme" not in head


def test_explicit_theme_is_written_on_the_root_element(small_history):
    assert '<html lang="en" data-theme="light">' in render(small_history, theme="light")
    assert '<html lang="en" data-theme="dark">' in render(small_history, theme="dark")


def test_unknown_theme_is_rejected(small_history):
    with pytest.raises(ValueError):
        render(small_history, theme="solarized")


def test_timeline_toolbar_has_search_and_filters(small_history):
    page = render(small_history)
    assert 'id="timeline-search"' in page
    assert 'data-filter="all"' in page
    assert 'aria-pressed="true"' in page
    assert 'id="timeline-status"' in page


def test_timeline_rows_carry_a_theme_attribute(small_history):
    page = render(small_history)
    themes = re.findall(r'class="ev[^"]*" data-theme="([a-z]+)"', page)
    assert themes
    assert set(themes) <= {
        "feature", "fix", "refactor", "docs", "test", "build", "release", "chore", "other"
    }


def test_page_shows_tags_and_contributors(small_history):
    page = render(small_history)
    assert "v0.1.0" in page
    for author in ("Ada", "Grace", "Lin"):
        assert author in page


def test_title_is_escaped(small_history):
    page = render_story(small_history, StoryOptions(title="<script>alert(1)</script>"))
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_rendering_is_deterministic(small_history):
    assert render(small_history, title="t") == render(small_history, title="t")


def test_custom_title_and_since_note(small_history):
    page = render(small_history, title="My story", since="1y")
    assert "My story" in page
    assert "since 1y" in page


def test_max_months_still_renders_a_timeline(small_history):
    page = render(small_history, max_months=1)
    assert 'class="month"' in page
    assert 'id="timeline-list"' in page


def test_initials_for_one_and_two_word_names():
    assert _initials("Ada") == "AD"
    assert _initials("Sofia Rossi") == "SR"
    assert _initials("") == "?"
