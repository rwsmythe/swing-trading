"""The path-scoped rules files must not load on a role's boot read (rules-globs fix, 2026-12-12).

The defect: `sqlite-migrations.md` and `test-discipline.md` carried `scripts/**`, and every
role bootstrap lives in `scripts/`, so a seat's first Read of its bootstrap loaded ~22K chars
of code rules it was meant to be spared. Round 0 found the class was wider: `research/**` (4
rules files) and `research/harness/**` (2) matched 130 + 31 non-code files, 54 of them docs.

What this module pins (CHARC ruling L-CHARC-R0, F2/F3):
- the NAMED property: no rules glob matches the three role bootstraps or any tracked docs/**
  path;
- the CLASS: no rules glob matches a non-.py tracked file under scripts/ or research/
  (tests/** and swing/** stay broad on purpose: their non-.py files are fixtures, cassettes,
  migrations and templates, which the rules are about);
- POSITIVE CONTROLS, one per narrowed family plus swing/: the narrowed globs still match the
  code they were narrowed TO. Without these a typo that matches nothing satisfies both
  properties above.

HOW FILES ARE ENUMERATED: `git ls-files` (the tracked set), not a directory walk. The tracked
set is what every worktree cut from main carries and what ships; a walk would also see
gitignored and untracked noise (comms/ mail, exports/, __pycache__, a nested .worktrees/
checkout) that varies per box and per minute, which would make a structural property flaky
(the same reason test-discipline.md warns against asserting over a live mutable tree).

MATCHER: Claude Code's own matcher is not observable from here. What is observed is that
`scripts/**` attached at depth 1 (`scripts/orchestrator_bootstrap.md`). The in-test
globstar-to-regex translator below reproduces that, and on 3.13+ it is cross-checked against
`PurePosixPath.full_match` over every glob x every tracked file (full_match is 3.13+ only and
`pyproject.toml` declares `requires-python >= 3.11`, so it cannot be THE matcher).
"""

from __future__ import annotations

import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path, PurePosixPath

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = REPO_ROOT / ".claude" / "rules"

BOOTSTRAPS = (
    "scripts/orchestrator_bootstrap.md",
    "scripts/director_bootstrap_charc.md",
    "scripts/director_bootstrap_rd.md",
)


def _glob_to_regex(glob: str) -> re.Pattern[str]:
    """Globstar glob -> anchored regex. `**/` = zero or more directories; a bare `**` crosses
    `/`; `*` and `?` never do."""
    out = []
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    # \Z (not $: `$` also matches before a trailing newline) and DOTALL (a bare `.*` must cross
    # a newline in a directory or file name, as `[^/]*` already does). Codex R2 minor 1.
    return re.compile("^" + "".join(out) + r"\Z", re.DOTALL)


def _frontmatter_paths(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0].strip() == "---", f"{path.name}: no frontmatter"
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    paths = yaml.safe_load("\n".join(lines[1:end]))["paths"]
    assert paths and all(isinstance(p, str) for p in paths), f"{path.name}: bad paths"
    return paths


@lru_cache(maxsize=1)
def _rules() -> dict[str, tuple[str, ...]]:
    """rules file stem -> its globs."""
    files = sorted(RULES_DIR.glob("*.md"))
    assert files, "no .claude/rules/*.md files"
    return {p.stem: tuple(_frontmatter_paths(p)) for p in files}


@lru_cache(maxsize=1)
def _tracked() -> tuple[str, ...]:
    raw = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, check=True
    ).stdout
    return tuple(f for f in raw.decode("utf-8").split("\0") if f)


def _matching(path: str) -> dict[str, list[str]]:
    """rules file stem -> the globs of that file matching `path`; only files that match."""
    hits = {}
    for stem, globs in _rules().items():
        g = [x for x in globs if _glob_to_regex(x).match(path)]
        if g:
            hits[stem] = g
    return hits


# ------------------------------------------------------------------ the translator itself --


def test_translator_matches_the_observed_depth_one_attachment():
    # The live evidence: scripts/orchestrator_bootstrap.md (depth 1) attached `scripts/**`.
    assert _glob_to_regex("scripts/**").match("scripts/orchestrator_bootstrap.md")
    assert _glob_to_regex("scripts/**").match("scripts/comms_ui_assets/htmx.min.js")


