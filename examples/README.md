# examples/

## demo_repo

A real git repository with 130+ commits, six authors, four tags, a merge
workflow, a dedicated refactor month and one obvious hotspot file.

It is **generated**, not copied or vendored, so anyone can reproduce every
number in the README:

```bash
python benchmarks/make_demo_repo.py
python -m gitstory summary examples/demo_repo
```

The directory is listed in `.gitignore` on purpose: a nested git repository
inside the published repository would be committed as a broken submodule
pointer, and the generator is one command away.

The generator (`benchmarks/make_demo_repo.py`) is seeded (seed 20240607) and
starts from a fixed anchor date (2025-09-19, change it with `--anchor`), so
re-running it on any machine on any day reproduces the same commits and the
same dates -- every number quoted in the README can be regenerated as is.

Commit identities are fixed to the six demo authors on purpose: the demo shows
what a real small team's history looks like, not what one machine's `git config`
happened to be.
