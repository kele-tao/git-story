"""A Markdown narrative of a repository, for docs, pull requests and wikis.

It reads the same :class:`History` and the same analyses as the HTML page, so
the two can never disagree. The output is deterministic: same input, same bytes.
"""

from __future__ import annotations

from . import __version__
from .classify import classify
from .history import History
from .metrics import (
    bus_factor,
    cochange,
    findings,
    hotspots,
    monthly,
    size_distribution,
)
from .onboard import onboard

MONTH_LIMIT = 12
ROW_LIMIT = 10


def _cell(value: object) -> str:
    """Make a value safe inside one Markdown table cell."""
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _table(headers: list[str], rows: list[list[str]], right: tuple[int, ...] = ()) -> list[str]:
    """A GitHub-flavoured Markdown table; columns listed in *right* are right-aligned."""
    sep = ["---:" if index in right else "---" for index in range(len(headers))]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows)
    return lines


def render_markdown(history: History, title: str | None = None,
                    sources: dict[str, str] | None = None) -> str:
    """Render the narrative as Markdown."""
    heading = title or f"{history.name}: an engineering story"
    span = history.span
    span_text = f"{span[0].isoformat()} to {span[1].isoformat()}" if span else "no commits"
    authors = len(history.authors)
    out: list[str] = [
        f"# {heading}",
        "",
        f"**{history.name}** · {span_text} · {len(history.commits):,} commits · "
        f"{authors} author{'s' if authors != 1 else ''} · {len(history.tags)} tags",
        "",
        "## Findings",
        "",
    ]
    facts = findings(history)
    if facts:
        out.extend(
            f"- **{finding.severity}** {finding.headline} -- {finding.detail}"
            for finding in facts
        )
    else:
        out.append("- No findings: the history is small or evenly distributed.")
    out.append("")

    counts: dict[str, int] = {}
    for commit in history.commits:
        theme = classify(commit).theme
        counts[theme] = counts.get(theme, 0) + 1
    total = sum(counts.values()) or 1
    out.extend(["## Commit themes", ""])
    out.extend(
        _table(
            ["theme", "commits", "share"],
            [[theme, str(count), f"{count / total:.0%}"]
             for theme, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))],
            right=(1, 2),
        )
    )
    out.append("")

    out.extend(["## Bus factor by directory", "",
                "Fewest people who own 50% of a directory's commits.", ""])
    rows = bus_factor(history, top=ROW_LIMIT)
    if rows:
        out.extend(
            _table(
                ["directory", "commits", "authors", "bus factor", "top author", "share", "risk"],
                [[row.directory, str(row.commits), str(row.authors), str(row.bus_factor),
                  row.top_author, f"{row.top_share:.0%}", row.risk] for row in rows],
                right=(1, 2, 3, 5),
            )
        )
    else:
        out.append("No directories to analyse.")
    out.append("")

    spots = hotspots(history, sources=sources, top=ROW_LIMIT)
    out.extend(["## Hotspots", "",
                "Churn against a language-agnostic complexity proxy; "
                "`danger` is high on both.", ""])
    if spots:
        out.extend(
            _table(
                ["file", "commits", "authors", "churn", "lines", "complexity", "quadrant"],
                [[spot.path, str(spot.commits), str(spot.authors),
                  f"+{spot.insertions}/-{spot.deletions}", str(spot.lines),
                  str(spot.complexity), spot.quadrant] for spot in spots],
                right=(1, 2, 3, 4, 5),
            )
        )
    else:
        out.append("No file was changed often enough to rank.")
    out.append("")

    pairs = cochange(history, top=ROW_LIMIT, min_together=2)
    out.extend(["## Hidden coupling", "", "Files that keep landing in the same commit.", ""])
    if pairs:
        out.extend(
            _table(
                ["file", "changes with", "times", "confidence", "support", "lift"],
                [[pair.left, pair.right, str(pair.together), f"{pair.confidence:.0%}",
                  f"{pair.support:.1%}", f"{pair.lift:.2f}"] for pair in pairs],
                right=(2, 3, 4, 5),
            )
        )
    else:
        out.append("No repeated file pairs found.")
    out.append("")

    guide = onboard(history, sources=sources, top=ROW_LIMIT)
    out.extend(["## Read these first", "",
                "Ranked from reverse imports, churn and co-change centrality.", ""])
    if guide:
        out.extend(
            _table(
                ["#", "file", "imported by", "commits", "authors", "why"],
                [[str(entry.rank), entry.path, str(entry.importers), str(entry.commits),
                  str(entry.authors), ", ".join(entry.reasons) or "-"] for entry in guide],
                right=(0, 2, 3, 4),
            )
        )
    else:
        out.append("No source files found at HEAD.")
    out.append("")

    months = monthly(history)[-MONTH_LIMIT:]
    out.extend(["## Commits per month", ""])
    out.extend(
        _table(
            ["month", "commits", "authors", "insertions", "deletions"],
            [[month.month, str(month.commits), str(month.authors),
              str(month.insertions), str(month.deletions)] for month in months],
            right=(1, 2, 3, 4),
        )
    )
    out.append("")

    dist = " · ".join(f"{bucket.bucket}:{bucket.count}" for bucket in size_distribution(history))
    out.extend([f"Commit size: {dist} (lines changed per commit, XS < 10 ... XL >= 1000).", ""])
    out.extend([
        "---",
        "",
        f"Generated by git-story v{__version__} from `git log` of `{history.name}`; "
        "every number is recomputable with `git-story story --format md`.",
        "",
    ])
    return "\n".join(out)