def test_translator_semantics():
    py = _glob_to_regex("scripts/**/*.py")
    assert py.match("scripts/role_mail.py")  # `**/` matches zero directories
    assert py.match("scripts/a/b/c.py")
    assert not py.match("scripts/orchestrator_bootstrap.md")
    assert not py.match("scripts/start_directors.ps1")
    assert not py.match("scripts/x.pyc")
    assert not py.match("other/scripts/x.py")
    assert not py.match("scripts/x.py\n")  # a name ending in a newline is not a .py name
    assert _glob_to_regex("scripts/**").match("scripts/a\nb/c.md")  # `**` crosses a newline
    assert _glob_to_regex("swing/config*.py").match("swing/config_user.py")
    assert not _glob_to_regex("swing/config*.py").match("swing/a/config.py")  # `*` stops at /


# ------------------------------------------------------- non-vacuity of what is enumerated --


def test_the_enumerated_set_contains_what_the_properties_are_about():
    tracked = set(_tracked())
    for b in BOOTSTRAPS:
        assert b in tracked, f"{b} is not tracked: the named property would be vacuous"
    assert any(f.startswith("docs/") for f in tracked)
    for tree in ("scripts/", "research/"):
        assert any(f.startswith(tree) and not f.endswith(".py") for f in tracked), tree
        assert any(f.startswith(tree) and f.endswith(".py") for f in tracked), tree


def test_every_rules_file_declares_paths():
    assert len(_rules()) >= 9


# ------------------------------------------------------------------- (1) the named property --


def test_no_rules_glob_matches_a_role_bootstrap_or_any_docs_path():
    docs = [f for f in _tracked() if f.startswith("docs/")]
    bootstraps = [f for f in _tracked() if re.match(r"scripts/director_bootstrap_.*\.md$", f)]
    targets = sorted(set(BOOTSTRAPS) | set(bootstraps) | set(docs))
    bad = {p: _matching(p) for p in targets if _matching(p)}
    assert not bad, f"rules globs match boot-read/doc files: {dict(list(bad.items())[:10])}"


# ---------------------------------------------------------------------------- (2) the class --


def test_no_rules_glob_matches_a_non_py_file_under_scripts_or_research():
    offenders = {
        f: _matching(f)
        for f in _tracked()
        if f.startswith(("scripts/", "research/")) and not f.endswith(".py")
    }
    offenders = {f: m for f, m in offenders.items() if m}
    assert not offenders, (
        f"{len(offenders)} non-.py files under scripts/ or research/ load rules files; "
        f"first 10: {dict(list(offenders.items())[:10])}"
    )


def test_no_rules_glob_can_match_a_synthetic_non_py_file_under_scripts_or_research():
    """The class test above sees only TRACKED files, so a glob like `scripts/*schwab*` passes it
    today (its 3 matches are .py) while still ADMITTING `scripts/schwab_notes.md` (Codex R1
    Major 1). This is the tracked-set-independent form: synthetic non-.py paths whose names
    carry every keyword the globs in the nine files key on, at depth 0 and nested."""
    keywords = ("schwab", "ohlcv", "yfinance", "pattern_", "config", "price_cache",
                "marketdata", "dashboard", "reconciliation", "cli", "prices", "dates", "app")
    exts = (".md", ".ps1", ".csv", ".json", ".toml", ".js", ".txt", "")
    offenders = {}
    for tree in ("scripts", "research", "research/harness"):
        for kw in keywords:
            for ext in exts:
                for rel in (f"{kw}_notes{ext}", f"{kw}{ext}", f"sub/dir/{kw}_x{ext}"):
                    p = f"{tree}/{rel}"
                    if m := _matching(p):
                        offenders[p] = m
    # The literal-name scripts (market-data's three): a widening such as `...warm*` would admit
    # `...warm.md` and nothing else here would notice (Codex R3 minor).
    for stem in ("benchmark_evaluate_warm", "record_schwab_quote_cassette",
                 "probe_22i_guard_census"):
        for ext in (*(e for e in exts if e), ".py.bak", ".pyc", "_notes.md"):
            p = f"scripts/{stem}{ext}"
            if m := _matching(p):
                offenders[p] = m
    assert not offenders, f"{len(offenders)} synthetic non-.py paths load rules: " + str(
        dict(list(offenders.items())[:10])
    )


