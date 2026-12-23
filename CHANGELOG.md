# Changelog

All notable changes to this project are documented here.

## 1.1.0 -- 2026-12-23

A visual and interaction pass over the story page, plus a Markdown export.

### Added

* The HTML story page is interactive while staying one self-contained file:
  dark/light theme toggle, search and theme filter over the timeline,
  per-month expand buttons, and a sticky table of contents that highlights the
  current section. The page still renders completely without the inline script
  and makes zero network requests.
* New page sections and chart furniture: top contributors, release tags,
  legends for the theme and quadrant charts, axis labels, and a caption naming
  the danger-quadrant files.
* `story --format md` -- a GitHub-flavoured Markdown narrative (findings,
  theme mix, bus factor, hotspots, coupling, reading list, monthly table) for
  pasting into docs or a pull request.
* `story --theme auto|dark|light` pins the colour scheme of the HTML page.
* Terminals with `NO_COLOR` set get plain output.
* `benchmarks/make_demo_repo.py --anchor YYYY-MM-DD`; the default anchor is now
  a fixed date, so regenerating the demo repository reproduces the same history
  byte for byte on any machine, on any day.

### Changed

* The summary and bus-factor tables colour the theme bars and the risk column;
  ANSI escape codes no longer widen the column they sit in.
* Review-less merges are counted with the four documented reviewer trailers
  (`Reviewed-by`, `Approved-by`, `Co-authored-by`, `Signed-off-by`) instead of
  `Reviewed-by` alone, and the finding wording now matches `docs/method.md`.
* The timeline embeds up to 30 commits per month for histories under 500
  commits (so a month can be expanded in place) and 8 per month above that,
  which keeps large pages small.

## 1.0.0 -- 2026-11-23

The first public release. Everything below is implemented, tested and covered
by the deterministic demo repository in `examples/demo_repo`.

### Added

* History mining through the real `git` binary: commits, authors, per-file
  inserted/deleted lines after rename detection, merge graph and tags.
* `chronicle` -- a month-by-month narrative with commits auto-classified into
  feature / fix / refactor / docs / test / build / release / chore themes.
* `story --format html` -- a self-contained page with inline SVG charts,
  findings, bus factor, hotspots, coupling and a full timeline.
* `bus-factor` -- per-directory knowledge concentration with a risk label.
* `hotspots` -- churn x complexity quadrants using a language-agnostic proxy.
* `coupling` -- co-change pairs ranked by confidence, support and lift.
* `onboard` -- the ten files a newcomer should read first, ranked from reverse
  imports (real `ast` parse), churn and co-change centrality.
* `refactor` -- refactor vs feature share per month.
* `--json` on every command, `--fail-on` quality gates and documented exit
  codes (0 ok, 1 gate failed, 2 usage error).
* `benchmarks/make_demo_repo.py` -- regenerates the 130+ commit demo repo.
* `benchmarks/run.py` -- generates `docs/benchmark.md` from real timings.