# ------------------------------------------------------------------ positive controls -------
# One per narrowed family plus swing/. Both a synthetic path (the control cannot rot with the
# tree) and EVERY tracked .py of the family (a narrowing that drops real code fails here).


def _must_match(path: str, required: set[str]) -> None:
    got = set(_matching(path))
    assert required <= got, f"{path}: missing {sorted(required - got)} (matched {sorted(got)})"


SCRIPTS_RULES = {"sqlite-migrations", "test-discipline"}
RESEARCH_RULES = {"market-data", "reconciliation", "research-parity", "sqlite-migrations"}
HARNESS_RULES = {"patterns", "web-htmx"}
SWING_RULES = {"sqlite-migrations", "reconciliation"}


def test_control_scripts_py_still_loads_both_scripts_rules():
    _must_match("scripts/a_new_script.py", SCRIPTS_RULES)
    _must_match("scripts/sub/dir/tool.py", SCRIPTS_RULES)
    for f in (x for x in _tracked() if x.startswith("scripts/") and x.endswith(".py")):
        _must_match(f, SCRIPTS_RULES)


def test_control_scripts_py_named_in_a_narrowed_or_literal_glob_still_loads_its_rules():
    """Codex R2 Major 1: `scripts/*schwab*.py` was narrowed but no control required the schwab
    rules, so a typo (`scripts/*schwba*.py`) would pass every other test while three real
    scripts lost their protection. The literal-name globs in market-data are covered too."""
    _must_match("scripts/a_new_schwab_tool.py", {"schwab"})
    schwab_scripts = [
        x for x in _tracked()
        if re.fullmatch(r"scripts/[^/]*schwab[^/]*\.py", x)
    ]
    assert len(schwab_scripts) >= 3, schwab_scripts  # non-vacuity: the loop below has members
    for f in schwab_scripts:
        _must_match(f, {"schwab"} | SCRIPTS_RULES)
    for literal in ("scripts/benchmark_evaluate_warm.py",
                    "scripts/record_schwab_quote_cassette.py",
                    "scripts/probe_22i_guard_census.py"):
        assert literal in set(_tracked()), literal
        _must_match(literal, {"market-data"} | SCRIPTS_RULES)


def test_control_research_py_still_loads_the_four_research_rules():
    _must_match("research/a_new_module.py", RESEARCH_RULES)
    _must_match("research/studies/x/y.py", RESEARCH_RULES)
    for f in (x for x in _tracked() if x.startswith("research/") and x.endswith(".py")):
        _must_match(f, RESEARCH_RULES)


def test_control_research_harness_py_still_loads_patterns_and_web_htmx():
    _must_match("research/harness/a_new_harness/mod.py", HARNESS_RULES | RESEARCH_RULES)
    _must_match("research/harness/direct_child.py", HARNESS_RULES | RESEARCH_RULES)
    for f in (x for x in _tracked() if x.startswith("research/harness/") and x.endswith(".py")):
        _must_match(f, HARNESS_RULES)


def test_control_swing_py_still_loads_its_rules():
    _must_match("swing/a_new_module.py", SWING_RULES)
    _must_match("swing/data/repos/x.py", SWING_RULES)
    for f in (x for x in _tracked() if x.startswith("swing/") and x.endswith(".py")):
        _must_match(f, SWING_RULES)


# ------------------------------------------------- cross-check against the stdlib (3.13+) ----


@pytest.mark.skipif(
    sys.version_info < (3, 13), reason="PurePosixPath.full_match is 3.13+; floor is 3.11"
)
def test_translator_agrees_with_full_match_on_every_glob_and_tracked_file():
    globs = sorted({g for gs in _rules().values() for g in gs})
    for g in globs:
        rx = _glob_to_regex(g)
        for f in _tracked():
            assert bool(rx.match(f)) == PurePosixPath(f).full_match(g), (g, f)
