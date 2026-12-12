"""Click CLI for swing. Phase 1 subcommands: db-migrate, eval."""
from __future__ import annotations

import io as _io
import logging as _pe_backfill_logging
import sqlite3
import sys as _sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date as _date
from datetime import datetime
from pathlib import Path

# Force UTF-8 on stdout/stderr so non-ASCII glyphs (§, →, ↔, etc.) in CLI
# output don't crash on Windows PowerShell's default cp1252 encoder.
# Same family as the matplotlib mathtext gotcha (CLAUDE.md): canonical fix is
# to remove the metacharacter from rendered text, but with 100+ § refs in
# classifier reason strings + spec citations, a systemic stdout reconfigure
# is the lower-risk path. Defense-in-depth alongside the ASCII swap of → to
# -> in swing/trades/reconciliation_backfill.py:_format_pass_2_line.
# Discovered 2026-05-17 during Phase 12 Sub-sub-bundle C.D operator-witnessed
# gate (S2 dry-run + S5 show-ambiguity both surfaced cp1252 mangling).
try:  # pragma: no cover — environment-dependent
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, _io.UnsupportedOperation):
    # Embedded consoles / non-TextIOWrapper streams (IDE / capture fixtures)
    # don't expose .reconfigure(); the original encoding is preserved.
    pass

import click

from swing.cli_config import config_group
from swing.cli_latches import latches_group
from swing.cli_schwab import schwab_group
from swing.config import load as load_config
from swing.data.db import (
    EXPECTED_SCHEMA_VERSION,
    SchemaVersionMismatchError,
    backup_gate_for_pre_version,
    connect,
    ensure_schema,
    open_connection,
)
from swing.data.models import (
    PROVENANCE_ADMISSION_TIER_LAST_FIRE,
    PROVENANCE_ADMISSION_TIER_LAST_WORD,
    PROVENANCE_CORRECTED_FIELDS,
    PROVENANCE_CORRECTION_KIND_FILL_UNSET,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET,
    PROVENANCE_KINDS_CITING_NO_RECOMMENDATION,
    UNINTENDED_EXECUTION,
)
from swing.data.repos.candidates import insert_candidates, insert_evaluation_run
from swing.data.yfinance_audit_context import set_yfinance_audit_base_context
from swing.evaluation.orchestration import (
    EvaluationBehaviorPolicy,
    OrchestrationOutput,
    UniverseAugmentation,
    orchestrate_evaluation,
)
from swing.evaluation.rs import load_universe, universe_version_hash
from swing.prices import PriceFetcher
from swing.trades.equity import (
    current_equity,
    list_all_exitshape_via_fills,
    sizing_equity,
)


@dataclass(frozen=True)
class _ExitShape:
    trade_id: int
    exit_date: str
    exit_price: float
    shares: int
    reason: str | None
    realized_pnl: float | None
    r_multiple: float | None


def _list_all_exitshape_via_fills(
    conn: sqlite3.Connection,
) -> list[_ExitShape]:
    """C.11: reconstruct Exit-like rows from non-entry fills.

    Mirrors the per-module ``_ExitShape`` adapter pattern from C.1/C.9/C.10.
    Migrates the ``swing trade list`` and ``swing journal review`` CLI
    consumers off the legacy Exit-shim before C.14 deletes it.
    """
    from swing.data.models import Trade
    from swing.data.repos.fills import list_all_fills
    from swing.data.repos.trades import (
        list_closed_trades,
        list_open_trades,
    )
    from swing.trades.derived_metrics import (
        initial_risk_per_share,
        r_multiple,
        realized_pnl,
    )
    from swing.trades.voided_trades import voided_trade_ids

    voided = voided_trade_ids(conn)  # 20-A B-2 — exclude voided realized

    trades_by_id: dict[int, Trade] = {}
    for t in list_open_trades(conn):
        if t.id is not None:
            trades_by_id[t.id] = t
    for t in list_closed_trades(conn):
        if t.id is not None:
            trades_by_id[t.id] = t

    out: list[_ExitShape] = []
    for f in list_all_fills(conn):
        if f.action == "entry":
            continue
        if f.trade_id in voided:
            continue  # 20-A B-2 — voided trade excluded from realized
        trade = trades_by_id.get(f.trade_id)
        if trade is None:
            continue
        rps = initial_risk_per_share(
            entry_price=trade.entry_price,
            initial_stop=trade.initial_stop,
        )
        pnl = realized_pnl(
            entry_price=trade.entry_price, exit_price=f.price,
            quantity=f.quantity,
        )
        if rps == 0 or f.quantity == 0:
            rmult: float | None = None
        else:
            rmult = r_multiple(
                realized_pnl=pnl, initial_risk_per_share=rps,
                quantity=f.quantity,
            )
        exit_date = (
            f.fill_datetime.split("T")[0]
            if "T" in f.fill_datetime else f.fill_datetime
        )
        out.append(_ExitShape(
            trade_id=f.trade_id,
            exit_date=exit_date,
            exit_price=float(f.price),
            shares=int(f.quantity),
            reason=f.reason,
            realized_pnl=pnl,
            r_multiple=rmult,
        ))
    return out


def _apply_toml_divergence_check(ctx: click.Context) -> None:
    """Phase 9 T-A.5 — post-schema-validation TOML divergence hook.

    Per Codex R3 M#1 architectural fix (plan §A.5.1): swing/config.py:load()
    REMAINS PURE; the divergence check moved here. Invoked from the
    @main.callback BEFORE every CLI subcommand EXCEPT db-migrate (which is
    the path that brings the DB to v17; running the check before the
    migration completes is the failure mode the helper's pre-v17
    silent-skip guards against — but the CLI ALSO skips defensively to
    avoid even opening the DB).

    On divergence: emits a stderr advisory line (mirrors pip / git
    divergence-warning pattern per spec §3.1.3 R3 Minor #2) AND rebinds
    ctx.obj["config"] to the corrected immutable Config. Subsequent CLI
    handler reads of cfg.account.risk_equity_floor see the policy value,
    NOT the stale TOML value.
    """
    from swing.trades.risk_policy import check_and_reconcile_toml_divergence

    cfg = ctx.obj["config"]
    db_path = cfg.paths.db_path
    if not db_path.exists():
        # Pre-migrate state — divergence check has nothing to compare against.
        return
    conn = open_connection(db_path, busy_timeout_ms=cfg.web.db_busy_timeout_ms)
    try:
        new_cfg, divergence = check_and_reconcile_toml_divergence(conn, cfg)
    finally:
        conn.close()
    if divergence is not None:
        click.echo(
            f"NOTE: TOML diverges from risk_policy: "
            f"cfg.account.risk_equity_floor={divergence['toml_value']} vs "
            f"risk_policy.capital_floor_constant_dollars={divergence['policy_value']}; "
            f"risk_policy is authoritative. To make TOML canonical, run: "
            f"swing config policy import-from-toml --field capital_floor_constant_dollars",
            err=True,
        )
        ctx.obj["config"] = new_cfg


# Subcommands that MUST NOT trigger the divergence hook. db-migrate is the
# canonical path that brings DB to v17; running the divergence check before
# the migration completes would either (a) silent-skip wastefully (the
# helper's pre-v17 path) or (b) surface a confusing advisory before the
# very table the operator is about to create exists. db-backup is a
# pure-IO operation with no policy semantics; skip too.
_DIVERGENCE_HOOK_SKIP_SUBCOMMANDS: frozenset[str] = frozenset({
    "db-migrate",
    "db-backup",
})

# Phase 18 Arc 18-C: subcommands that must NOT install the surface='cli' yfinance
# audit base. db-migrate/db-backup never reach PriceFetcher/read_or_fetch_archive;
# the pipeline subgroup relies SOLELY on yfinance_audit_scope(surface='pipeline')
# (a cli base in a pipeline process is unnecessary + could misattribute a stray
# post-scope call). A SINGLE install point in the group callback covers any
# future archive-touching command BY CONSTRUCTION (Codex R13/R17).
_YFINANCE_AUDIT_CLI_SKIP_SUBCOMMANDS: frozenset[str] = frozenset({
    "db-migrate",
    "db-backup",
    "pipeline",
})


def install_yfinance_cli_audit_context(cfg) -> None:
    """Install the persistent surface='cli' yfinance audit base from cfg.
    Shared so every archive-touching CLI command is audited by construction."""
    set_yfinance_audit_base_context(
        db_path=cfg.paths.db_path, pipeline_run_id=None, surface="cli",
    )


class _SchemaGuardGroup(click.Group):
    """22-F F-F7 (C1-14): the root group turns `SchemaVersionMismatchError`
    -- an operator-actionable state ("Run: swing db-migrate") -- into a typed
    `Error: ...` instead of a traceback. Catches ONLY that type. Every
    nested group's command runs inside this `invoke`, so one class covers
    them all. `db-migrate` still migrates a STALE DB (it reaches
    `ensure_schema`, not the guarded `connect`); its one refusal of this
    type -- a DB NEWER than the code ("Update the swing package") -- is
    typed here like every other."""

    def invoke(self, ctx: click.Context):
        try:
            return super().invoke(ctx)
        except SchemaVersionMismatchError as exc:
            from swing.trades.entry import ascii_safe
            raise click.ClickException(ascii_safe(str(exc))) from exc


@click.group(cls=_SchemaGuardGroup)
@click.option("--config", "config_path", default="swing.config.toml",
              help="Path to swing.config.toml")
@click.pass_context
def main(ctx: click.Context, config_path: str) -> None:
    """Swing trading CLI."""
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config(Path(config_path))
    ctx.obj["config_path"] = Path(config_path)
    # CLI observability (Arc-2 Slice-2): route every command through cli.log
    # (Belt A + Belt B + bounded rotation + correlation, by construction) EXCEPT
    # the `pipeline` subgroup. `pipeline_run_cmd` is the sole installer for the
    # pipeline path (surface="pipeline"); skipping the generic cli install here
    # guarantees a pipeline-surface process NEVER writes cli.log -- even when a
    # malformed [logging] value would make install_logging replay a diagnostic
    # the instant the handler attaches (the rely-on-replacement hazard, R1-major-1).
    if ctx.invoked_subcommand != "pipeline":
        from swing.logging_setup import install_logging
        install_logging(ctx.obj["config"], surface="cli")
    if ctx.invoked_subcommand not in _DIVERGENCE_HOOK_SKIP_SUBCOMMANDS:
        _apply_toml_divergence_check(ctx)
    # Phase 18 Arc 18-C: install the surface='cli' yfinance audit base once at the
    # top-level group callback (AFTER any cfg correction) so every archive-touching
    # command (eval, weather, pattern label, ...) records yfinance rows by
    # construction. Excludes db-migrate/db-backup (no archive reach) + pipeline
    # (it uses the surface='pipeline' scope).
    if ctx.invoked_subcommand not in _YFINANCE_AUDIT_CLI_SKIP_SUBCOMMANDS:
        install_yfinance_cli_audit_context(ctx.obj["config"])


main.add_command(config_group)
main.add_command(latches_group)
main.add_command(schwab_group)


@main.command("db-migrate")
@click.pass_context
def db_migrate(ctx: click.Context) -> None:
    """Apply DB migrations. Safe to run multiple times. Backs up DB before migrating."""
    import sqlite3 as _sqlite3

    from swing.trades.entry import ascii_safe, safe_text

    cfg = ctx.obj["config"]
    db_path = cfg.paths.db_path
    backups_dir = cfg.paths.backups_dir

    # Pre-version snoop, taken BEFORE any backup decision (D32/D50 F2). It also
    # detects the v16 → v17 first-time landing so the migration's hard-coded
    # seed is ratified against the operator's actual swing.config.toml values
    # (Codex R1 Major #1 fix); that ratification ONLY fires on the v16 → v17
    # transition, and subsequent db-migrate invocations leave the policy alone.
    pre_version = 0
    if db_path.exists():
        _probe = open_connection(db_path, busy_timeout_ms=cfg.web.db_busy_timeout_ms)
        try:
            _row = _probe.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name='schema_version'"
            ).fetchone()
            if _row is not None:
                _row2 = _probe.execute(
                    "SELECT version FROM schema_version"
                ).fetchone()
                pre_version = int(_row2[0]) if _row2 else 0
        finally:
            _probe.close()

    # ONE backup per migration (D32/D50 F2, operator-ruled branch (b)). A gate in
    # swing.data.db covers the transition -> the gate writes its named,
    # integrity-verified image into backups_dir and the CLI takes NO copy. No gate
    # covers it -> the CLI's own consistent snapshot is the safety net. No
    # transition (already at HEAD) -> no copy at all. The gate decision reads the
    # same table run_migrations iterates.
    gate = None
    gate_images_before: set[Path] = set()
    if db_path.exists() and pre_version == EXPECTED_SCHEMA_VERSION:
        click.echo(
            f"Schema already at version {pre_version} (HEAD); nothing to migrate, "
            "no backup taken."
        )
    elif db_path.exists() and pre_version < EXPECTED_SCHEMA_VERSION:
        gate = backup_gate_for_pre_version(pre_version)
        backups_dir.mkdir(parents=True, exist_ok=True)
        if gate is None:
            # Spec §3: DB runs in WAL mode, so a plain shutil.copy2 can miss
            # committed data still in the -wal sidecar. Use SQLite's backup API,
            # which produces a single consistent file regardless of WAL state.
            ts = datetime.now().strftime("%Y%m%dT%H%M%S")
            backup_path = backups_dir / f"swing-{ts}.db"
            # NO-CLOBBER: the name is second-granular, and connect()+backup()
            # onto an existing file overwrites it. Reserve it by exclusive
            # create; an occupied name refuses BEFORE anything migrates.
            try:
                with open(backup_path, "xb"):
                    pass
            except FileExistsError as exc:
                raise click.ClickException(
                    f"Backup destination already exists, refusing to overwrite it: "
                    f"{backup_path}. Nothing was migrated; re-run in a moment."
                ) from exc
            try:
                src = open_connection(db_path, busy_timeout_ms=cfg.web.db_busy_timeout_ms)
                try:
                    dst = _sqlite3.connect(backup_path)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                finally:
                    src.close()
            except BaseException:
                # remove only the file THIS attempt reserved and partially wrote
                backup_path.unlink(missing_ok=True)
                raise
            click.echo(f"Backup: {backup_path}")
        else:
            # Non-recursive on purpose: backups/pre-images/ holds older images
            # with the same stems, and a "newest matching" read could name one.
            gate_images_before = set(backups_dir.glob(gate.filename_glob))

    # Schwab API T-D.7 (plan §C.5 + §I.1): NO version-specific backup gate
    # fires for 17→18 because the Phase-9 gate is keyed on current==16 AND
    # target>=17. The auto-backup above still writes a defensive snapshot
    # to backups_dir, but plan §I.1 wants a visible operator-facing
    # recommendation to take a manual backup at a known location BEFORE
    # 0018 lands — defense-in-depth for the FIRST schema-change in the
    # Schwab arc. Fires only when pre_version < 18 (idempotent on rerun).
    if pre_version < 18:
        click.echo(
            "WARN: Migration 0018 (Schwab integration) will be applied. "
            "Manual backup recommended before continuing — copy "
            "%USERPROFILE%/swing-data/swing.db to "
            "swing.db.pre-phase11.backup as a recovery snapshot. "
            "(Auto-backup ALSO writes to backups_dir.)",
            err=True,
        )

    try:
        conn = ensure_schema(db_path, backup_dir=backups_dir)
    except BaseException as exc:
        # 22-F T-F10 B-04 (R1-02, R51): `_apply_migration` restores two
        # connection PRAGMAs in a `finally` AFTER each script's COMMIT, so a
        # failure there escapes a migration that is already DURABLE.  Ask the
        # FILE, on a fresh read-only connection (never swing's `connect`):
        # at target -> say so, reopen, and run the tail below (the
        # gate-image check, the single-fire v17 ratification, the final
        # echo); below target, or if the re-read itself fails -> re-raise.
        # An INTERRUPT (not an `Exception`) at target gets the witness and
        # the WARN, then is re-raised BARE with the tail skipped (R3-02).
        # The read-only open routes through `open_connection` (busy_timeout;
        # the live-opens invariant, tests/web/test_live_opens_routed.py) with
        # a `mode=ro` URI -- a plain sqlite3 connection underneath, never
        # swing's schema-guarded `connect`.
        # R1-03: `applied` is bound from the QUERY alone.  The witness's
        # close runs after the read and its failure is CONTAINED (an ERROR
        # record + a WARN line) -- it cannot void a completed read and so
        # cannot skip the tail over an applied migration.
        from swing.trades.entry import log_contained, log_contained_note
        applied: int | None = None
        _ro = None
        _ro_close_error: Exception | None = None
        try:
            _ro = open_connection(
                f"file:{db_path}?mode=ro", uri=True,
                busy_timeout_ms=cfg.web.db_busy_timeout_ms)
            _row = _ro.execute("SELECT version FROM schema_version").fetchone()
            applied = int(_row[0]) if _row else None
        except Exception:  # noqa: BLE001 -- the re-read failed: re-raise exc
            applied = None
        if _ro is not None:
            try:
                _ro.close()
            except Exception as _close_exc:  # noqa: BLE001 -- contained
                _ro_close_error = _close_exc
            except BaseException as _close_interrupt:  # noqa: BLE001
                # 22-F R2-02 (CHARC's Round 2 class ruling): an INTERRUPT
                # at the witness close is recorded and re-raised CHAINED
                # from the post-commit error -- never swallowed, never
                # retyped.  It skips the tail, as any interrupt between the
                # COMMIT and the ratification does pre-arc (plan AL-11).
                log_contained_note(
                    _pe_backfill_logging.getLogger(__name__),
                    _close_interrupt,
                    "22-F R2-02: db-migrate's read-only schema re-read "
                    "(version %s) was INTERRUPTED at its close (%s) after "
                    "the post-commit failure (%s); the interrupt propagates, "
                    "chained from that failure.", applied,
                    type(_close_interrupt).__name__, safe_text(exc))
                raise _close_interrupt from exc
        if applied != EXPECTED_SCHEMA_VERSION:
            if _ro_close_error is not None:
                log_contained_note(
                    _pe_backfill_logging.getLogger(__name__), exc,
                    "22-F R1-03: db-migrate's read-only schema re-read "
                    "closed with an error (%s); the original failure "
                    "propagates.", safe_text(_ro_close_error))
            raise
        _echo_either_sink(ascii_safe(
            f"WARN: the migration IS applied (schema version {applied}); a "
            f"post-commit step failed: {safe_text(exc)}"), prefer_err=True)
        if _ro_close_error is not None:
            _ro_close_log_error = log_contained(
                _pe_backfill_logging.getLogger(__name__),
                "22-F R1-03: db-migrate's read-only schema re-read read "
                "version %s, then closing it failed (%s); the read stands.",
                applied, safe_text(_ro_close_error))
            _echo_either_sink(ascii_safe(
                "WARN: closing the read-only schema re-read also failed: "
                f"{safe_text(_ro_close_error)}; the read completed and "
                "stands."), prefer_err=True)
            if (_ro_close_log_error is not None
                    and not isinstance(_ro_close_log_error, Exception)):
                # 22-F STOP-7 (CHARC, (a); R3-01's shape): the record's
                # SINK returned the operator's interrupt.  The WARN lines
                # above have printed; it is raised, chained from the
                # witness-close error, and the tail is skipped (AL-11).
                raise _ro_close_log_error from _ro_close_error
        if not isinstance(exc, Exception):
            # 22-F R3-02 (CHARC, option (a)): an INTERRUPT after the COMMIT
            # (e.g. from a PRAGMA restore, re-raised by R2-03) is the
            # operator's stop signal.  The witness has run and the durable
            # WARN is printed; the interrupt is re-raised BARE and the tail
            # is skipped -- plan AL-11's declaration for any interrupt
            # between the COMMIT and the ratification.
            raise
        conn = open_connection(
            db_path, busy_timeout_ms=cfg.web.db_busy_timeout_ms)
    gate_alarm: str | None = None
    if gate is not None:
        new_images = sorted(set(backups_dir.glob(gate.filename_glob)) - gate_images_before)
        if len(new_images) == 1:
            click.echo(f"Backup (pre-migration gate, integrity-verified): {new_images[0]}")
        else:
            # The gate refuses on its own failure, so reaching here with anything
            # but exactly one new image is a wiring defect -- alarm, never assert.
            # RAISED ONLY AFTER the post-migration obligations below (the v17
            # ratification fires once, on this invocation, or never).
            gate_alarm = (
                f"Migration from schema version {pre_version} completed, but "
                f"{len(new_images)} new '{gate.filename_glob}' backup image(s) "
                f"appeared in {backups_dir} (expected exactly 1): "
                f"{[str(p) for p in new_images]}. Locate the pre-migration image "
                "before relying on this migration."
            )
    version = conn.execute("SELECT version FROM schema_version").fetchone()[0]
    # 22-F R2-01: durable iff THIS invocation moved the version (a fresh DB
    # reads pre_version 0).  Bound from the file's own report, never from
    # reaching the tail.
    migrated = version > pre_version
    if pre_version <= 16 and version >= 17:
        # First-time v17 landing: ratify the migration's hard-coded seed
        # against cfg.{risk.max_risk_pct, position_limits.hard_cap_open,
        # account.risk_equity_floor, review.review_window_days} per spec
        # §3.1.3 SEED MAP. The migration cannot Python-eval cfg at
        # executescript time; this post-migration step is the canonical
        # cfg-derived seed.
        #
        # Codex R2 M#2 fix: ratify against the EFFECTIVE cfg (apply_overrides
        # over the raw load result) so any pre-Phase-9 user-config.toml
        # overrides for risk_equity_floor land in the seed too. Codex R2 M#3
        # fix: ratification failure raises ClickException (exits non-zero)
        # — leaving the DB at v17 with a wrong seed is worse than failing
        # the migrate command + asking the operator to fix the underlying
        # config error before re-running.
        from swing.config_overrides import apply_overrides
        from swing.trades.risk_policy import (
            ratify_seed_from_cfg_on_v17_landing,
        )
        effective_cfg = apply_overrides(cfg)
        try:
            ratified_id = ratify_seed_from_cfg_on_v17_landing(
                conn, effective_cfg,
            )
            if ratified_id is not None:
                click.echo(
                    f"Phase 9 ratification: superseded migration's hard-coded "
                    f"seed (policy_id=1) with cfg-derived values; new active "
                    f"policy_id={ratified_id}."
                )
        except Exception as exc:
            # 22-F R2-01 (CHARC, census C2-21): the refusal is constructed
            # FIRST and held as the pending refusal, so a close failure is
            # named in it and CHAINED (S-R8) -- it can never replace it.
            ratify_refusal = click.ClickException(
                f"Phase 9 seed ratification failed: {ascii_safe(str(exc))}. The DB is at "
                f"v17 but the active policy seed may not match your "
                f"effective swing.config.toml + user-config.toml values. "
                f"Investigate the cfg field that failed validation, fix it, "
                f"then run the per-field repair path (the v17 ratification "
                f"will NOT re-fire on subsequent `swing db-migrate` because "
                f"pre_version is now 17). All four spec §3.1.3 mirrored "
                f"fields are repairable via `swing config policy "
                f"import-from-toml --field <name>` for: "
                f"capital_floor_constant_dollars, max_concurrent_positions, "
                f"review_lag_threshold_days, max_account_risk_per_trade_pct."
                + (f" ALSO: {gate_alarm}" if gate_alarm else "")
            )
            _close_after_writes(conn, durable=migrated,
                                pending_refusal=ratify_refusal)
            raise ratify_refusal from exc
    # 22-F R2-01 (CHARC, census C2-21 "the close ... runner-wide"): the final
    # close after a migration this invocation APPLIED is the durable branch
    # (a close failure -> the WARN, the echo below, exit 0).  `migrated` is
    # the version read above against the pre-snoop -- nothing migrated (already
    # at HEAD) keeps the pre-arc bare close (the nothing-durable branch, R1-05).
    _close_after_writes(conn, durable=migrated, pending_refusal=None)
    click.echo(f"DB at {db_path} - schema version {version}")
    if gate_alarm is not None:
        raise click.ClickException(gate_alarm)


@main.command("db-backup")
@click.option("--force", is_flag=True, default=False,
              help="Bypass the once-per-ISO-week check and back up unconditionally.")
@click.pass_context
def db_backup(ctx: click.Context, force: bool) -> None:
    """Snapshot the production DB to <backups_dir>/swing-YYYYWW.db.

    Default behavior: only back up if the current ISO week's file does not
    already exist. `--force` skips the check. After a successful backup,
    older weekly snapshots are pruned to the 12 most-recent (~3 months).
    """
    from swing.data.backup import (
        compute_backup_destination,
        do_backup,
        prune_old_backups,
        should_backup,
    )

    cfg = ctx.obj["config"]
    db_path = cfg.paths.db_path
    if not db_path.exists():
        raise click.ClickException(f"DB not found at {db_path} — run `swing db-migrate` first.")

    now = datetime.now()
    if not force and not should_backup(cfg.paths.backups_dir, now):
        target = compute_backup_destination(now, cfg.paths.backups_dir)
        click.echo(f"no backup needed for current week ({target.name} already exists)")
        return

    path = do_backup(db_path, cfg.paths.backups_dir, now=now)
    click.echo(f"backup written: {path}")
    deleted = prune_old_backups(cfg.paths.backups_dir, keep=12)
    if deleted:
        click.echo(f"pruned {len(deleted)} old weekly backup(s)")


@main.command("eval")
@click.option("--csv", "csv_path", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--as-of-date", "as_of_date_str", default=None,
              help="YYYY-MM-DD - cap OHLCV data to bars <= this date (for parity).")
@click.pass_context
def eval_cmd(ctx: click.Context, csv_path: str, as_of_date_str: str | None) -> None:
    """Evaluate tickers from a Finviz-style CSV."""
    from swing.trades.entry import ascii_safe
    cfg = ctx.obj["config"]
    csv_file = Path(csv_path)
    as_of_date = _date.fromisoformat(as_of_date_str) if as_of_date_str else None

    # Capture "now" once so data_asof/action_session/run_ts can't drift across a
    # session boundary (e.g., NYSE close happening between calls).
    run_now = datetime.now()

    # Arc 17-A: this is the CLI adapter over the shared orchestrator
    # (swing.evaluation.orchestration.orchestrate_evaluation); the nightly
    # pipeline (_step_evaluate) is the sibling adapter. The standalone-eval
    # universe is the finviz screen ONLY -- held union + pin injection are
    # intentionally pipeline-only (DIVERGENCE-1/2). See
    # docs/phase17-arc-a-task-c-divergence-rulings.md.
    universe = load_universe(cfg.paths.rs_universe_path)
    universe_hash = universe_version_hash(cfg.paths.rs_universe_path)
    fetcher = PriceFetcher(
        cache_dir=cfg.paths.prices_cache_dir,
        archive_history_days=cfg.archive.archive_history_days,
    )

    # DIVERGENCE-EQUITY (ruled unify): the CLI now honors the capital-floor
    # convention (real-equity sizing) like the pipeline. No persisted effect
    # (equity feeds position sizing only) but keeps the two paths consistent.
    from swing.data.repos.cash import list_cash
    eq_conn = connect(cfg.paths.db_path)
    try:
        sizing_eq = sizing_equity(
            real_equity=current_equity(
                starting_equity=cfg.account.starting_equity,
                exits=list_all_exitshape_via_fills(eq_conn),
                cash_movements=list_cash(eq_conn),
            ),
            floor=cfg.account.risk_equity_floor,
        )
    finally:
        eq_conn.close()

    # Output seam: progress + warnings to the operator's terminal.
    output = OrchestrationOutput(
        info=click.echo,
        warn=lambda msg: click.echo(msg, err=True),
    )

    # Persist seam: a plain single-transaction insert (no lease).
    def _persist(run, candidates) -> int:
        conn = connect(cfg.paths.db_path)
        # 22-F T-G1 (F4, S-B02; CHARC STOP-5): `durable` is bound once the
        # `with conn:` holding BOTH inserts has committed -- the durable
        # point this connection's close follows (the orchestration returns
        # directly after `persist`). No refusal is raised while it is open.
        # A retry would append a SECOND immutable evaluation run, so the
        # close-failure notice names the run this one recorded.
        durable = False
        run_id = None
        try:
            with conn:  # commits on success, rolls back on exception
                run_id = insert_evaluation_run(conn, run)
                insert_candidates(conn, run_id, candidates)
            durable = True
        finally:
            _close_after_writes(
                conn, durable=durable, pending_refusal=None,
                recorded=(f"evaluation run {run_id}" if durable else None))
        return run_id

    try:
        result = orchestrate_evaluation(
            cfg=cfg, csv_path=csv_file, universe=universe,
            universe_hash=universe_hash, run_now=run_now, fetcher=fetcher,
            current_equity=sizing_eq, persist=_persist, as_of_date=as_of_date,
            # screen-only universe (DIVERGENCE-1/2 ruled intentional pipeline-only).
            augmentation=UniverseAugmentation(),
            pre_fetch_hook=None,  # no warm/prewarm in the standalone CLI
            output=output,
            # DIVERGENCE-SPY-GUARD ruled intentional: the CLI tolerates a SPY
            # fetch failure (warn + spy_return=0.0, continue).
            behavior=EvaluationBehaviorPolicy(spy_failure_mode="warn_and_zero"),
        )
    except ValueError as exc:  # e.g. malformed CSV (missing Ticker column)
        raise click.ClickException(ascii_safe(str(exc))) from exc

    run = result.run
    click.echo(
        f"Run {result.run_id}: A+={run.aplus_count} watch={run.watch_count} "
        f"skip={run.skip_count} excluded={run.excluded_count} error={run.error_count}"
    )
    click.echo(f"Data as of: {run.data_asof_date}  Action session: {run.action_session_date}")


@main.command("weather")
@click.option("--ticker", default="QQQ", help="Benchmark to classify (default: QQQ)")
@click.option("--as-of-date", "as_of_date_str", default=None,
              help="YYYY-MM-DD - cap OHLCV to bars <= this date (parity).")
@click.pass_context
def weather_cmd(ctx: click.Context, ticker: str, as_of_date_str: str | None) -> None:
    """Classify market weather and persist to weather_runs."""
    from datetime import date as _date
    from datetime import datetime as _dt

    from swing.prices import PriceFetcher
    from swing.weather.runner import run_weather

    cfg = ctx.obj["config"]
    fetcher = PriceFetcher(
        cache_dir=cfg.paths.prices_cache_dir,
        archive_history_days=cfg.archive.archive_history_days,
    )
    run_ts = _dt.now().isoformat(timespec="seconds")
    as_of = _date.fromisoformat(as_of_date_str) if as_of_date_str else None

    result = run_weather(
        db_path=cfg.paths.db_path, fetcher=fetcher,
        ticker=ticker, as_of_date=as_of, run_ts=run_ts,
    )
    click.echo(f"Status: {result.status}  Close: ${result.close:.2f}  "
               f"20MA slope: {result.slope20_5bar:+.2f}%/5b")
    click.echo(result.rationale)


class EntryIntentParam(click.ParamType):
    """`--entry-intent` for the GENERIC writers (Arc 22-B, F5 seam).

    NOT a `click.Choice`: a Choice would reject `unintended_execution` at parse
    time with its generic "not one of" text, so the typed seam message (which
    names the ONE writer of that value) would be unreachable. Accepts the
    entry-time values (`ENTRY_INTENTS_ASSERTABLE`); refuses the evidence-bearing
    value with `SEAM_MESSAGE`; anything else fails with the generic message.
    """

    name = "entry_intent"

    def convert(self, value, param, ctx):
        from swing.data.models import (
            ENTRY_INTENTS_ASSERTABLE,
            SEAM_MESSAGE,
            UNINTENDED_EXECUTION,
        )
        if value in ENTRY_INTENTS_ASSERTABLE:
            return value
        if value == UNINTENDED_EXECUTION:
            self.fail(SEAM_MESSAGE, param, ctx)
        self.fail(
            f"{ascii(value)} is not one of {sorted(ENTRY_INTENTS_ASSERTABLE)}",
            param, ctx)

    def get_metavar(self, param, ctx=None):
        return "[standard|hypothesis_test_by_design]"


@main.group("trade")
def trade_group() -> None:
    """Trade lifecycle: entry, exit, list, stop adjust, advisory."""


def _decision_night_verdict(night):
    """D108: THE one builder of the CLI's validated decision-night verdict
    (CHARC 20261211T121655Z, Branch V: one builder, two callers).

    ``night`` is a ``DecisionNight`` from the command's ONE
    ``list_decision_nights`` read. Its callers in ``trade_entry_cmd``: a night
    named by ``--decision-candidate``, and the DEFAULT night when the command
    prefills the label itself (neither ``--hypothesis`` nor
    ``--decision-candidate``; the aplus and watch arms). The candidate and the
    label travel together, so ``record_entry`` writes ONE night's keys (its
    D102 block, bucket-paired) instead of the label from this read beside
    the candidate of its own.
    """
    from swing.trades.entry import DecisionNightVerdict

    return DecisionNightVerdict(
        refusal=None, chosen_id=night.candidate_id,
        candidate_id=night.candidate_id, label=night.label,
        bucket=night.bucket)


@trade_group.command("entry")
@click.option("--ticker", required=True)
@click.option("--entry-date", required=True, help="YYYY-MM-DD")
@click.option("--entry-price", type=float, required=True)
@click.option("--shares", type=int, required=True)
@click.option("--initial-stop", type=float, required=True)
@click.option("--watchlist-target", type=float, default=None)
@click.option("--watchlist-stop", type=float, default=None)
@click.option("--rationale", required=True,
              type=click.Choice([
                  "aplus-setup", "near-trigger-breakout", "vcp-breakout",
                  "pivot-breakout", "post-earnings-continuation",
                  "relative-strength", "other",
              ]),
              help="Entry rationale (closed taxonomy). "
                   "'other' requires --notes.")
@click.option("--notes", default=None)
@click.option("--hypothesis", "hypothesis", default=None,
              help="Optional free-text pre-trade hypothesis label. Frozen at "
                   "entry time; aggregated by `swing journal review`.")
@click.option("--entry-intent", "entry_intent",
              type=EntryIntentParam(),
              default=None,
              help="Design intent for this entry (tuition-vs-error "
                   "instrument). The advisory suggestion shown in the web "
                   "form is NOT auto-applied here. Omit -> unclassified "
                   "(NULL); pass a value to set it.")
@click.option("--chart-pattern-operator", "chart_pattern_operator",
              default=None,
              help="Operator override for chart pattern (free text per "
                   "spec §3.6 — canonicalized at persistence). Refused "
                   "if the ticker has no cached classification (V1 "
                   "cached-only; manual fallback deferred to V2).")
# Phase 7 Sub-B B.8 — 18 pre-trade fields + entry_path discriminator.
# All non-required at click level; the validator (record_entry's
# pre-trade gate) is the single source of truth for required-field
# enforcement. MissingPreTradeFieldsException is caught below and
# re-raised as click.UsageError with operator-actionable flag names.
@click.option("--entry-path",
              type=click.Choice([
                  "aplus_today_decision", "hyp_recs_button",
                  "manual_web_form", "cli_manual",
              ]),
              default="cli_manual",
              help="Entry-path origin discriminator.")
@click.option("--thesis", default=None,
              help="Pre-trade thesis (required).")
@click.option("--why-now", default=None,
              help="Why-now trigger (required).")
@click.option("--invalidation", default=None,
              help="Invalidation condition (required).")
@click.option("--expected-scenario", default=None,
              help="Expected scenario (required).")
@click.option("--premortem-technical", default=None,
              help="Pre-mortem: technical failure mode (required).")
@click.option("--premortem-market-sector", default=None,
              help="Pre-mortem: market/sector failure mode (required).")
@click.option("--premortem-execution", default=None,
              help="Pre-mortem: execution failure mode (required).")
@click.option("--premortem-additional", default=None,
              help="Pre-mortem: additional notes (optional).")
@click.option("--event-risk", type=click.Choice(["yes", "no"]),
              default="no",
              help="Known event risk (earnings, fed, etc.) before exit?")
@click.option("--event-handling",
              type=click.Choice([
                  "avoid_event", "hold_through", "reduce_before",
                  "exit_before", "not_applicable",
              ]),
              default=None,
              help="How to handle the event (required if --event-risk yes).")
@click.option("--event-type",
              type=click.Choice([
                  "earnings", "fed_meeting", "cpi_release",
                  "economic_data", "product_announcement",
                  "legal_ruling", "other",
              ]),
              default=None,
              help="Event type (required if --event-risk yes).")
@click.option("--event-date", default=None,
              help="Event date YYYY-MM-DD (required if --event-risk yes).")
@click.option("--gap-risk", type=click.Choice(["yes", "no"]),
              default="no",
              help="Material overnight-gap risk?")
@click.option("--gap-risk-handling",
              type=click.Choice([
                  "accept", "reduce_size", "tight_stop",
                  "exit_before_close", "not_applicable",
              ]),
              default=None,
              help="Gap-risk handling (required if --gap-risk yes).")
@click.option("--emotional-state", multiple=True,
              type=click.Choice([
                  "calm", "confident", "anxious", "fomo", "revenge",
                  "hopeful", "doubtful", "distracted",
              ]),
              help="Pre-trade emotional state (one or more; required).")
@click.option("--manual-entry-confidence",
              type=click.Choice(["high", "normal", "low"]),
              default=None,
              help="Manual-entry confidence (required).")
@click.option("--market-regime",
              type=click.Choice(["Bullish", "Caution", "Bearish"]),
              default=None,
              help="Market regime at entry (required).")
@click.option("--catalyst",
              type=click.Choice([
                  "earnings_driven", "guidance_change", "corporate_action",
                  "sector_rotation", "macro_event", "sympathy_move",
                  "product_news", "technical_only", "other",
              ]),
              default=None,
              help="Catalyst class (required).")
@click.option("--catalyst-other-description", default=None,
              help="Catalyst description (required if --catalyst other).")
@click.option("--force", is_flag=True, help="Bypass soft-warn cap (still subject to hard cap)")
# D108 (`L-FOLLOW-5`): declared LAST in the parameter manifest.
@click.option("--decision-candidate", "decision_candidate_id", type=int,
              default=None,
              help="Name the decision night (a candidates row id) this "
                   "entry was placed on. Validated against the nights "
                   "offered for --entry-date; on the resting arm (the "
                   "entry date's last word does not carry the ticker as "
                   "aplus or watch, but a fire is inside the window) it is "
                   "the only way to attach that fire. Its label is the one "
                   "recorded, so it cannot be combined with --hypothesis.")
@click.pass_context
def trade_entry_cmd(ctx, ticker, entry_date, entry_price, shares, initial_stop,
                    watchlist_target, watchlist_stop, rationale, notes,
                    hypothesis, entry_intent, chart_pattern_operator,
                    entry_path, thesis, why_now, invalidation,
                    expected_scenario, premortem_technical,
                    premortem_market_sector, premortem_execution,
                    premortem_additional, event_risk, event_handling,
                    event_type, event_date, gap_risk, gap_risk_handling,
                    emotional_state, manual_entry_confidence,
                    market_regime, catalyst, catalyst_other_description,
                    force, decision_candidate_id):
    """Record a trade entry."""
    import json as _json
    from datetime import datetime as _dt

    from swing.data.db import connect
    from swing.trades.entry import (
        DecisionNightRefusedError,
        DecisionNightVerdict,
        DuplicateOpenPositionError,
        EntryRequest,
        HardCapError,
        MissingPreTradeFieldsException,
        SoftWarnError,
        ascii_safe,
        log_contained,
        record_entry,
        safe_text,
    )
    from swing.trades.origin import EntryPath

    # D108 (`L-ENC-IC1`, CHARC-confirmed): the named night's SERVER label is
    # the one recorded (the label rule), so a typed --hypothesis beside it
    # would be discarded silently. Refused before any connection opens.
    if hypothesis is not None and decision_candidate_id is not None:
        raise click.UsageError(
            "--hypothesis cannot be combined with --decision-candidate: the "
            "named night's label is the one recorded. Pass one or the other.")

    # T4: --notes required when --rationale=other (parity with web form).
    if rationale == "other" and not (notes and notes.strip()):
        raise click.ClickException("--notes required when --rationale=other")

    cfg = ctx.obj["config"]
    # 22-A3: bound before the outer try, exactly as in the web route, and for
    # the same reason. THE CLI IS THE CASE WHERE `KeyboardInterrupt` IS FULLY
    # DELIVERABLE -- this is the main thread, so the web route's threadpool
    # argument does not apply here and the guard is not symmetry, it is
    # necessity.
    result = None
    close_error_text = None
    close_log_error_text = None
    confirmed = False
    # ONE CONTINUOUS OUTER GUARD, opened before the connection and closed only
    # after the LAST line is printed. Two adjacent guards would leave an
    # uncovered instruction boundary between them.
    try:
        conn = connect(cfg.paths.db_path)
        try:
            # D108 -- THE ENTRY DATE'S NIGHT, read ONCE per invocation (plan
            # A7): ``list_decision_nights`` when a label is needed (the
            # prefill, or a named --decision-candidate), else
            # ``resolve_entry_night``. The classification, its parity gate
            # and the sector are read off THAT night's form night
            # (``entry_form_night_anchors``, the entry form's own reads), so
            # the CLI and the form agree by construction. A raced label read
            # still hands the night back through ``night_out``.
            from swing.metrics.cohort import CohortReadRacedError
            from swing.recommendations.hypothesis_prefill import (
                DECISION_NIGHTS_UNAVAILABLE_TEXT,
                PREFILL_UNAVAILABLE_TEXT,
                list_decision_nights,
            )
            from swing.trades.origin import resolve_entry_night
            from swing.web.view_models.trades import entry_form_night_anchors
            _ticker = ticker.upper()
            _nights: list | None = None
            if hypothesis is None or decision_candidate_id is not None:
                _night_out: list = []
                try:
                    _nights = list_decision_nights(
                        conn, ticker=_ticker, entry_date=entry_date,
                        starting_equity=cfg.account.starting_equity,
                        night_out=_night_out,
                    )
                except CohortReadRacedError:
                    _nights = None
                entry_night = _night_out[0]
            else:
                entry_night = resolve_entry_night(
                    conn, ticker=_ticker, entry_date=entry_date)
            _anchors = entry_form_night_anchors(
                conn, ticker=_ticker, entry_date=entry_date,
                night=entry_night)

            # Phase 5 spec §3.6 ToCToU fix — the chart-pattern cache row is
            # resolved ONCE at command start (entry-surface); the snapshot
            # flows through EntryRequest and record_entry persists it AS-IS.
            # D108: the classification of the pipeline run of the ENTRY
            # DATE's night (the form night), never "the latest pipeline run".
            cp_algo: str | None = None
            cp_conf: float | None = None
            cp_anchor: int | None = None
            cp_evaluated = False
            cls = _anchors.classification
            if cls is not None and cls.pattern in ("flag", "none"):
                cp_algo = cls.pattern
                cp_conf = cls.confidence
                cp_anchor = cls.pipeline_run_id
                cp_evaluated = True

            # Spec §3.7 R1 C1 — CLI parity gate. Symmetric with the form's
            # "Not classified" stub gate (Task 5.3) and the POST handler's
            # 400 refusal (Task 5.4): if the operator passed
            # ``--chart-pattern-operator`` for a ticker without a cached
            # classification (or only a classifier-error row), refuse.
            if chart_pattern_operator is not None and not cp_evaluated:
                raise click.ClickException(
                    f"--chart-pattern-operator requires a cached classification "
                    f"for {_ticker}; ticker is out-of-scope for the pipeline "
                    f"run of the entry date's night. (V1 cached-only; manual "
                    f"fallback deferred to V2.)"
                )

            # D108 (`L-FOLLOW-5`): --decision-candidate names a night,
            # validated against the offer for --entry-date on EVERY arm; the
            # verdict is enforced by `record_entry` (ordinary path). A raced
            # offer read cannot validate the name: the verdict then carries
            # the refusal, so the entry is refused, never written unchecked.
            decision_night = None
            if decision_candidate_id is not None:
                if _nights is None:
                    decision_night = DecisionNightVerdict(
                        refusal=(DECISION_NIGHTS_UNAVAILABLE_TEXT
                                 + " Nothing was recorded; run the command "
                                 "again."),
                        chosen_id=decision_candidate_id)
                else:
                    _named = next(
                        (n for n in _nights
                         if n.candidate_id == decision_candidate_id), None)
                    if _named is None:
                        _offered = ", ".join(
                            str(n.candidate_id) for n in _nights) or "none"
                        raise click.ClickException(ascii_safe(
                            f"--decision-candidate {decision_candidate_id} "
                            f"is not offered for {_ticker} on {entry_date}; "
                            f"offered: {_offered}. Nothing was recorded."))
                    decision_night = _decision_night_verdict(_named)
            elif hypothesis is None:
                # Pre-fill --hypothesis when the operator did NOT pass it
                # (frontend brief §4.3). Empty-string is an explicit override
                # (operator-typed "no label") -> NULL downstream; None means
                # the flag was omitted, the only branch that pre-fills.
                # RULING R1-3-SURFACES item 2: a raced read DEGRADES -- the
                # suggestion is skipped, no verdict is passed (no label was
                # read), and the entry PROCEEDS.
                if _nights is None:
                    click.echo(PREFILL_UNAVAILABLE_TEXT)
                else:
                    # D108: the DEFAULT night of the entry date's read (the
                    # last-word row on the aplus / watch arms; none on the
                    # resting arm), NAMED on the line -- the night THIS read
                    # handed back (Codex R1-6), never a second read.
                    _default = entry_night.default_night
                    _default_night = next(
                        (n for n in _nights if _default is not None
                         and n.candidate_id == _default.candidate_id), None)
                    if _default_night is not None:
                        # D108 R2-1, Branch V (CHARC 20261211T121655Z): the
                        # default night travels as ONE bound night, the
                        # verdict `--decision-candidate <default>` builds, so
                        # its candidate and its label are written together.
                        # Without it the service attached the candidate of
                        # ITS read beside this read's label: two nights in
                        # one row on a same-session race. Not a night the
                        # operator named (RD 20261211T121738Z).
                        decision_night = _decision_night_verdict(
                            _default_night)
                    prefilled = (None if _default_night is None
                                 else _default_night.label)
                    if prefilled is not None:
                        hypothesis = prefilled
                        click.echo(
                            f"Pre-filled --hypothesis: {prefilled} "
                            f"(eval {_default.evaluation_run_id}, session "
                            f"{_default.action_session_date})")
                    elif (entry_night.arm == "resting_fire"
                            and entry_night.fire is not None):
                        # The resting arm records unset unless the operator
                        # names the fire (RD F3 (ii): never the default);
                        # the line names it and the option (`L-FOLLOW-5`).
                        _fire = next(
                            n for n in _nights if n.candidate_id
                            == entry_night.fire.row.candidate_id)
                        click.echo(ascii_safe(
                            f"No --hypothesis pre-filled: the last word for "
                            f"{entry_night.entry_date} (eval "
                            f"{entry_night.last_word.evaluation_run_id}) does "
                            f"not carry {_ticker} as aplus or watch. The fire "
                            f"{_fire.candidate_id} (eval "
                            f"{_fire.evaluation_run_id}, session "
                            f"{_fire.action_session_date}): {_fire.label} is "
                            f"inside the window; pass --decision-candidate "
                            f"{_fire.candidate_id} to name it."))

            # Task 7 sector/industry snapshot, mirroring the entry form (D108:
            # the ticker's row in the entry date's form night; '' when the
            # ticker is absent from it).
            cli_sector = _anchors.sector
            cli_industry = _anchors.industry

            # Phase 7 Sub-B B.8 — convert click-string inputs to EntryRequest
            # value types: yes/no -> int (0|1), tuple -> JSON-list TEXT, path
            # string -> EntryPath enum. Defaults: event/gap risk default to 0
            # (operator must consciously opt in to either risk).
            emotional_state_json = (
                _json.dumps(list(emotional_state)) if emotional_state else None
            )
            req = EntryRequest(
                ticker=ticker.upper(), entry_date=entry_date, entry_price=entry_price,
                shares=shares, initial_stop=initial_stop,
                watchlist_entry_target=watchlist_target,
                watchlist_initial_stop=watchlist_stop,
                notes=notes, rationale=rationale,
                event_ts=_dt.now().isoformat(timespec="seconds"),
                # Canonicalization happens in `record_entry` so non-CLI callers
                # (web routes, scripts) get the same normalization. CLI passes
                # raw user input through unchanged.
                hypothesis_label=hypothesis,
                # Tuition-vs-error (Task 3): persisted AS-IS. None when the flag
                # is omitted (advisory suggestion NOT auto-applied on the CLI);
                # click.Choice already rejects an invalid value (exit 2).
                entry_intent=entry_intent,
                chart_pattern_operator=chart_pattern_operator,
                chart_pattern_algo=cp_algo,
                chart_pattern_algo_confidence=cp_conf,
                chart_pattern_classification_pipeline_run_id=cp_anchor,
                sector=cli_sector,
                industry=cli_industry,
                # D108: the night named by --decision-candidate, or (R2-1,
                # Branch V) the default night the command prefilled the label
                # from, or None (resting / off arm, --hypothesis typed, a
                # raced prefill read).
                decision_night=decision_night,
                # D108 round 1 (RD condition c): the arm of this command's ONE
                # night read; `record_entry` refuses an arm change (ordinary
                # path) exactly as for the web form.
                entry_night_arm=entry_night.arm,
                entry_path=EntryPath(entry_path),
                thesis=thesis,
                why_now=why_now,
                invalidation_condition=invalidation,
                expected_scenario=expected_scenario,
                premortem_technical=premortem_technical,
                premortem_market_sector=premortem_market_sector,
                premortem_execution=premortem_execution,
                premortem_additional=premortem_additional,
                event_risk_present=1 if event_risk == "yes" else 0,
                event_handling=event_handling,
                event_type=event_type,
                event_date=event_date,
                gap_risk_present=1 if gap_risk == "yes" else 0,
                gap_risk_handling=gap_risk_handling,
                emotional_state_pre_trade=emotional_state_json,
                market_regime=market_regime,
                catalyst=catalyst,
                catalyst_other_description=catalyst_other_description,
                manual_entry_confidence=manual_entry_confidence,
            )
            try:
                result = record_entry(
                    conn, req,
                    soft_warn=cfg.position_limits.soft_warn_open,
                    hard_cap=cfg.position_limits.hard_cap_open,
                    force=force,
                    # 22-A: the ONE signature change in the arc. Without `cfg` the
                    # resolver declines `no_config` and the latch mechanism is
                    # unreachable from this surface -- silently, because every
                    # persisted value stays valid.
                    cfg=cfg,
                )
            except MissingPreTradeFieldsException as exc:
                # B.8: structured-exception → click.UsageError mapping.
                # Source-of-truth for required fields lives in
                # swing.trades.state.OPERATION_REQUIRED_FIELDS; this layer
                # only translates field names back to operator-facing flags.
                flag_map = {
                    "thesis": "--thesis",
                    "why_now": "--why-now",
                    "invalidation_condition": "--invalidation",
                    "expected_scenario": "--expected-scenario",
                    "premortem_technical": "--premortem-technical",
                    "premortem_market_sector": "--premortem-market-sector",
                    "premortem_execution": "--premortem-execution",
                    "emotional_state_pre_trade": "--emotional-state (one or more)",
                    "market_regime": "--market-regime",
                    "catalyst": "--catalyst",
                    "manual_entry_confidence": "--manual-entry-confidence",
                    "event_handling": "--event-handling",
                    "event_type": "--event-type",
                    "event_date": "--event-date",
                    "gap_risk_handling": "--gap-risk-handling",
                    "catalyst_other_description": "--catalyst-other-description",
                }
                flags = [
                    flag_map.get(f, f"--{f.replace('_', '-')}")
                    for f in exc.missing_fields
                ]
                raise click.UsageError(
                    f"Missing required pre-trade fields: {', '.join(flags)}"
                ) from exc
            except (SoftWarnError, HardCapError, DuplicateOpenPositionError) as exc:
                raise click.ClickException(ascii_safe(str(exc))) from exc
            except DecisionNightRefusedError as exc:
                # D108: the named night's refusal, or (round 1) the arm
                # change, enforced by `record_entry` (not a ValueError, so
                # mapped here; no CLI path raised it before D108). Nothing was
                # written.
                if exc.text:
                    _refusal_text = exc.text
                elif decision_candidate_id is not None:
                    _refusal_text = (
                        f"--decision-candidate {decision_candidate_id} is no "
                        f"longer offered for {ticker.upper()} on "
                        f"{entry_date} (a run completed between the check "
                        "and the write). Nothing was recorded.")
                else:
                    _refusal_text = (
                        f"The decision night for {ticker.upper()} on "
                        f"{entry_date} changed between the check and the "
                        "write (a run completed), so the night this command "
                        "read is not the night the entry would be recorded "
                        "against. Nothing was recorded; run the command "
                        "again.")
                raise click.ClickException(ascii_safe(_refusal_text)) from exc
        finally:
            # THE DURABILITY BOUNDARY IS THE BINDING OF `result`. Before the
            # durable fact exists an error is the honest answer, so
            # `result is None` RE-RAISES (a typed refusal in flight is kept
            # and the close failure chained to it, 22-F T-F11 below). After
            # it exists, an error is a wrong answer in the expensive
            # direction.
            #
            # 22-F T-F11 (C2-22, S-R8 = RULING R8): the exception IN FLIGHT
            # (if any) is read BEFORE the close, so what `close()` does
            # internally cannot change which refusal is named below.
            _in_flight = _sys.exc_info()[1]
            try:
                conn.close()
            except BaseException as exc:  # noqa: BLE001 -- the CLASS
                if result is None:
                    # A TYPED REFUSAL SURVIVES A CLOSE FAILURE: raise it with
                    # the close error NAMED and CHAINED, never let the close
                    # exception mask it (RULING R8's shape, as `trade
                    # assign-intent` does).  Nothing is durable on this
                    # branch.  Any other in-flight error keeps today's
                    # behaviour (the close error, the original as context).
                    if isinstance(_in_flight, click.ClickException):
                        if not isinstance(exc, Exception):
                            # 22-F B-2 (CHARC): an INTERRUPT at the close is
                            # the operator's stop signal -- never retyped.
                            # ONE record names both, and the interrupt is
                            # raised `from` the refusal (its text survives
                            # in the chain).
                            from swing.trades.entry import log_contained_note
                            log_contained_note(
                                _pe_backfill_logging.getLogger(__name__), exc,
                                "22-F: a refusal is pending (%s) and an "
                                "INTERRUPT arrived while CLOSING the database "
                                "connection (%s); the interrupt is re-raised, "
                                "chained from the refusal.",
                                ascii_safe(_in_flight.format_message()),
                                safe_text(exc))
                            raise exc from _in_flight
                        raise click.ClickException(
                            f"{ascii_safe(_in_flight.format_message())}; "
                            f"the connection close also failed: "
                            f"{safe_text(exc)}"
                        ) from exc
                    raise
                # AND IT IS RECORDED DURABLY, NOT ONLY PRINTED (Codex
                # A3-AR-05): CLI output is not retained, so without this the
                # close failure left no durable trace anywhere.
                #
                # Rendered ONCE, before logging, and the logger is given the
                # STRING (Codex A3R4-05): handing the exception OBJECT to a
                # formatting handler lets a hostile `__str__` mutate it, so
                # the warning built from it afterwards would describe a
                # failure other than the one caught.
                close_error_text = safe_text(exc)
                _close_log_error = log_contained(
                    _pe_backfill_logging.getLogger(__name__),
                    "22-A3: trade %s IS DURABLE and CLOSING the database "
                    "connection afterwards RAISED (%s); the ledger is "
                    "unaffected and the command still exits 0.",
                    result.trade_id, close_error_text)
                if _close_log_error is not None:
                    close_log_error_text = safe_text(_close_log_error)

        # ---- POST-DURABILITY OUTPUT, INSIDE THE SAME OUTER TRY ----
        #
        # **THE FIELD FINALLY HAS A READER.** `post_commit_warnings` carries
        # what went wrong AFTER the entry became durable, so it is a caveat ON
        # a success: stderr, and the EXIT CODE IS NOT TOUCHED. The exit status
        # is a statement about the ledger and the ledger has the row; a
        # non-zero exit here would be the failure-conversion this arc closes,
        # reintroduced at the shell.
        #
        # **`ascii_safe` WRAPS THE WHOLE CONSTRUCTED LINE, NOT SELECTED
        # FIELDS.** `--ticker` is unrestricted text and `.upper()` does not
        # make it ASCII, so a non-ASCII TICKER reaches these lines just as a
        # non-ASCII warning does -- and Windows cp1252 stdout raises on either
        # (CLAUDE.md; pytest's `capsys` hides it). Coercing the warning but
        # not the line around it is a half-fix.
        #
        # THE CLOSE WARNING IS OBSERVATION-ONLY: it says the close RAISED,
        # never that the connection "could not be closed" -- `close()` can
        # TAKE EFFECT and then raise, and a cleanup warning that is WRONG
        # about the state teaches an operator to distrust the right ones.
        # The same boundary normalisation the route helper does (Codex
        # A3R4-04): `post_commit_warnings` is an unconstrained public
        # dataclass field, and a tuple SUBCLASS can raise from `__iter__`.
        _raw = result.post_commit_warnings
        if isinstance(_raw, str):
            # A `str` is ONE warning, not one per character (Codex A3R5-04).
            post_commit_warnings = (_raw,)
        else:
            try:
                post_commit_warnings = tuple(
                    list(tuple.__iter__(_raw)) if type(_raw) is tuple
                    else list(_raw))
            except BaseException:  # noqa: BLE001 -- the CLASS
                post_commit_warnings = (
                    "<the post-commit warnings could not be read>",)
        if close_error_text is not None:
            post_commit_warnings = post_commit_warnings + (
                f"the entry is DURABLE (trade {result.trade_id}) and CLOSING "
                f"the database connection afterwards RAISED "
                f"({close_error_text}); the ledger is unaffected.",)
        if close_log_error_text is not None:
            post_commit_warnings = post_commit_warnings + (
                f"the ERROR log for the close failure above could not be "
                f"emitted cleanly -- a logging handler RAISED "
                f"({close_log_error_text}). Some sinks may have "
                f"received the record and some may not; the ledger is "
                f"unaffected.",)
        # EVERY LINE IS ATTEMPTED (Codex A3-AR-02): a failed stderr warning
        # must not suppress the stdout confirmation that a durable
        # money-bearing row exists.
        # **COERCE BEFORE INTERPOLATION** (Codex A3R3-06). An f-string calls
        # `__format__` on its operands, which a `str` SUBCLASS may override to
        # RAISE -- so wrapping the constructed line in `ascii_safe` cannot
        # contain the construction, and the exception escaped into the outer
        # handler where the offending warning AND every later one were lost.
        # `ascii_safe` is total and goes through the base slots, so coercing
        # each operand FIRST and concatenating exact `str`s is.
        _ticker_txt = ascii_safe(ticker)
        for post_commit_warning in post_commit_warnings:
            _echo_either_sink(
                "WARN (post-commit): " + ascii_safe(post_commit_warning),
                prefer_err=True)
        if result.warning:
            _echo_either_sink(
                "WARN: " + ascii_safe(result.warning), prefer_err=True)
        if result.watchlist_archived:
            _echo_either_sink(
                "Watchlist row for " + _ticker_txt
                + " archived (reason: entered)")
        confirmed = _echo_either_sink(ascii_safe(
            "Trade id " + safe_text(result.trade_id) + ": " + _ticker_txt
            + " " + safe_text(shares) + " sh @ "
            + f"${entry_price:.2f}, stop ${initial_stop:.2f}"))
    except BaseException:  # noqa: BLE001 -- the CLASS
        if result is None:
            raise
        # **ONE LAST CONTAINED ATTEMPT AT THE CONFIRMATION** (Codex A3R2-01).
        # Returning here on a bound `result` used to mean that an exception
        # arriving anywhere in the output block -- an interrupt between two
        # statements, with BOTH SINKS PERFECTLY USABLE -- exited 0 having
        # printed nothing at all. That is not the declared "nowhere left to
        # write" case; it is the arc's own failure mode (a durable entry the
        # operator is never told about, which is the retry direction) reached
        # through the arc's own guard.
        # **AT LEAST ONCE, NOT EXACTLY ONCE, AND THE CONTRACT SAYS SO**
        # (Codex A3R5-06). `confirmed` is bound AFTER the helper returns, so
        # an asynchronous exception delivered in that return-to-store window
        # leaves it False over a line that was actually written, and the
        # operator sees the confirmation twice. There is no caller-only exact
        # fix -- it is the CALL-to-STORE window again -- and a duplicated
        # "your trade exists" is harmless in the direction that matters,
        # whereas its absence is the retry direction.
        if not confirmed:
            _line = ascii_safe(
                "Trade id " + safe_text(result.trade_id) + ": "
                + ascii_safe(ticker) + " " + safe_text(shares) + " sh @ "
                + f"${entry_price:.2f}, stop ${initial_stop:.2f}")
            _echo_either_sink(_line)
        # DURABLE. `click.echo` can raise `BrokenPipeError`
        # (`swing trade entry | head`) or any other output error, and an
        # uncontained failure here would leave a durable entry exiting
        # NON-ZERO with no confirmation -- this arc's own failure mode, at the
        # last statement. What the containment costs: there is nowhere left to
        # write, so the exit code becomes the only remaining signal, which is
        # exactly why it must be the TRUE one.
        return


def _echo_either_sink(text: str, *, prefer_err: bool = False) -> bool:
    """Attempt one line on the preferred sink, then on the OTHER one.

    **STDOUT AND STDERR ARE INDEPENDENT, AND THAT CUTS BOTH WAYS** (Codex
    A3R3-01 and A3R3-05).  Per-line containment stopped one failed write from
    suppressing the rest -- but each line was still attempted on exactly ONE
    sink, so a broken stdout silently swallowed the durability confirmation
    while stderr was perfectly usable, and a broken stderr silently swallowed
    every post-commit warning.  Neither is the declared "every sink is gone"
    case, and the first is the retry/double-entry direction this arc exists
    to close.

    The point is that the operator LEARNS the fact, not which stream carries
    it.
    """
    if _echo_contained(text, err=prefer_err):
        return True
    return _echo_contained(text, err=not prefer_err)


def _echo_contained(text: str, *, err: bool = False) -> bool:
    """ONE output attempt, contained. Returns whether it succeeded.

    **PER-LINE, NOT PER-BLOCK** (Codex A3-AR-02).  The post-durability output
    block used to sit inside a single guard, so the FIRST failing write
    skipped every later one -- and the accepted-limitation argument for that
    ("there is nowhere left to write") is FALSE, because stdout and stderr are
    INDEPENDENT: a closed stderr made the first post-commit warning fail while
    stdout was still perfectly usable, and the durable entry's confirmation
    line was then never even attempted.  Each line now gets its own attempt,
    so a broken stderr cannot suppress the stdout confirmation that a
    money-bearing row exists.

    The text arrives ALREADY ASCII-coerced (`ascii_safe` is total), so the
    only thing this can contain is the write itself.
    """
    try:
        click.echo(text, err=err)
    except BaseException:  # noqa: BLE001 -- the CLASS, not a roster
        return False
    return True


def _close_after_writes(
    conn, *, durable: bool, pending_refusal: click.ClickException | None,
    recorded: str | None = None,
) -> None:
    """22-F T-G0 (F4): close a root's connection after its writes -- S-B02
    exactly (RULING B item 2, the `trade review` shape).

    * NOTHING durable and NO refusal -> a bare ``conn.close()``: a close
      failure propagates as it always has (the one interrupt case is below).
    * A REFUSAL in flight -> S-R8 (RULING R8): the refusal text SURVIVES a
      close failure, named and CHAINED from the close error, never replaced
      by it.  A named refusal wins even when an earlier write was durable.
    * DURABLE and no refusal -> the close failure is contained: one ERROR
      record, a ``WARN: the write IS recorded; ...`` line through the
      contained sinks, and a NORMAL return (the root exits 0 -- the ledger
      has the row, and a failure exit would invite a retry against it, D68).
      If the ERROR record's logging SINK raised an interrupt
      (``log_contained`` returns it), the WARN lines still print and the
      interrupt is then raised ``from`` the close error (R3-01, CHARC).

    An INTERRUPT at the close (a BaseException that is not an Exception:
    KeyboardInterrupt, SystemExit, GeneratorExit) is the operator's STOP
    SIGNAL -- never swallowed, never retyped (STOP-6, CHARC).  The three
    branches above are for an ``Exception``; for an interrupt:

    * A REFUSAL in flight -> one contained record naming the refusal text and
      the interrupt, then the interrupt itself is raised ``from`` the refusal.
    * DURABLE and no refusal -> the ERROR record and the ``WARN: the write IS
      recorded; ...`` line (the durable fact is still stated), then the
      interrupt is re-raised BARE (click turns it into its own ``Aborted!``)
      -- or, when a non-refusal error was already IN FLIGHT at entry (the
      helper called from a ``finally``; ``sys.exc_info()`` read once), the
      ONE record names both and the interrupt is raised ``from`` that error
      (item 4, CHARC).
    * NOTHING durable and NO refusal -> the bare close: it propagates -- or,
      when a non-refusal error was already IN FLIGHT at entry, the ONE
      record names both and the interrupt is raised ``from`` that error
      (B-1, CHARC).  An ordinary close ``Exception`` on this branch keeps
      the bare propagation.

    ``durable`` is bound by the CALLER at each writer's OWN return, never
    cached earlier.  ``recorded`` (optional) names the durable write in the
    WARN line and the ERROR record, for a root whose retry would append a
    second row the operator must be able to find (``swing eval``, STOP-5).
    ``cli_schwab.py``/``cli_config.py`` import this at function scope (no
    module-level cycle).
    """
    # 22-F item 4 (CHARC, Round 3): the exception IN FLIGHT, read ONCE at
    # entry (inside a caller's `finally` during propagation this is the
    # propagating error; `None` otherwise), before `close()` can change it.
    in_flight = _sys.exc_info()[1]
    if pending_refusal is None and not durable:
        try:
            conn.close()
        except Exception:  # noqa: BLE001 -- the bare propagation, unchanged
            raise
        except BaseException as interrupt:
            # 22-F B-1 (CHARC): an interrupt with a non-refusal error IN
            # FLIGHT is recorded (ONE record naming both) and raised `from`
            # that error -- implicit `__context__` is not a record.  Nothing
            # in flight -> the bare re-raise, unchanged.
            if in_flight is None:
                raise
            from swing.trades.entry import log_contained_note, safe_text
            log_contained_note(
                _pe_backfill_logging.getLogger(__name__), interrupt,
                "22-F: an INTERRUPT arrived while CLOSING the database "
                "connection (%s) while an error was already in flight (%s); "
                "the interrupt is re-raised, chained from the in-flight "
                "error.",
                safe_text(interrupt), safe_text(in_flight))
            raise interrupt from in_flight
        return
    try:
        conn.close()
    except Exception as close_exc:  # noqa: BLE001 -- the CLASS
        from swing.trades.entry import ascii_safe, log_contained, safe_text
        if pending_refusal is not None:
            raise click.ClickException(
                f"{ascii_safe(pending_refusal.format_message())}; the "
                f"connection close also failed: {safe_text(close_exc)}"
            ) from close_exc
        close_error_text = safe_text(close_exc)
        recorded_text = (
            "" if recorded is None else f" -- the recorded write: {recorded}")
        _log_error = log_contained(
            _pe_backfill_logging.getLogger(__name__),
            "22-F: a write IS recorded and CLOSING the database connection "
            "afterwards RAISED (%s); the ledger is unaffected.%s",
            close_error_text, recorded_text)
        _echo_either_sink(ascii_safe(
            "WARN: the write IS recorded; the connection close failed: "
            + close_error_text + recorded_text), prefer_err=True)
        if _log_error is not None:
            _echo_either_sink(ascii_safe(
                "WARN: the ERROR log for the close failure above could not be "
                "emitted cleanly -- a logging handler RAISED ("
                + safe_text(_log_error) + "); the ledger is unaffected."),
                prefer_err=True)
            if not isinstance(_log_error, Exception):
                # 22-F R3-01 (CHARC): the SINK returned the operator's
                # interrupt -- the stop signal one layer down.  The WARN
                # work above has run; it is raised, chained from the close
                # error, never left as WARN text and a normal return.
                raise _log_error from close_exc
    except BaseException as interrupt:
        # 22-F STOP-6 (CHARC): the non-Exception remainder is the operator's
        # stop signal -- contain Exception, re-raise the rest.  A sink
        # failure travels as a NOTE on the interrupt (`log_contained_note`).
        from swing.trades.entry import ascii_safe, log_contained_note, safe_text
        interrupt_text = safe_text(interrupt)
        if pending_refusal is not None:
            log_contained_note(
                _pe_backfill_logging.getLogger(__name__), interrupt,
                "22-F: a refusal is pending (%s) and an INTERRUPT arrived "
                "while CLOSING the database connection (%s); the interrupt is "
                "re-raised, chained from the refusal.",
                ascii_safe(pending_refusal.format_message()), interrupt_text)
            raise interrupt from pending_refusal
        recorded_text = (
            "" if recorded is None else f" -- the recorded write: {recorded}")
        if in_flight is not None:
            # 22-F item 4 (CHARC): a non-refusal error was already
            # propagating.  ONE record names BOTH, and the interrupt is
            # raised `from` it -- the in-flight error's record is never
            # replaced (implicit `__context__` is not logged).
            log_contained_note(
                _pe_backfill_logging.getLogger(__name__), interrupt,
                "22-F: a write IS recorded and an INTERRUPT arrived while "
                "CLOSING the database connection afterwards (%s) while an "
                "error was already in flight (%s); the ledger is unaffected; "
                "the interrupt is re-raised, chained from the in-flight "
                "error.%s",
                interrupt_text, safe_text(in_flight), recorded_text)
        else:
            log_contained_note(
                _pe_backfill_logging.getLogger(__name__), interrupt,
                "22-F: a write IS recorded and an INTERRUPT arrived while "
                "CLOSING the database connection afterwards (%s); the ledger "
                "is unaffected; the interrupt is re-raised.%s",
                interrupt_text, recorded_text)
        _echo_either_sink(ascii_safe(
            "WARN: the write IS recorded; the connection close was "
            "interrupted: " + interrupt_text + recorded_text), prefer_err=True)
        if in_flight is not None:
            raise interrupt from in_flight
        raise


@trade_group.command("exit")
@click.option("--trade-id", type=int, required=True)
@click.option("--exit-date", required=True)
@click.option("--exit-price", type=float, required=True)
@click.option("--shares", type=int, required=True)
@click.option("--reason", type=click.Choice(
    ["stop-hit", "target", "manual", "time-stop", "weather", "partial", "other"]
), required=True)
@click.option("--notes", default=None)
@click.option(
    "--confirm-duplicate", "confirm_duplicate", type=int, multiple=True,
    help="Record even though these anonymous recorded fill ids match the "
         "exit's date, price and shares.")
@click.pass_context
def trade_exit_cmd(ctx, trade_id, exit_date, exit_price, shares, reason, notes,
                   confirm_duplicate):
    """Record a trade exit (full or partial).

    ``trade_events.rationale`` is derived server-side from ``--reason``;
    use ``--notes`` for free-form context.

    D79 (RD K5c; orchestrator K5): an exit whose date, price and shares match
    an ANONYMOUS recorded fill on the trade (one naming no broker order) is
    asked about and NOT recorded; re-run with ``--confirm-duplicate <id>``
    for each printed fill id to record it anyway. The confirmation binds to
    the printed ids, the CLI form of a flag identity.
    """
    from datetime import datetime as _dt

    from swing.data.db import connect
    from swing.trades.entry import ascii_safe
    from swing.trades.exit import ExitReason, ExitRequest, record_exit
    from swing.trades.exit_auto_fill import (
        _VALUE_TUPLE_TEXT,
        anonymous_fill_matches,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `record_exit`'s OWN
    # return (its transaction has committed by then); `pending_refusal` is
    # whichever typed refusal (`ClickException`) is in flight, so a close
    # failure cannot replace it.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        reason_enum = ExitReason(reason)
        req = ExitRequest(
            trade_id=trade_id, exit_date=exit_date, exit_price=exit_price,
            shares=shares, reason=reason_enum,
            notes=notes, rationale=reason_enum.value,
            event_ts=_dt.now().isoformat(timespec="seconds"),
        )
        # D79 (RD K5c): the anonymous (c) value-tuple question, the one the
        # CLI can be asked (it carries no Schwab envelope, so it can submit
        # no order id -- AL-8). A READ on this connection with no
        # transaction open, so ``record_exit``'s caller-held check is
        # satisfied. The refusal reaches ``pending_refusal`` through the
        # ``except click.ClickException`` below.
        matches = anonymous_fill_matches(
            conn, trade_id=trade_id, exit_date=req.exit_date[:10],
            exit_price=exit_price, shares=shares)
        if {m.fill_id for m in matches} - set(confirm_duplicate):
            for m in matches:
                click.echo(ascii_safe(_VALUE_TUPLE_TEXT.format(
                    fill_id=m.fill_id, date=m.date, price=m.price,
                    qty=m.quantity)))
            raise click.ClickException(
                "possible duplicate of the recorded fill(s) above; nothing "
                "was recorded. Re-run with --confirm-duplicate <id> for each "
                "id to record it anyway.")
        try:
            result = record_exit(conn, req)
        except ValueError as exc:
            # 22-F C1-02: a service refusal (`InvalidStateTransition` is a
            # `ValueError`) is the operator's typed error, not a traceback.
            raise click.ClickException(ascii_safe(str(exc))) from exc
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    closed = " (FULL CLOSE)" if result.fully_closed else ""
    click.echo(
        f"Exit {result.exit_id}: ${result.realized_pnl:+.2f} "
        f"({result.r_multiple:+.2f}R){closed}"
    )
    if result.fully_closed:
        from swing.trades.review import soft_warn_review_due_message
        click.echo(soft_warn_review_due_message(cfg.review.review_window_days))


@trade_group.command("list")
@click.option("--all", "show_all", is_flag=True, help="Include closed trades")
@click.pass_context
def trade_list_cmd(ctx, show_all):
    """List open (or all) trades."""
    from collections import defaultdict

    from swing.data.db import connect
    from swing.data.repos.trades import (
        list_closed_trades,
        list_open_trades,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        trades = list_open_trades(conn)
        if show_all:
            trades = trades + list_closed_trades(conn)
        # Group exits by trade to compute remaining shares — matches the
        # web dashboard's `remaining = initial_shares - sum(exits.shares)`
        # pattern so both surfaces agree.
        exits_by_trade: dict[int, list] = defaultdict(list)
        for e in _list_all_exitshape_via_fills(conn):
            exits_by_trade[e.trade_id].append(e)
    finally:
        conn.close()
    if not trades:
        click.echo("(no trades)")
        return
    click.echo(
        f"{'ID':>4} {'Ticker':<6} {'Date':<10} {'Entry':>8} "
        f"{'Stop':>8} {'Sh':>4} {'State':<14}"
    )
    for t in trades:
        remaining = t.initial_shares - sum(
            e.shares for e in exits_by_trade.get(t.id or 0, [])
        )
        click.echo(
            f"{t.id or 0:>4} {t.ticker:<6} {t.entry_date:<10} "
            f"${t.entry_price:>6.2f} ${t.current_stop:>6.2f} {remaining:>4} {t.state:<14}"
        )


@trade_group.command("stop-adjust")
@click.option("--trade-id", type=int, required=True)
@click.option("--new-stop", type=float, required=True)
@click.option("--rationale", required=True,
              type=click.Choice([
                  "breakeven", "trail-10ma", "trail-20ma", "weather-tighten",
                  "manual-trail", "news", "other",
              ]),
              help="Stop-adjust rationale (closed taxonomy). "
                   "'other' requires --notes.")
@click.option("--notes", default=None)
@click.option("--force", is_flag=True, help="Allow lowering the stop")
@click.pass_context
def trade_stop_adjust_cmd(ctx, trade_id, new_stop, rationale, notes, force):
    """Adjust the stop on an open trade. Refuses to lower without --force."""
    from datetime import datetime as _dt

    from swing.data.db import connect
    from swing.trades.entry import ascii_safe
    from swing.trades.stop_adjust import StopAdjustRequest, StopRegressionError, adjust_stop

    # T5: --notes required when --rationale=other (parity with web form).
    if rationale == "other" and not (notes and notes.strip()):
        raise click.ClickException("--notes required when --rationale=other")

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `adjust_stop`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        try:
            wrote = adjust_stop(conn, StopAdjustRequest(
                trade_id=trade_id, new_stop=new_stop, rationale=rationale,
                notes=notes,
                event_ts=_dt.now().isoformat(timespec="seconds"), force=force,
            ))
        except StopRegressionError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        except ValueError as exc:
            # 22-F C1-03: `adjust_stop`'s not-found / not-active refusals.
            # `StopRegressionError` is an `Exception`, not a `ValueError`, so
            # the two clauses are disjoint.
            raise click.ClickException(ascii_safe(str(exc))) from exc
        # 22-F R1-05 (CHARC): bound from what the writer REPORTS -- the
        # equal-stop no-op wrote nothing.
        durable = wrote
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    click.echo(f"Trade {trade_id} stop -> ${new_stop:.2f}")


@trade_group.command("advisory")
@click.option("--trade-id", type=int, required=True)
@click.option("--current-price", type=float, required=True)
@click.option("--sma10", type=float, default=None)
@click.option("--sma20", type=float, default=None)
@click.option("--sma50", type=float, default=None)
@click.option("--previous-close", type=float, default=None)
@click.option("--adr-pct", type=float, default=None,
              help="trailing ~20-bar ADR%; drives §4.D parabolic_trim")
@click.option(
    "--maturity-stage",
    type=click.Choice(
        ["pre_+1.5R", "+1.5R_to_+2R", ">=+2R_trail_eligible"],
        case_sensitive=True,
    ),
    default=None,
    help=("Phase 8 daily-management maturity stage; drives §4.A.bis "
          "maturity_stage_trail_ma_hint advisory. Omit to skip the hint."),
)
@click.option("--weather", default="Bullish")
@click.option("--as-of-date", default=None, help="default: today")
@click.pass_context
def trade_advisory_cmd(ctx, trade_id, current_price, sma10, sma20, sma50,
                        previous_close, adr_pct, maturity_stage, weather,
                        as_of_date):
    """Print stop-advisory suggestions for an open trade."""
    from datetime import date as _date

    from swing.data.db import connect
    from swing.data.repos.fills import list_fills_for_trade
    from swing.data.repos.trades import get_trade
    from swing.trades.advisory import AdvisoryContext, compute_all_suggestions

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        trade = get_trade(conn, trade_id)
        if trade is None:
            raise click.ClickException(f"trade {trade_id} not found")
        # 3e.8 Bundle 2 — load fills to derive has_been_trimmed so the new
        # §4.B trim_into_strength rule suppresses correctly on trades that
        # already have a non-entry fill. Same predicate as the web/pipeline
        # surfaces.
        fills = list_fills_for_trade(conn, trade_id)
    finally:
        conn.close()
    has_been_trimmed = any(f.action != "entry" for f in fills)
    asof = as_of_date or _date.today().isoformat()
    ctx_a = AdvisoryContext(
        as_of_date=asof, current_price=current_price,
        sma10=sma10, sma20=sma20,
        sma50=sma50, previous_close=previous_close,
        weather_status=weather,
        config=cfg.stop_advisory,
        adr_pct=adr_pct,
        has_been_trimmed=has_been_trimmed,
        maturity_stage=maturity_stage,
    )
    sugs = compute_all_suggestions(trade, ctx_a)
    if not sugs:
        click.echo("(no advisories)")
        return
    for s in sugs:
        click.echo(f"  [{s.rule}] {s.message}")


@trade_group.command("analyze")
@click.argument("trade_id", type=int)
@click.pass_context
def trade_analyze_cmd(ctx, trade_id):
    """Per-trade retrospective: recommendation context + criteria + deviations.

    Reads only — composes from production tables (trades, exits, candidates,
    candidate_criteria, evaluation_runs). Manually-sourced trades render with
    a sentinel and skip the deviations section. See
    `docs/trade-analyze-cli-brief.md` for the schema joins this command
    automates.
    """
    from swing.data.db import connect
    from swing.journal.analyze import analyze_trade
    from swing.trades.entry import ascii_safe

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        # Connection-level write guard on top of the analyze function's
        # behavioral discipline: PRAGMA query_only=ON makes SQLite refuse any
        # INSERT/UPDATE/DELETE/DDL on THIS CONNECTION for its lifetime. It
        # does not open the underlying file read-only — concurrent writers on
        # other connections (e.g. the pipeline) are unaffected — but it does
        # prevent a future bug in the compute path from mutating the
        # production DB through this command. Chosen over URI ?mode=ro to
        # preserve the standard `connect()` schema-version check path.
        conn.execute("PRAGMA query_only = ON")
        try:
            a = analyze_trade(conn, trade_id)
        except ValueError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
    finally:
        conn.close()

    for line in _render_trade_analysis(a):
        click.echo(line)


def _fmt_optional_money(value: float | None) -> str:
    return f"${value:.2f}" if value is not None else "n/a"


def _fmt_optional_pct(value: float | None) -> str:
    return f"{value * 100:.1f}%" if value is not None else "n/a"


def _render_trade_analysis(a) -> list[str]:
    """Render `TradeAnalysis` as scannable text. Returns lines (no trailing
    newlines); CLI emits each via `click.echo`. Pure function — easy to test
    independently of click."""
    from swing.journal.analyze import TradeAnalysis  # local for cycle-free imports
    assert isinstance(a, TradeAnalysis)

    lines: list[str] = []
    header = f"TRADE #{a.trade_id} — {a.ticker}"
    lines.append(header)
    lines.append("=" * len(header))
    lines.append(f"Status: {a.state}")
    lines.append(
        f"Entry: {a.entry_date} @ ${a.entry_price:.2f} × "
        f"{a.initial_shares} sh"
    )
    lines.append(
        f"Initial stop: ${a.initial_stop:.2f}     "
        f"Current stop: ${a.current_stop:.2f}"
    )
    lines.append(f"Hypothesis: {a.hypothesis_label or '(none)'}")
    from swing.trades.intent import NULL_ENTRY_INTENT_LABEL, entry_intent_label
    lines.append(
        f"Intent: {entry_intent_label(a.entry_intent) or NULL_ENTRY_INTENT_LABEL}")
    lines.append(f"Notes: {a.notes or '(none)'}")
    lines.append("")

    # Recommendations section
    if a.recommendations:
        lines.append(f"RECOMMENDATIONS ({len(a.recommendations)})")
        lines.append("-" * 21)
        for rec in a.recommendations:
            lines.append(
                f"[{rec.eval_run_id}] {rec.eval_run_action_session_date} — "
                f"bucket={rec.bucket}"
            )
            lines.append(
                f"  pivot={_fmt_optional_money(rec.pivot)}  "
                f"rec_stop={_fmt_optional_money(rec.initial_stop)}  "
                f"close={_fmt_optional_money(rec.close_at_eval)}"
            )
            rs_rank_disp = rec.rs_rank if rec.rs_rank is not None else "n/a"
            rs_excess_disp = (
                _fmt_optional_pct(rec.rs_return_12w_vs_spy)
                if rec.rs_return_12w_vs_spy is not None else "n/a"
            )
            lines.append(
                f"  rs_rank={rs_rank_disp}  rs_vs_spy={rs_excess_disp}"
            )
            failed = [c for c in rec.criteria if c.result == "fail"]
            passed = [c for c in rec.criteria if c.result == "pass"]
            na = [c for c in rec.criteria if c.result == "na"]
            if failed:
                lines.append(f"  Failed criteria ({len(failed)}):")
                for c in failed:
                    val = c.value if c.value is not None else ""
                    rule = f"  ({c.rule})" if c.rule else ""
                    lines.append(
                        f"    {c.layer}/{c.criterion_name}: {val}{rule}"
                    )
            if na:
                # Surface na criteria so an operator auditing the recommendation
                # can tell when criteria were skipped vs. evaluated. Hiding na
                # would let "all 8 trend_template pass" mask a layer that was
                # only partially evaluated.
                lines.append(f"  N/A criteria ({len(na)}):")
                for c in na:
                    val = c.value if c.value is not None else ""
                    rule = f"  ({c.rule})" if c.rule else ""
                    lines.append(
                        f"    {c.layer}/{c.criterion_name}: {val}{rule}"
                    )
            if passed:
                # Group counts by layer for the all-passed summary.
                from collections import Counter
                layer_counts = Counter(c.layer for c in passed)
                summary = "; ".join(
                    f"{layer}: {count}"
                    for layer, count in sorted(layer_counts.items())
                )
                lines.append(f"  All passed by layer — {summary}")
        lines.append("")
    else:
        lines.append("RECOMMENDATIONS (0)")
        lines.append("-" * 21)
        lines.append(
            "  MANUALLY-SOURCED — no production recommendation in DB before "
            "entry_date"
        )
        lines.append("")

    # Exits section
    if a.exits:
        lines.append(f"EXITS ({len(a.exits)})")
        lines.append("-" * 8)
        for ex in a.exits:
            lines.append(
                f"  {ex.exit_date}: {ex.shares} sh @ ${ex.exit_price:.2f}  "
                f"reason={ex.reason}  "
                f"pnl=${ex.realized_pnl:+.2f}  R={ex.r_multiple:+.2f}"
            )
        lines.append("")
    else:
        lines.append("EXITS (0)")
        lines.append("-" * 8)
        lines.append("  (no exits yet — trade still open)")
        lines.append("")

    # Deviations section — only when at least one usable rec exists
    if a.recommendations:
        lines.append("DEVIATIONS (vs latest pre-entry recommendation)")
        lines.append("-" * 47)
        days = a.days_rec_to_entry
        if days is None:
            days_disp = "n/a"
        elif days < 0:
            # Action-session-after-entry indicates a forward-looking
            # recommendation captured before its target session, which is
            # unusual enough to label rather than print as a raw negative.
            days_disp = f"{days} (rec action_session is AFTER entry — unusual)"
        else:
            days_disp = str(days)
        lines.append(f"  Days from rec to entry: {days_disp}")
        lines.append(
            f"  Entry % above pivot: {_fmt_optional_pct(a.pct_above_pivot)}"
        )
        lines.append(
            f"  Stop deviation vs recommended: "
            f"{_fmt_optional_pct(a.stop_dev_pct)}"
        )
        lines.append("")

    # Outcomes section
    lines.append("OUTCOMES")
    lines.append("-" * 8)
    lines.append(f"  Realized P&L total: ${a.realized_pnl_total:+.2f}")
    if a.r_multiple_avg is not None:
        lines.append(
            f"  R-multiple (shares-weighted): {a.r_multiple_avg:+.2f}"
        )
    else:
        lines.append("  R-multiple (shares-weighted): n/a (no exits)")
    # Hold duration: branch on trade status so a partial exit on an open
    # trade doesn't get reported as "entry to last exit" (the position is
    # still live). Adversarial review R2 M2.
    from datetime import date as _date
    if a.exits and a.status == "closed":
        try:
            entry_d = _date.fromisoformat(a.entry_date)
            last_exit_d = max(
                _date.fromisoformat(e.exit_date) for e in a.exits
            )
            hold_days = (last_exit_d - entry_d).days
            lines.append(
                f"  Hold duration: {hold_days} days (entry to last exit)"
            )
        except ValueError:
            lines.append("  Hold duration: n/a (date parse error)")
    elif a.exits and a.status == "open":
        # Partial exits on an open trade — duration is ongoing.
        try:
            entry_d = _date.fromisoformat(a.entry_date)
            today = _date.today()
            hold_days = (today - entry_d).days
            last_partial_d = max(
                _date.fromisoformat(e.exit_date) for e in a.exits
            )
            lines.append(
                f"  Hold duration: {hold_days} days ongoing (entry to today; "
                f"last partial exit {last_partial_d.isoformat()}; trade still open)"
            )
        except ValueError:
            lines.append("  Hold duration: n/a (date parse error)")
    elif not a.exits and a.status == "open":
        try:
            entry_d = _date.fromisoformat(a.entry_date)
            today = _date.today()
            hold_days = (today - entry_d).days
            lines.append(
                f"  Hold duration: {hold_days} days ongoing (entry to today; trade still open)"
            )
        except ValueError:
            lines.append("  Hold duration: n/a (trade still open)")
    else:
        # status == 'closed' with no exits is invariant-violating per the
        # trades repo; surface defensively rather than crash.
        lines.append("  Hold duration: n/a (closed trade with no exits — data anomaly)")
    return lines


@trade_group.command("review")
@click.option("--list", "list_mode", is_flag=True,
              help="List closed trades pending review and exit. "
                   "When set, all other args are ignored.")
@click.option("--window-days", type=int, default=None,
              help="Threshold in days since close (used with --list). "
                   "Defaults to 7.")
@click.option("--trade-id", type=int, default=None,
              help="REQUIRED unless --list is set.")
@click.option(
    "--mistake-tags", multiple=True,
    help="Repeatable. e.g., --mistake-tags CHASED --mistake-tags FOMO. "
         "Use 'none_observed' if no mistakes (must NOT be combined with others).",
)
@click.option("--entry-grade", type=click.Choice(["A", "B", "C", "D", "F"]),
              default=None, help="REQUIRED unless --list is set.")
@click.option("--management-grade", type=click.Choice(["A", "B", "C", "D", "F"]),
              default=None, help="REQUIRED unless --list is set.")
@click.option("--exit-grade", type=click.Choice(["A", "B", "C", "D", "F"]),
              default=None, help="REQUIRED unless --list is set.")
@click.option("--disqualifying-process-violation", is_flag=True,
              help="Set if any of the 7 v1.2 §9.2 disqualifying violations occurred. "
                   "Caps process_grade at D.")
@click.option("--realized-r-if-plan-followed", "realized_r_if_plan_followed",
              type=float, default=None,
              help="Counterfactual R if the original plan had been followed. Optional.")
@click.option("--mistake-cost-confidence",
              type=click.Choice(["high", "medium", "low"]), default=None)
@click.option("--lesson-learned", default=None,
              help="REQUIRED unless --list is set. Free-text reflection.")
@click.option("--failure-mode", "failure_mode", default=None,
              help="Optional outcome attribution for a losing trade. One of: "
                   "thesis_invalidated, normal_volatility_stop, "
                   "market_regime_shift, adverse_event_shock, execution_error, "
                   "failed_to_advance, other. Omit for a winner / unattributed.")
@click.option("--entry-intent", "entry_intent",
              type=EntryIntentParam(),
              default=None,
              help="Optional correction of the trade's design intent. Omit to "
                   "leave the persisted value unchanged; pass a value to set it.")
@click.pass_context
def trade_review_cmd(
    ctx, list_mode, window_days, trade_id, mistake_tags,
    entry_grade, management_grade, exit_grade,
    disqualifying_process_violation, realized_r_if_plan_followed,
    mistake_cost_confidence, lesson_learned, failure_mode, entry_intent,
):
    """Post-trade review surface — log mistakes, process grade, and outcome attribution."""
    import json
    from datetime import datetime as _dt

    from swing.data.db import connect
    from swing.data.repos.review_log import list_unreviewed_closed_trades
    from swing.data.repos.trades import get_trade
    from swing.trades.entry import ascii_safe, log_contained, safe_text
    from swing.trades.review import (
        canonicalize_mistake_tags,
        complete_trade_review,
        compute_process_grade,
        validate_mistake_tags,
    )

    cfg = ctx.obj["config"]

    # ---- LIST MODE ----
    if list_mode:
        conn = connect(cfg.paths.db_path)
        try:
            # Spec §3.1: list-view shows ALL closed-unreviewed (window_days=None).
            # The badge (count_needs_review) keeps using window_days; that's separate.
            trades = list_unreviewed_closed_trades(
                conn, window_days=None, today_iso=None,
            )
        finally:
            conn.close()
        if not trades:
            click.echo("No trades pending review.")
            return
        click.echo("Trades pending review (all closed trades awaiting review):")
        for t in trades:
            click.echo(f"  #{t.id} {t.ticker} entry={t.entry_date}")
        return

    # ---- REVIEW MODE — validate required args ----
    missing = []
    if trade_id is None:
        missing.append("--trade-id")
    if entry_grade is None:
        missing.append("--entry-grade")
    if management_grade is None:
        missing.append("--management-grade")
    if exit_grade is None:
        missing.append("--exit-grade")
    if not lesson_learned or not lesson_learned.strip():
        missing.append("--lesson-learned")
    if missing:
        raise click.UsageError(
            f"Missing required args (or pass --list to enter list mode): "
            f"{', '.join(missing)}"
        )

    conn = connect(cfg.paths.db_path)
    # RULING B item 2 (CHARC, B-02): the close handler RE-EVALUATES two
    # durability facts, each bound at its OWN writer's return, never cached
    # earlier. `pending_refusal` holds the refusal `ClickException` for the
    # three in-flight-refusal cases RULING B names -- the pre-check
    # `assert_entry_intent_change_allowed` ValueError, `complete_trade_
    # review`'s own pre-commit ValueError, and the AL-6 race's `update_
    # entry_intent` ValueError -- so a close failure can raise it with the
    # close error NAMED and CHAINED (R8's shape) instead of silently
    # replacing it. A raise with NOTHING durable and no named refusal is
    # byte-unchanged (the bare `conn.close()` below). A non-refusal raise AFTER
    # the review commits resumes; the close failure is WARNED (B2-01).
    review_committed = False
    intent_committed = False
    pending_refusal: click.ClickException | None = None
    try:
        trade = get_trade(conn, trade_id)
        if trade is None:
            raise click.ClickException(f"Trade #{trade_id} not found")
        # B.7: spec §2.1 — precondition is `state == 'closed'` (NOT
        # `state in ('closed','reviewed')`). The reviewed-state path is
        # rejected here so an already-reviewed trade cannot be reviewed
        # twice; the `reviewed_at is not None` check below stays as
        # belt-and-suspenders for legacy rows that may carry a reviewed_at
        # timestamp without the corresponding state transition.
        if trade.state != "closed":
            raise click.ClickException(
                f"Trade #{trade_id} is not closed (state={trade.state!r}); "
                f"cannot review"
            )
        if trade.reviewed_at is not None:
            raise click.ClickException(
                f"Trade #{trade_id} already reviewed at {trade.reviewed_at}; "
                f"V1 supports single-review only"
            )

        canonical_tags = canonicalize_mistake_tags(list(mistake_tags))
        if not canonical_tags:
            raise click.UsageError(
                "--mistake-tags is required (use 'none_observed' if no mistakes observed)"
            )
        try:
            validate_mistake_tags(canonical_tags)
        except ValueError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc

        from swing.data.models import FAILURE_MODES
        # L5 parity with the web POST (`... or None`): an explicit empty
        # --failure-mode "" is "no attribution" (-> NULL), NOT an invalid token.
        failure_mode = failure_mode or None
        if failure_mode is not None and failure_mode not in FAILURE_MODES:
            raise click.ClickException(
                f"Invalid --failure-mode {failure_mode!r}; choose one of "
                f"{sorted(FAILURE_MODES)} or omit.")

        process_grade = compute_process_grade(
            entry=entry_grade, management=management_grade, exit_=exit_grade,
            disqualifying=disqualifying_process_violation,
        )

        # Arc 22-B N4 layer 1, BEFORE the review commits (R2-02): an attested
        # `unintended_execution` is terminal, so a refused intent change must
        # not leave a completed review behind it. The same pure read
        # update_entry_intent's step (c) makes.
        if entry_intent is not None:
            from swing.data.repos.trades import assert_entry_intent_change_allowed
            try:
                assert_entry_intent_change_allowed(
                    conn, trade_id=trade_id, entry_intent=entry_intent)
            except ValueError as exc:
                pending_refusal = click.ClickException(ascii_safe(str(exc)))
                raise pending_refusal from exc

        # B.7: route through `complete_trade_review` service so the review
        # fields write + state_transition(closed → reviewed) land atomically
        # in a single transaction. The service opens its own `with conn:`
        # block (B.6 implementation) so no outer wrapper is needed.
        reviewed_at = _dt.now().isoformat(timespec="seconds")
        try:
            complete_trade_review(
                conn, trade_id,
                reviewed_at=reviewed_at,
                mistake_tags_json=json.dumps(canonical_tags),
                entry_grade=entry_grade,
                management_grade=management_grade,
                exit_grade=exit_grade,
                process_grade=process_grade,
                disqualifying_process_violation=disqualifying_process_violation,
                realized_R_if_plan_followed=realized_r_if_plan_followed,
                # Column is nullable; empty string fails the CHECK constraint.
                # Pass None when operator did not specify --mistake-cost-confidence.
                mistake_cost_confidence=mistake_cost_confidence or None,
                lesson_learned=lesson_learned,
                failure_mode=failure_mode,
                event_ts=reviewed_at,
                rationale=None,
            )
        except ValueError as exc:
            # Defense-in-depth: the repo-layer pre-v24 / membership ValueError
            # surfaces as a clean ClickException, not a traceback. Production is
            # v24 so this is the belt to the membership check's suspenders.
            pending_refusal = click.ClickException(ascii_safe(str(exc)))
            raise pending_refusal from exc
        # RULING B item 2: bound at the writer's OWN return, never cached
        # earlier -- `complete_trade_review` opened and closed its own
        # `with conn:` above, so by this line the review is durable.
        review_committed = True

        # The review has COMMITTED. RULING R3-1: say so BEFORE the intent
        # write, so the recorded line precedes any refusal (the message names
        # the committed review FIRST and the refused intent SECOND).
        # Codex R4-1: this echo now sits BETWEEN two durable writes, so an
        # output failure here must not suppress the requested intent write.
        # `--ticker` is unrestricted text, so the WHOLE line is ASCII-coerced,
        # and the write is contained per sink (the 22-A3 post-durability
        # idiom, `_echo_either_sink`).
        _echo_either_sink(ascii_safe(
            f"Review recorded for trade #{trade_id} ({trade.ticker}). "
            f"Process grade: {process_grade}."
            + (f" Failure mode: {failure_mode}." if failure_mode else "")))

        # Task 4 (tuition-vs-error): correct entry_intent at review. Optional --
        # an omitted flag leaves the persisted value untouched (no call). When
        # passed, persist via the dedicated update_entry_intent writer in its
        # OWN transaction (entry_intent is independent of review state, so it is
        # NOT folded into complete_trade_review -- L2/L5 lock). click.Choice
        # already constrains the value; the ValueError wrap is the belt.
        # RULING R3-1: an `assign-intent` committing after the pre-check makes
        # this call refuse (AL-6); the review above is already recorded, so the
        # refusal names only the intent change, and the exit stays NONZERO (the
        # part the operator asked for did not happen).
        if entry_intent is not None:
            from swing.data.repos.trades import update_entry_intent
            try:
                with conn:
                    update_entry_intent(
                        conn, trade_id=trade_id, entry_intent=entry_intent,
                    )
            except ValueError as exc:
                pending_refusal = click.ClickException(
                    f"Intent change REFUSED: {ascii_safe(str(exc))}")
                raise pending_refusal from exc
            # RULING B item 2: bound at the writer's OWN return, never cached
            # earlier -- `update_entry_intent`'s `with conn:` above has
            # exited (committed) by this line.
            intent_committed = True
    finally:
        # RULING B item 2 (CHARC, B-02): a raise with NO named refusal and
        # NOTHING durable keeps TODAY's behaviour byte-unchanged -- the bare
        # `conn.close()` below, whose failure silently replaces whatever was
        # in flight, exactly as it always has. Only once there is something
        # to protect (a named refusal, or a durable review) does the close
        # get wrapped.
        if pending_refusal is not None or review_committed:
            try:
                conn.close()
            except BaseException as close_exc:  # noqa: BLE001 -- the CLASS
                if pending_refusal is not None:
                    # (i) A REFUSAL IN FLIGHT: the typed refusal text
                    # SURVIVES a close failure, named and chained (R8's
                    # shape; D39's template -- the cleanup failure chained
                    # from the original, never instead of it). R3-1's order
                    # is already satisfied by construction: the "Review
                    # recorded" line (when review_committed) was echoed
                    # BEFORE this exception was ever raised, so it reads
                    # first; the refused-intent (or pre-commit) text is
                    # `pending_refusal`'s own message, named here second;
                    # the close failure is named third.
                    raise click.ClickException(
                        f"{ascii_safe(str(pending_refusal.message))}; the connection close "
                        f"also failed: {safe_text(close_exc)}"
                    ) from close_exc
                # (ii) NOTHING REFUSED and every write that ran IS durable
                # (review_committed, and intent_committed if an intent
                # change was requested and it went through) -- the 22-A3
                # post-commit close shape: log contained, WARN on stderr
                # through the contained sink, exit 0.
                durable_what = (
                    "review and intent change" if intent_committed
                    else "review")
                close_error_text = safe_text(close_exc)
                _close_log_error = log_contained(
                    _pe_backfill_logging.getLogger(__name__),
                    "22-B: trade %s %s IS DURABLE and CLOSING the database "
                    "connection afterwards RAISED (%s); the ledger is "
                    "unaffected.",
                    trade_id, durable_what, close_error_text)
                _echo_either_sink(ascii_safe(
                    "WARN (post-commit): trade " + safe_text(trade_id)
                    + " " + durable_what + " IS DURABLE and CLOSING the "
                    "database connection afterwards RAISED ("
                    + close_error_text + "); the ledger is unaffected."),
                    prefer_err=True)
                if _close_log_error is not None:
                    _echo_either_sink(ascii_safe(
                        "WARN (post-commit): the ERROR log for the close "
                        "failure above could not be emitted cleanly -- a "
                        "logging handler RAISED ("
                        + safe_text(_close_log_error) + "). Some sinks may "
                        "have received the record and some may not; the "
                        "ledger is unaffected."), prefer_err=True)
        else:
            conn.close()


@trade_group.command("assign-intent")
@click.argument("trade_id", type=int)
@click.option("--value", "value", required=True,
              type=click.Choice([UNINTENDED_EXECUTION]),
              help="The evidence-bearing entry_intent value; this command is its "
                   "ONLY writer.")
@click.option("--cite", required=True,
              help="Comma list of the trade's own text fields that carry the "
                   "evidence: notes, why_now, thesis, emotional_state_pre_trade "
                   "(at least one of notes / why_now).")
@click.option("--reason", required=True, help="Why this execution was one nobody "
                                              "decided to make (non-blank).")
@click.option("--dry-run", is_flag=True,
              help="Run every admission check and print it; write nothing.")
@click.pass_context
def trade_assign_intent(ctx: click.Context, trade_id: int, value: str, cite: str,
                        reason: str, dry_run: bool) -> None:
    """Assign entry_intent 'unintended_execution' WITH its recorded evidence.

    The tier is DETECTED, never chosen. The attestation row and the trades
    value land together or not at all. A refusal names its recovery.
    """
    import json

    from swing.data.db import connect
    from swing.trades.entry import ascii_safe, log_contained, safe_text
    from swing.trades.entry_intent_assignment import ASSIGNMENT_APPLIED_BY, assign

    cfg = ctx.obj["config"]
    # RULING R7 item 3 (CHARC), the 22-A3 shape the entry command carries.
    # THE DURABILITY BOUNDARY: `result` bound, ADMITTED, and NOT a dry run --
    # i.e. `assign` returned having COMMITTED the attestation row and the
    # trades value (its only admitted non-dry-run return follows its COMMIT).
    # A refused result and a dry run ROLLBACK, so they sit BEFORE it, as does
    # any exception `assign` raises PRIOR TO its own COMMIT (`result` stays
    # None). Before the boundary an error is the honest answer and every path
    # is byte-unchanged; after it, an error would be a wrong answer in the
    # expensive direction (a retry reads `already_set` for an assignment
    # reported as failed). The boundary is RE-EVALUATED at each handler,
    # never cached in a flag, so no instruction sits between the binding of
    # `result` and its protection. RULING B item 1 (B-01): the one raise this
    # boundary CANNOT see is `assign`'s COMMIT itself committing and then
    # losing its return -- `result` stays unbound over a durable attestation,
    # so `assign-intent` exits nonzero on a write that happened. That residual
    # is DECLARED, not fixed, as AL-7: unlike the entry command (22-A4), a
    # retry here cannot duplicate -- `entry_intent_attestations.trade_id` is
    # UNIQUE and the value is terminal, so the retry refuses `already_set`
    # and names the value it finds.
    result = None
    close_error_text = None
    close_log_error_text = None
    confirmed = False
    # ONE CONTINUOUS OUTER GUARD, as in the entry command: opened before the
    # connection, closed only after the LAST line is printed.
    try:
        conn = connect(cfg.paths.db_path)
        try:
            try:
                result = assign(conn, cfg, trade_id=trade_id,
                                cite=[part.strip() for part in cite.split(",")],
                                reason=reason, applied_by=ASSIGNMENT_APPLIED_BY,
                                dry_run=dry_run)
            except ValueError as exc:
                raise click.ClickException(ascii_safe(str(exc))) from exc
        finally:
            try:
                conn.close()
            except BaseException as exc:  # noqa: BLE001 -- the CLASS
                # RULING R8 + RULING R8-SCOPE (CHARC): on a REFUSED result --
                # every refused result, dry run included -- the typed REFUSED
                # text SURVIVES a close failure: raise it with the close
                # error NAMED and CHAINED, never let the close exception
                # mask it (D39's template -- the cleanup failure chained
                # from the original, never instead of it). This sits BEFORE
                # the `result is None or dry_run` branch below so a refused
                # dry run routes here too, not there.
                if result is not None and not result.admitted:
                    raise click.ClickException(
                        f"REFUSED ({result.refusal_code}): {ascii_safe(str(result.message))}; "
                        f"the connection close also failed: "
                        f"{safe_text(exc)}"
                    ) from exc
                if result is None or dry_run:
                    raise
                # Rendered ONCE, before logging, and the logger is given the
                # STRING (the entry command's A3R4-05 reasoning), then
                # recorded durably, not only printed (A3-AR-05).
                close_error_text = safe_text(exc)
                _close_log_error = log_contained(
                    _pe_backfill_logging.getLogger(__name__),
                    "22-B: the assignment of trade %s IS DURABLE (attestation "
                    "%s) and CLOSING the database connection afterwards "
                    "RAISED (%s); the ledger is unaffected and the command "
                    "still exits 0.",
                    trade_id, result.attestation_id, close_error_text)
                if _close_log_error is not None:
                    close_log_error_text = safe_text(_close_log_error)
        if not result.admitted:
            raise click.ClickException(
                f"REFUSED ({result.refusal_code}): {ascii_safe(str(result.message))}")
        # Codex R7-1: on the write path `assign` has COMMITTED by now, so an
        # output failure must not turn the durable assignment into a nonzero
        # exit. Every line goes through the 22-A3 post-durability idiom --
        # ASCII-coerced whole, attempted per line on stdout and then stderr --
        # so the exit code stays the assignment's verdict, on the dry run as
        # on the write.

        def _emit(line: str) -> None:
            _echo_either_sink(ascii_safe(line))

        head = f"trade {trade_id}: ADMIT {UNINTENDED_EXECUTION}"
        _emit(head + (" (dry run, nothing written)" if dry_run else ""))
        _emit(f"tier: {result.tier}")
        evidence = json.dumps(result.leg_evidence, sort_keys=True)  # ASCII-escaped
        if result.tier == "structural":
            probe = result.leg_evidence or {}
            _emit(f"P1 (the mandate died before the fill): link "
                  f"{probe.get('link_id')}, terminal {probe.get('clear_reason')} "
                  f"on {probe.get('clear_session')}; evidence {evidence}")
        else:
            _emit(f"P1 (the instrument could not have recorded the placement): "
                  f"leg {result.admitted_leg}, placement session "
                  f"{result.placement_session}; evidence {evidence}")
        counts = result.corrections_by_table
        _emit(f"P2 (no correction touched the cited fields): corrections "
              f"{counts.get('reconciliation_corrections')}/"
              f"{counts.get('provenance_corrections')} over "
              "reconciliation_corrections, provenance_corrections")
        _emit("P3 (the record pre-dates the outcome): outcome "
              + (result.outcome_known_at or "open"))
        if not dry_run:
            confirmed = _echo_either_sink(ascii_safe(
                "attestation_id: " + safe_text(result.attestation_id)))
        # THE CLOSE WARNING: a caveat ON a success, so stderr first (the
        # 22-A3 shape), through the same contained sink as every line above
        # -- it cannot re-open the R7-1 class. OBSERVATION-ONLY: it says the
        # close RAISED, never that the connection "could not be closed".
        if close_error_text is not None:
            _echo_either_sink(ascii_safe(
                "WARN (post-commit): the assignment is DURABLE (trade "
                + safe_text(trade_id) + ", attestation "
                + safe_text(result.attestation_id)
                + ") and CLOSING the database connection afterwards RAISED ("
                + close_error_text + "); the ledger is unaffected."),
                prefer_err=True)
        if close_log_error_text is not None:
            _echo_either_sink(ascii_safe(
                "WARN (post-commit): the ERROR log for the close failure "
                "above could not be emitted cleanly -- a logging handler "
                "RAISED (" + close_log_error_text + "). Some sinks may have "
                "received the record and some may not; the ledger is "
                "unaffected."), prefer_err=True)
    except BaseException:  # noqa: BLE001 -- the CLASS
        if result is None or not result.admitted or dry_run:
            raise
        # DURABLE: ONE LAST CONTAINED ATTEMPT AT THE CONFIRMATION (the entry
        # command's A3R2-01), at least once and not exactly once (A3R5-06).
        # There is nowhere left to write if it fails, so the exit code is the
        # last signal, which is why it must be the TRUE one: 0.
        if not confirmed:
            _echo_either_sink(ascii_safe(
                "trade " + safe_text(trade_id) + ": ADMIT "
                + UNINTENDED_EXECUTION + " (durable); attestation_id: "
                + safe_text(result.attestation_id)))
        return


@trade_group.command("backfill-intent")
@click.option("--trade-id", type=int, default=None,
              help="Re-target a single trade (re-prompts even if already set).")
@click.option("--force", is_flag=True,
              help="Re-prompt trades whose entry_intent is already set "
                   "(the correction path).")
@click.pass_context
def trade_backfill_intent_cmd(ctx, trade_id, force):
    """Classify each trade's design intent (entry_intent). Idempotent: already-set
    rows are skipped unless --trade-id or --force. 'skip' leaves the row
    unclassified. The re-runnable command + its summary ARE the audit (no
    provenance table for V1)."""
    from swing.config_overrides import apply_overrides
    from swing.data.models import (
        UNINTENDED_EXECUTION,
        AttestedIntentError,
        EntryIntentSeamError,
    )
    from swing.data.repos.trades import (
        assert_entry_intent_change_allowed,
        update_entry_intent,
    )
    from swing.trades.entry import ascii_safe, log_contained, log_contained_note, safe_text
    from swing.trades.intent import entry_intent_label, suggest_entry_intent

    cfg = apply_overrides(ctx.obj["config"])
    conn = connect(cfg.paths.db_path)
    n_set = n_skipped_set = n_skipped_op = 0
    # D69 (Codex R1 Major 2): THE DURABILITY BOUNDARY is "at least one row
    # ACTUALLY WRITTEN in THIS invocation" -- `n_written`, DELIBERATELY
    # SEPARATE from `n_set` (the pre-existing, byte-unchanged summary count).
    # `n_set` alone is NOT a durability boundary: with --force/--trade-id the
    # operator can re-answer an already-set row with its OWN CURRENT value,
    # and `update_entry_intent` (swing/data/repos/trades.py) returns WITHOUT
    # writing when `entry_intent == ` the row's existing value -- `n_set`
    # would still increment (today's unchanged summary semantic) over a
    # `with conn:` block that opened no transaction and wrote nothing.
    # `n_written` only increments when the operator's choice DIFFERS from
    # the row's already-fetched `current` value (the same equality
    # `update_entry_intent` itself tests, computed here from data this
    # command already read -- single-operator V1, no concurrent writer
    # expected between the read and this row's own update). Re-evaluated at
    # each handler below, never cached elsewhere. Both counters are
    # incremented only after each row's own commit (`with conn:`) RETURNS,
    # with nothing between that return and the increments that can raise.
    # RULED by CHARC (main @ 381943bd): this shape is the durability
    # boundary, a second counter at the commit site (not a cached flag);
    # the client-side re-derivation of the no-write equality is a declared
    # limitation (single-operator V1) -- the honest fix is `update_entry_
    # intent` returning a bool, banked as a swing/data follow-on, not taken
    # here.
    n_written = 0
    close_error_text = None
    close_log_error_text = None
    close_warn_msg = None

    def _emit(line: str) -> None:
        # D69 (Codex R1 Major 1): re-evaluated at EVERY call -- once ANY
        # row in this invocation has been durably written, ALL further
        # output (this row's own remaining lines, every later row's, and
        # the final summary) goes through the contained sink, matching the
        # close()-failure containment above. Before that boundary the call
        # is byte-unchanged (a bare `click.echo`, which can raise exactly
        # as it does today).
        text = ascii_safe(line)
        if n_written > 0:
            _echo_either_sink(text)
        else:
            click.echo(text)

    try:
        # Select target trades: by id, or all rows; the IS-NULL/--force gate is
        # applied per-row so the summary counts are exact.
        if trade_id is not None:
            rows = conn.execute(
                "SELECT id, ticker, entry_date, hypothesis_label, process_grade, "
                "mistake_tags, entry_intent FROM trades WHERE id = ?",
                (trade_id,)).fetchall()
            if not rows:
                raise click.ClickException(f"trade {trade_id} not found")
        else:
            rows = conn.execute(
                "SELECT id, ticker, entry_date, hypothesis_label, process_grade, "
                "mistake_tags, entry_intent FROM trades "
                "ORDER BY entry_date, ticker, id").fetchall()
        for tid, ticker, edate, hyp, pg, tags, current in rows:
            already_set = current is not None
            if already_set and trade_id is None and not force:
                n_skipped_set += 1
                continue
            if current == UNINTENDED_EXECUTION:
                # Arc 22-B N4: an attested value is TERMINAL. --force /
                # --trade-id SKIP it with the message; they never prompt over
                # it (the message comes from the same read layer 1 makes).
                try:
                    assert_entry_intent_change_allowed(
                        conn, trade_id=tid, entry_intent=None)
                except AttestedIntentError as exc:
                    # Codex R7-2: `ticker` (and `entry_date`) are unrestricted
                    # text; the whole line is ASCII-coerced.
                    _emit(f"#{tid} {ticker} {edate} | {exc}")
                n_skipped_set += 1
                continue
            suggestion = suggest_entry_intent(hyp)
            sug_label = entry_intent_label(suggestion) or "(no suggestion)"
            # D69: `ticker` (and `hypothesis_label`/`mistake_tags`) are
            # unrestricted text -- the whole line is ASCII-coerced, mirroring
            # the terminal-value branch above (Codex R7-2) which already did.
            _emit(
                f"#{tid} {ticker} {edate} | label={hyp or '(none)'} | "
                f"grade={pg or '-'} | tags={tags or '-'} | "
                f"current={current or 'NULL'} | suggested={sug_label}")
            try:
                choice = click.prompt(
                    "  intent [standard / hypothesis_test_by_design / skip]",
                    default=(suggestion or "skip"), show_default=True).strip()
            except OSError as exc:
                # Codex R2 Major: click.prompt renders its OWN question text
                # through click.termui's internal (same-module) `echo`,
                # which this command's `_emit`/`_echo_either_sink`
                # machinery cannot reach or contain -- a broken output sink
                # here raises `OSError` (e.g. `BrokenPipeError`), NOT
                # `click.exceptions.Abort` (that conversion only covers
                # KeyboardInterrupt/EOFError), so it is never confused with
                # an operator-driven abort. Before the boundary this is
                # byte-unchanged (propagates, as today).
                #
                # AFTER the boundary: RULED BY REPLACEMENT (CHARC, Reviewer B
                # finding B-2, 2026-09-25, mail 20260925T021418Z; UNDOES R2's
                # catch-break-exit-0 above). The invocation is NOT complete --
                # it stopped short of its rows -- so exit 0 is the wrong last
                # signal (clause (d)'s amended first bullet: the prompt's I/O
                # is INTERACTION, not output, and its failure is clause (e)'s
                # in-flight exception). One BEST-EFFORT contained WARN line
                # is emitted first (prefer_err=True, through
                # `_echo_either_sink(ascii_safe(...))`), recorded through
                # `log_contained`, and then the ORIGINAL OSError is
                # RE-RAISED BARE (nothing chained -- nothing else is in
                # flight yet; the `finally` block's clause (e) handling,
                # untouched, takes it from here). The summary line is NOT
                # printed on this path -- it would read as completion.
                #
                # R5-1 / CHARC SUPERSESSION (2026-09-25, mail
                # 20260925T030626Z): the WARN text ORIGINALLY claimed the
                # stalled row is "left NULL for a re-run" -- FALSE when this
                # row (`tid`) was already-set and being re-prompted under
                # --force/--trade-id (L2, corrected the same round): that
                # row keeps its PRIOR value, never NULL, and a PLAIN re-run
                # (no --force/--trade-id) SKIPS it entirely -- an operator
                # following the literal claim would never revisit it. The
                # text below states the row's REAL state (unanswered, keeps
                # its prior value) and the correct re-run contract (a plain
                # re-run re-prompts NULL rows only; an already-set row needs
                # --force/--trade-id again), never asserting NULL.
                if n_written == 0:
                    raise
                # R6-1 (Codex round 6 Major, cli.py ~:2195/~:2206): build
                # the ruled message ONCE, and pass that SAME string to
                # BOTH sinks -- the echo and the log record must carry
                # byte-identical text, never two independently-framed
                # strings that happen to share a clause (the prior shape
                # opened one "WARN (partial): ..." joined with "; " and
                # the other "D69: ..." joined with " -- ").
                warn_msg = (
                    "WARN (partial): backfill-intent wrote " + safe_text(n_written)
                    + " row(s) durably this invocation; prompting for trade "
                    + safe_text(tid) + " FAILED (" + safe_text(exc) + "); "
                    "this row and any later rows were NOT answered this "
                    "invocation and keep their prior value; a plain re-run "
                    "re-prompts only rows still NULL, and an already-set "
                    "row needs --force or --trade-id again; the ledger is "
                    "unaffected.")
                _echo_either_sink(ascii_safe(warn_msg), prefer_err=True)
                log_contained(
                    _pe_backfill_logging.getLogger(__name__),
                    "%s", warn_msg)
                raise
            if choice in ("skip", ""):
                n_skipped_op += 1
                continue
            try:
                with conn:
                    update_entry_intent(conn, trade_id=tid, entry_intent=choice)
            except EntryIntentSeamError as exc:
                # Arc 22-B F5 seam: the evidence-bearing value is never written
                # here; say why, leave the row as it was, and keep going.
                _emit(f"  {exc}")
                n_skipped_op += 1
                continue
            except ValueError as exc:
                # Codex R3 Major: `update_entry_intent`'s message embeds the
                # OPERATOR'S OWN raw prompt answer (via `entry_intent!r`) --
                # unrestricted free text, per item (a)'s general principle
                # ("every line this command prints that interpolates stored
                # or free text goes through ascii_safe(...) WHOLE"), missed
                # at this one call site. ascii_safe applies UNCONDITIONALLY
                # (matching `_emit`'s own pre/post-boundary treatment of
                # ASCII, orthogonal to the boundary-gated SINK routing) --
                # the exit code and exception chaining are unchanged; Click's
                # own rendering of a ClickException remains outside this
                # command's contained-sink machinery (L5's accepted, reasoned
                # exemption, which this fix does not touch or need to).
                raise click.ClickException(ascii_safe(str(exc))) from exc
            n_set += 1
            if choice != current:
                n_written += 1
        _emit(f"{n_set} set, {n_skipped_set} skipped-already-set, "
              f"{n_skipped_op} skipped-by-operator")
    finally:
        # D69 (mirrors the 22-A3/assign-intent idiom): BEFORE the boundary
        # (n_written == 0, nothing durable this invocation) every path is
        # byte-unchanged -- a bare `conn.close()`, whose failure propagates
        # (or replaces whatever is already in flight) exactly as it always
        # has. AFTER the boundary (n_written > 0), a close failure is
        # contained.
        if n_written > 0:
            # D39's template: if another exception is ALREADY propagating
            # (a click.Abort from an interrupted prompt, or the
            # ClickException raised above from a ValueError), it MUST keep
            # propagating unchanged -- the close failure is NAMED via a
            # durable log record (and, if the log sink itself fails, a note
            # attached to the propagating exception through
            # `log_contained_note`), never raised in its place.
            _exc_in_flight = _sys.exc_info()[1]
            try:
                conn.close()
            except BaseException as exc:  # noqa: BLE001 -- the CLASS
                if _exc_in_flight is not None:
                    log_contained_note(
                        _pe_backfill_logging.getLogger(__name__),
                        _exc_in_flight,
                        "D69: backfill-intent wrote %s row(s) durably this "
                        "invocation; an exception was already propagating "
                        "when CLOSING the database connection afterwards "
                        "ALSO RAISED (%s); the ledger is unaffected -- the "
                        "original exception still propagates.",
                        n_written, safe_text(exc))
                else:
                    close_error_text = safe_text(exc)
                    # SS-1 (self-sweep, same class as R6-1): build the
                    # ruled message ONCE and pass that SAME string to
                    # BOTH sinks -- the echo (below, after this try/
                    # finally returns) and the log record here must
                    # carry byte-identical text.
                    close_warn_msg = (
                        "WARN (post-commit): " + safe_text(n_written)
                        + " row(s) were written durably this invocation, "
                        "and CLOSING the database connection afterwards "
                        "RAISED (" + close_error_text + "); the ledger is "
                        "unaffected.")
                    _close_log_error = log_contained(
                        _pe_backfill_logging.getLogger(__name__),
                        "%s", close_warn_msg)
                    if _close_log_error is not None:
                        close_log_error_text = safe_text(_close_log_error)
        else:
            conn.close()
    # Reached only when the try/finally above completed WITHOUT propagating
    # an exception (n_written == 0 byte-unchanged path never reaches here on
    # a close failure; n_written > 0 with an exception in flight re-raises
    # it before this line, per Python's own finally semantics).
    if close_error_text is not None:
        _echo_either_sink(ascii_safe(close_warn_msg), prefer_err=True)
    if close_log_error_text is not None:
        _echo_either_sink(ascii_safe(
            "WARN (post-commit): the ERROR log for the close failure above "
            "could not be emitted cleanly -- a logging handler RAISED ("
            + close_log_error_text + "). Some sinks may have received the "
            "record and some may not; the ledger is unaffected."),
            prefer_err=True)


@main.group("review")
def review_group() -> None:
    """Cadence review — complete daily / weekly / monthly Review_Log entries."""


@review_group.command("complete")
@click.option("--list", "list_mode", is_flag=True,
              help="List pending Review_Log rows (completed_date IS NULL) and exit.")
@click.option("--review-id", type=int, default=None,
              help="REQUIRED unless --list is set.")
@click.option("--duration-minutes", type=int, default=None,
              help="REQUIRED unless --list. Operator-self-reported review duration.")
@click.option("--primary-lesson", default=None,
              help="REQUIRED unless --list. The single most important lesson.")
@click.option("--next-period-focus", default=None,
              help="REQUIRED unless --list. What to focus on next period.")
@click.pass_context
def review_complete_cmd(
    ctx, list_mode, review_id, duration_minutes, primary_lesson,
    next_period_focus,
):
    """Mark a Review_Log row complete + freeze aggregates atomically.

    Atomic compute-and-freeze per brief §6.2 watch item 3 — caller does
    NOT supply aggregates; complete_review_atomic owns the transaction.
    """
    from datetime import date as _date

    from swing.data.db import connect
    from swing.data.repos.review_log import (
        ReviewAlreadyCompletedError,
        complete_review_atomic,
        list_pending,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        if list_mode:
            pending = list_pending(conn)
            if not pending:
                click.echo("No pending cadence reviews.")
                return
            click.echo("Pending cadence reviews:")
            for r in pending:
                click.echo(
                    f"  #{r.review_id} {r.review_type} "
                    f"{r.period_start}..{r.period_end} "
                    f"scheduled={r.scheduled_date}"
                )
            return

        missing = []
        if review_id is None:
            missing.append("--review-id")
        if duration_minutes is None:
            missing.append("--duration-minutes")
        if not primary_lesson or not primary_lesson.strip():
            missing.append("--primary-lesson")
        if not next_period_focus or not next_period_focus.strip():
            missing.append("--next-period-focus")
        if missing:
            raise click.UsageError(
                f"Missing required args (or pass --list to enter list mode): "
                f"{', '.join(missing)}"
            )

        try:
            complete_review_atomic(
                conn, review_id=review_id,
                completed_date=_date.today().isoformat(),
                duration_minutes=duration_minutes,
                primary_lesson=primary_lesson,
                next_period_focus=next_period_focus,
            )
        except ReviewAlreadyCompletedError as exc:
            # 22-I (RD S3-F3 (A)): the web route's 409 text, verbatim.
            raise click.ClickException("Review already completed") from exc
    finally:
        conn.close()
    click.echo(f"Review #{review_id} marked complete + aggregates frozen.")


@main.group("journal")
def journal_group() -> None:
    """Review stats + record cash movements."""


@journal_group.command("review")
@click.option("--period", type=click.Choice(["week", "month", "quarter", "ytd", "all"]),
              default="all")
@click.option("--today", default=None, help="YYYY-MM-DD; defaults to today")
@click.pass_context
def journal_review_cmd(ctx, period, today):
    """Compute and print journal stats + behavioral flags."""
    from datetime import date as _date

    from swing.data.db import connect
    from swing.data.repos.cash import list_cash
    from swing.data.repos.trades import list_closed_trades, list_open_trades
    from swing.journal.flags import compute_flags
    from swing.journal.stats import (
        compute_hypothesis_breakdown,
        compute_hypothesis_progress_breakdown,
        compute_stats,
        period_filter,
        render_hypothesis_progress,
    )
    from swing.trades.entry import ascii_safe

    cfg = ctx.obj["config"]
    today = today or _date.today().isoformat()
    conn = connect(cfg.paths.db_path)
    try:
        from swing.trades.voided_trades import voided_trade_ids
        _voided = voided_trade_ids(conn)  # 20-A B-2 — exclude voided from stats
        all_trades = [
            t for t in (list_open_trades(conn) + list_closed_trades(conn))
            if t.id not in _voided
        ]
        all_exits = _list_all_exitshape_via_fills(conn)
        cash = list_cash(conn)
        weather_rows = conn.execute(
            "SELECT id, run_ts, asof_date, ticker, status, close, sma10, sma20, sma50, "
            "slope20_5bar, slope10_5bar, rationale FROM weather_runs"
        ).fetchall()
        # Per backend brief §4.5: "Hypothesis investigation progress"
        # section is registry-driven (not period-filtered) — operator wants
        # the full investigation state regardless of `--period`.
        # Arc 22-B R1-3: a raced governed read refuses the command (typed,
        # at the CLI boundary), never a traceback and never the row.
        from swing.metrics.cohort import CohortReadRacedError
        try:
            progress_rows = compute_hypothesis_progress_breakdown(
                conn, starting_equity=cfg.account.starting_equity,
            )
        except CohortReadRacedError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
    finally:
        conn.close()

    from swing.data.models import WeatherRun
    weather_runs = [WeatherRun(*row) for row in weather_rows]
    filtered = period_filter(all_trades, all_exits, period=period, today=today)
    stats = compute_stats(trades=filtered, exits=all_exits, cash_movements=cash)
    flags = compute_flags(trades=filtered, exits=all_exits, weather_runs=weather_runs)

    click.echo(f"=== Journal Review ({period}) \u2014 {today} ===")
    click.echo(f"{stats.n_trades} trades \u00b7 {stats.n_wins}W / {stats.n_losses}L")
    click.echo(f"Win rate {stats.win_rate*100:.1f}%  Expectancy {stats.expectancy_r:+.2f}R")
    click.echo(f"Avg win {stats.avg_win_r:+.2f}R \u00b7 avg loss {stats.avg_loss_r:+.2f}R")
    click.echo(f"Total {stats.total_r:+.2f}R \u00b7 ${stats.total_pnl:+.2f}")
    click.echo(f"Streak: {stats.current_streak}{stats.current_streak_kind}")
    if flags:
        click.echo("\nBehavioral flags:")
        for f in flags:
            click.echo(f"  \u2022 {f.title} \u2014 {f.detail}")

    # Brief \u00a74.5: hypothesis breakdown \u2014 additive section after the existing
    # review output. Closed-only (matches compute_stats frame); section is
    # emitted only when at least one bucket exists so an empty journal stays
    # quiet.
    # Win-rate definition lives in `compute_hypothesis_breakdown.__doc__`
    # (brief §5 watch item: definition stated in docstring is acceptable).
    # Adversarial review round 1: M2 (display escaping) + m1 (definition note).
    import json as _json
    breakdown = compute_hypothesis_breakdown(trades=filtered, exits=all_exits)
    if breakdown:
        any_win_rate = any(b.win_rate is not None for b in breakdown)
        header = "\nHypothesis breakdown:"
        if any_win_rate:
            header += "  (win rate = fraction of trades with realized P&L > 0; shown when N>=3)"
        click.echo(header)
        for b in breakdown:
            # json.dumps escapes embedded quotes and any residual control bytes
            # — defense-in-depth on top of the service canonicalization (M2).
            label_display = (
                "(no label)" if b.label is None
                else _json.dumps(b.label, ensure_ascii=False)
            )
            n_word = "trade" if b.n_trades == 1 else "trades"
            line = f"  - {label_display}: {b.n_trades} {n_word}, ${b.total_pnl:.2f} total"
            if b.win_rate is not None:
                line += f", win rate {b.win_rate * 100:.1f}%"
            click.echo(line)

    # Backend brief §4.5: per-hypothesis investigation progress against
    # the pre-registered v0.1 plan. Always rendered (registry has 4 seed
    # rows; section gives the operator a stable at-a-glance view of
    # what's running, what's near target, what's tripped).
    click.echo(render_hypothesis_progress(progress_rows))


@journal_group.command("cash")
@click.option("--deposit", "deposit", type=float, default=None)
@click.option("--withdraw", "withdraw", type=float, default=None)
@click.option("--interest", "interest", type=float, default=None)
@click.option("--dividend", "dividend", type=float, default=None)
@click.option("--fee", "fee", type=float, default=None)
@click.option("--date", "date_str", required=True, help="YYYY-MM-DD")
@click.option("--ref", default=None)
@click.option("--note", default=None)
@click.pass_context
def journal_cash_cmd(ctx, deposit, withdraw, interest, dividend, fee, date_str, ref, note):
    """Log a cash movement (deposit/withdraw/interest/dividend/fee)."""
    from datetime import date as _date

    from swing.data.db import connect
    from swing.data.models import CashMovement
    from swing.data.repos.cash import insert_cash

    _kinds = {
        "deposit": deposit, "withdraw": withdraw,
        "interest": interest, "dividend": dividend, "fee": fee,
    }
    supplied = {k: v for k, v in _kinds.items() if v is not None}
    if len(supplied) != 1:
        raise click.ClickException(
            "Specify exactly one of "
            "--deposit/--withdraw/--interest/--dividend/--fee"
        )
    kind, amount = next(iter(supplied.items()))
    if amount <= 0:
        raise click.ClickException(f"--{kind} amount must be > 0; got {amount}")

    # Reserve the `oof:` ref namespace for `journal oof-buy` (Codex R3 Major 1).
    # An OOF sentinel ref (oof:<TICKER>:<YYYY-MM-DD>) marks a row self-sourced so
    # the step-7 reconciliation matcher skips it; if `journal cash` could write
    # an `oof:` ref, a non-OOF row would be silently skipped (a self-reconcile
    # Lock-1 hole). Rejecting it here makes `journal oof-buy` the ONLY writer of
    # `oof:` refs -> a non-OOF row can never carry one.
    from swing.trades.schwab_reconciliation import (
        _OOF_REF_PREFIX,
        _VOID_REF_PREFIX,
    )
    if ref is not None and ref.startswith(_OOF_REF_PREFIX):
        raise click.ClickException(
            f"--ref must not start with {_OOF_REF_PREFIX!r} (reserved for "
            f"`swing journal oof-buy`). Use `swing journal oof-buy` to record "
            f"an out-of-framework buy, or choose a different ref."
        )
    # Reserve the `void:` ref namespace for `journal cash-void` (Phase-18 D19).
    # A void sentinel ref (void:<original_id>) marks a reversing row self-sourced
    # so the step-7 matcher skips it; if `journal cash` could write a `void:`
    # ref, a non-void row would be silently skipped (the same Lock-1 hole as the
    # oof: reservation above). Rejecting it here makes `journal cash-void` the
    # ONLY writer of `void:` refs -> a non-void row can never carry one. This is
    # a PREFIX check (blocks ANY void:-prefixed value, malformed or not),
    # distinct from the matcher's canonical-shape predicate.
    if ref is not None and ref.startswith(_VOID_REF_PREFIX):
        raise click.ClickException(
            f"--ref must not start with {_VOID_REF_PREFIX!r} (reserved for "
            f"`swing journal cash-void`). Use `swing journal cash-void <id>` to "
            f"reverse an erroneous cash movement, or choose a different ref."
        )

    # ISO date validation (migration 0029's GLOB CHECK + the CashMovement
    # validator reject non-ISO; surface a clean ClickException, not a raw
    # IntegrityError / ValueError traceback).
    _ok = len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-"
    if _ok:
        try:
            _date.fromisoformat(date_str)
        except ValueError:
            _ok = False
    if not _ok:
        raise click.ClickException(
            f"--date must be a valid YYYY-MM-DD; got {date_str!r}"
        )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound once `insert_cash`'s
    # `with conn:` has committed; `pending_refusal` is whichever typed
    # refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        with conn:
            cid = insert_cash(conn, CashMovement(
                id=None, date=date_str, kind=kind, amount=amount, ref=ref, note=note,
            ))
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    click.echo(f"Cash {kind} #{cid}: ${amount:.2f}{f' ref={ref}' if ref else ''}")


@journal_group.command("oof-buy")
@click.option("--ticker", "ticker", required=True, help="Out-of-framework ticker (e.g. SPCX).")
@click.option("--cost", "cost", type=float, required=True, help="Swing cash spent (dollars).")
@click.option("--date", "date_str", default=None, help="YYYY-MM-DD; defaults to today.")
@click.option(
    "--force", "force", is_flag=True, default=False,
    help="Record a GENUINELY-DISTINCT second same-ticker/same-day OOF buy under a "
         "distinct ref (an `oof:<TICKER>:<DATE>#<seq>` disambiguator). Without "
         "--force, a sentinel-ref collision is rejected (so a duplicate re-run is "
         "never silently dropped from the ledger).",
)
@click.pass_context
def journal_oof_buy_cmd(ctx, ticker, cost, date_str, force):
    """Record a swing transfer-OUT for cash spent on an out-of-framework holding.

    Swing cash spent to buy an out-of-framework (OOF) holding (e.g. an IPO not in
    the swing framework) leaves the framework but is otherwise never captured on
    the swing ledger -> swing-NLV coherence drift. This records the cash outflow
    as a `withdraw` cash_movement marked self-sourced by a deterministic OOF
    sentinel ref (oof:<TICKER>:<YYYY-MM-DD>), so (a) the ledger side is corrected
    and (b) the step-7 reconciliation matcher recognizes the row as self-sourced
    and never fires a recurring cash_movement_mismatch for it.

    IDEMPOTENCY = FAIL LOUD (RD course-correction, brief e4ae1459). The sentinel
    ref is keyed on (ticker, date) only -- it does NOT encode the cost -- so a
    bare re-run, or a legitimately-distinct second same-ticker/same-day OOF buy,
    collides on the same ref. A silent "already recorded" no-op would SILENTLY
    DROP that distinct second buy from the ledger (a measurement-core coherence
    drift). Instead, a sentinel-ref collision WITHOUT --force is REJECTED with an
    actionable message (naming the existing row + pointing to --force), so the
    operator KNOWS nothing was recorded. With --force, the genuinely-distinct
    second buy is recorded under a DISTINCT disambiguated ref
    (oof:<TICKER>:<DATE>#<seq>, picking the next free sequence) that the step-7
    matcher STILL recognizes -> it STILL self-reconciles (no recurring
    cash_movement_mismatch).

    BUY direction only (transfer-OUT) for V1; OOF SELLs are a documented
    follow-up. The ticker MUST be in [reconciliation] out_of_framework_tickers
    (a regular swing position is journaled as a normal trade, not an OOF
    transfer-out).
    """
    import math
    from datetime import date as _date

    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.data.models import CashMovement
    from swing.data.repos.cash import find_by_ref, insert_cash
    from swing.trades.entry import ascii_safe
    from swing.trades.schwab_reconciliation import _build_oof_ref, _oof_ref_with_seq

    # Control-flow ORDER (plan §1): apply_overrides -> registry guard -> ISO-date
    # validation -> SELECT-first idempotency -> WRITE-SCOPED sandbox gate ->
    # insert_cash. Validation ALWAYS precedes the write short-circuit so a
    # non-OOF ticker is rejected even under sandbox.

    # 1. Materialize the registry + the env (O1: out_of_framework_tickers + the
    #    schwab environment live in user-config.toml overrides only -- a bare
    #    ctx.obj['config'] read returns an EMPTY registry on the live system and
    #    would reject every ticker; the 18-E default-arg-diverges gotcha).
    cfg = apply_overrides(ctx.obj["config"])

    # 2. Normalize the ticker ONCE at the boundary (case-insensitive) + the
    #    registry guard -- ALWAYS, regardless of env.
    ticker = ticker.strip().upper()
    declared = tuple(
        getattr(
            getattr(cfg, "reconciliation", None), "out_of_framework_tickers", ()
        )
        or ()
    )
    if ticker not in declared:
        raise click.ClickException(
            f"{ticker} is not an out-of-framework ticker "
            f"([reconciliation] out_of_framework_tickers in user-config.toml). "
            f"A regular swing position is journaled as a normal trade, not an "
            f"OOF transfer-out. Declared: {list(declared) or '(none)'}."
        )

    # Reject non-finite OR non-positive cost (Codex R1 Major 2 -- measurement-
    # core): inf passes `<= 0` AND the SQLite `amount >= 0` CHECK, so a
    # non-finite withdraw would propagate a non-finite ledger and SUPPRESS the
    # equity-coherence eval; nan fails the CHECK -> IntegrityError mis-reported
    # as a dedup no-op. Guard finiteness BEFORE the write.
    if not math.isfinite(cost) or cost <= 0:
        raise click.ClickException(
            f"--cost must be a finite number > 0; got {cost}"
        )

    # 3. Resolve + ISO-validate the date (mirror journal_cash_cmd:1732-1744).
    date_str = date_str or _date.today().isoformat()
    _ok = len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-"
    if _ok:
        try:
            _date.fromisoformat(date_str)
        except ValueError:
            _ok = False
    if not _ok:
        raise click.ClickException(
            f"--date must be a valid YYYY-MM-DD; got {date_str!r}"
        )

    # The CANONICAL (seq-1, bare) ref. _build_oof_ref rejects a colon-bearing
    # ticker (R4-MAJOR-2); wrap its ValueError as a clean ClickException (the
    # service-ValueError-at-the-CLI-boundary discipline) rather than a traceback.
    try:
        canonical_ref = _build_oof_ref(ticker, date_str)
    except ValueError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    note = f"out-of-framework buy: {ticker} (swing cash transfer-out)"

    def _collision_error(existing, *, attempted_ref: str) -> click.ClickException:
        """FAIL LOUD on a sentinel-ref collision (RD course-correction, brief
        e4ae1459). The sentinel ref is keyed on (ticker, date) only -- it does
        NOT encode the cost -- so a bare re-run, OR a legitimately-distinct second
        same-day buy, collides. A silent 'already recorded' no-op would SILENTLY
        DROP a distinct second buy from the ledger (a measurement-core coherence
        drift). Reject with an actionable message: name the existing row + ref and
        point to --force. Shared by the SELECT-first path AND the IntegrityError
        belt so a TOCTOU race fails loud identically (NEVER a silent no-op)."""
        return click.ClickException(
            f"an oof-buy for {ticker} on {date_str} already exists "
            f"(#{existing.id}, ref={attempted_ref}, "
            f"${float(existing.amount):.2f}); nothing was recorded. If this is a "
            f"distinct second buy, pass --force (records it under a separate ref); "
            f"otherwise this was a duplicate -- no action needed."
        )

    def _next_free_ref(conn) -> str:
        """Pick the next free OOF ref for --force, deterministically: start at the
        canonical bare ref (seq 1) and increment the #<seq> suffix until a free
        ref is found. So --force on a FIRST-ever buy uses the canonical bare ref
        (nothing to disambiguate against); a second --force buy uses #2, a third
        #3, and so on. The disambiguated ref is STILL a canonical OOF sentinel
        (recognized by the step-7 matcher) so the row STILL self-reconciles. A
        bound guards against an unbounded loop (a four-figure ceiling is far
        beyond any realistic same-day OOF-buy count)."""
        for seq in range(1, 10_000):
            candidate = _oof_ref_with_seq(ticker, date_str, seq)
            if find_by_ref(conn, candidate) is None:
                return candidate
        raise click.ClickException(
            f"too many OOF buys already recorded for {ticker} on {date_str}; "
            f"refusing to allocate another disambiguated ref."
        )

    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `_insert`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        # 4. Resolve the target ref + the idempotency policy (FAIL LOUD, amended
        #    brief §4). The partial unique index ux_cash_ref makes the ref unique;
        #    surface a clean rejection, not an IntegrityError traceback.
        if force:
            # --force: record a genuinely-distinct second same-key buy under the
            # next free disambiguated ref (no collision possible -- the chosen ref
            # is provably free).
            ref = _next_free_ref(conn)
        else:
            # No --force: the canonical ref. A collision -> FAIL LOUD (no silent
            # drop): the operator learns nothing was recorded + how to record a
            # genuinely-distinct second buy.
            ref = canonical_ref
            existing = find_by_ref(conn, ref)
            if existing is not None:
                raise _collision_error(existing, attempted_ref=ref)

        # 5. WRITE-SCOPED sandbox gate (LAST gate before the write; mirror the
        #    canonical domain-row gate pipeline_steps.py:292). cash_movements is a
        #    DOMAIN row -> under a non-production env, audit-only (echo advisory,
        #    no row written).
        environment = cfg.integrations.schwab.environment
        if environment != "production":
            click.echo(
                f"sandbox (environment={environment!r}): OOF transfer-out for "
                f"{ticker} (${cost:.2f}) NOT recorded (domain write "
                f"short-circuited; audit-only)."
            )
            return

        # 6. The domain write (production only).
        def _insert(target_ref: str) -> int:
            with conn:
                return insert_cash(conn, CashMovement(
                    id=None, date=date_str, kind="withdraw", amount=cost,
                    ref=target_ref, note=note,
                ))

        try:
            cid = _insert(ref)
        except sqlite3.IntegrityError:
            # Belt for a TOCTOU race past the resolution step (ux_cash_ref).
            # Branch by --force (Codex R1 course-correction MINOR-1):
            #   - --force: the next-free seq was taken between _next_free_ref and
            #     the insert (a concurrent --force run won). The operator ALREADY
            #     asked for a distinct second buy, so RE-ALLOCATE the next free ref
            #     and retry ONCE -- telling them to "pass --force" (which they did)
            #     would be wrong. A second collision -> fail loud (race storm).
            #   - no --force: RE-FETCH + FAIL LOUD with the same actionable
            #     collision error (amended brief §4 item 3) -- consistent with the
            #     SELECT-first path; NEVER a silent no-op.
            # If the row is somehow gone (not our unique-ref case), re-raise.
            if force:
                ref = _next_free_ref(conn)
                try:
                    cid = _insert(ref)
                except sqlite3.IntegrityError:
                    raise click.ClickException(
                        f"could not allocate a distinct OOF ref for {ticker} on "
                        f"{date_str} (concurrent --force writes); nothing was "
                        f"recorded. Re-run `swing journal oof-buy ... --force`."
                    ) from None
            else:
                raced = find_by_ref(conn, ref)
                if raced is None:
                    raise
                raise _collision_error(raced, attempted_ref=ref) from None
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    click.echo(
        f"OOF transfer-out #{cid}: {ticker} ${cost:.2f} on {date_str} "
        f"(ref={ref}). Swing ledger reduced by ${cost:.2f}."
    )


@journal_group.command("cash-void")
@click.argument("cash_movement_id", type=int)
@click.option(
    "--reason", "reason", required=True,
    help="Why this cash movement is being voided (stored in the void row's "
         "note; required, non-empty).",
)
@click.option(
    "--date", "date_str", default=None,
    help="YYYY-MM-DD for the reversing row; defaults to the ORIGINAL row's date.",
)
@click.pass_context
def journal_cash_void_cmd(ctx, cash_movement_id, reason, date_str):
    """Void an erroneous cash_movement by recording a REVERSING entry.

    `cash_movements` is append-only -- there is no delete. To correct a
    fat-finger / duplicate / superseded cash movement, this records a REVERSING
    cash_movement that nets the original to 0 on the swing ledger: a `deposit`
    reversing a `withdraw`/`fee` (the original SUBTRACTED), or a `withdraw`
    reversing a `deposit`/`interest`/`dividend` (the original ADDED); same
    amount; ref `void:<original_id>`; note `VOID #<id>: <reason>`. The original
    row is NOT deleted (the ledger stays append-only) -- the void is a reversing
    entry. The step-7 reconciliation matcher recognizes the `void:` ref as
    self-sourced (a void row has no Schwab counterpart) and never fires a
    recurring cash_movement_mismatch for it.

    IDEMPOTENCY = FAIL LOUD, FLAT, NO --force (RD course-correction): the ref is
    a deterministic function of the original id, so a second `cash-void <id>`
    produces the IDENTICAL ref void:<id> -> the partial unique index ux_cash_ref
    rejects it. There is NO legitimate double-void of the same id, so voiding an
    already-voided id is REJECTED with an actionable message naming the existing
    void row (NOT a silent no-op, NOT an escape hatch). A void-of-a-void (the
    target is itself a void entry) is rejected too (V1 keeps the chain flat).
    """
    from datetime import date as _date

    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.data.models import CashMovement
    from swing.data.repos.cash import find_by_id, find_by_ref, insert_cash
    from swing.trades.entry import ascii_safe
    from swing.trades.equity import _CASH_ADD_KINDS
    from swing.trades.schwab_reconciliation import (
        _build_void_ref,
        _is_void_sentinel_ref,
    )

    # Control-flow ORDER (plan section 1): apply_overrides -> --reason validation ->
    # --date validation -> find_by_id fetch (not-found / void-of-a-void rejects)
    # -> SELECT-first idempotency -> WRITE-SCOPED sandbox gate -> insert_cash +
    # the IntegrityError belt. Validation ALWAYS precedes the write short-circuit
    # so a not-found / void-of-a-void / empty-reason / already-voided id is
    # rejected even under sandbox.

    # 1. Materialize the env for the sandbox gate (O2: integrations.schwab.
    #    environment lives in user-config.toml overrides only -- a bare
    #    ctx.obj['config'] read returns the base 'production' default and would
    #    IGNORE a sandbox override -> the gate would write a domain row under
    #    sandbox; the 18-E default-arg-diverges gotcha). Unlike oof-buy, the env
    #    read is the ONLY reason this command calls apply_overrides (no registry).
    cfg = apply_overrides(ctx.obj["config"])

    # 2. --reason non-empty (the audit trail lives in the note) -- ALWAYS.
    reason_clean = (reason or "").strip()
    if not reason_clean:
        raise click.ClickException("--reason must be a non-empty description.")

    # 3. Optional --date ISO validation (mirror journal_cash_cmd) -- ALWAYS. The
    #    void row's date defaults to the ORIGINAL row's date when omitted (the
    #    correction belongs with the error's period); resolved after the fetch.
    if date_str is not None:
        _ok = len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-"
        if _ok:
            try:
                _date.fromisoformat(date_str)
            except ValueError:
                _ok = False
        if not _ok:
            raise click.ClickException(
                f"--date must be a valid YYYY-MM-DD; got {date_str!r}"
            )

    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound once `insert_cash`'s
    # `with conn:` has committed; `pending_refusal` is whichever typed
    # refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        # 4. Fetch the original; reject not-found + void-of-a-void -- ALWAYS.
        original = find_by_id(conn, cash_movement_id)
        if original is None:
            raise click.ClickException(
                f"no cash_movement with id {cash_movement_id}; nothing to void."
            )
        if _is_void_sentinel_ref(original.ref):
            raise click.ClickException(
                f"cash_movement #{cash_movement_id} is itself a void entry "
                f"(ref={original.ref}); a void-of-a-void is not allowed. Void "
                f"the ORIGINAL row instead."
            )

        # Reject a non-finite / non-positive ORIGINAL amount (Codex R1-MAJOR-2 --
        # measurement-core). The 0029 `amount >= 0` CHECK accepts `+inf` and
        # CashMovement.__post_init__ does not validate the amount, so a poisoned
        # original (e.g. an inf withdraw that slipped through `journal cash`)
        # could reach here; copying it into the reversing row would sum the pair
        # to `-inf + inf = NaN` in net_cash_movements -> current_equity is NOT
        # restored and the coherence eval is SUPPRESSED (the opposite of a
        # trustworthy signal). Fail loud BEFORE deriving the reversing row.
        import math
        if not math.isfinite(float(original.amount)) or float(original.amount) <= 0:
            raise click.ClickException(
                f"cash_movement #{cash_movement_id} has a non-finite or "
                f"non-positive amount ({original.amount!r}); refusing to void "
                f"(a reversing entry could not restore current_equity). Correct "
                f"the underlying row out-of-band first."
            )

        # The reversing kind = the equity NEGATION of the original's sign-class
        # (plan section 1 table): an ADD kind (deposit/interest/dividend) reverses with
        # a withdraw; a SUB kind (withdraw/fee) reverses with a deposit. Sourced
        # from equity.py's _CASH_ADD_KINDS partition -- the SAME partition
        # net_cash_movements applies -- so the negation can never silently
        # diverge from the equity composition (the Arc-6 shared-predicate
        # lesson; this is measurement-core). A wrong negation would DOUBLE the
        # offset (V-KIND distinguishes). The 5-enum CHECK + the CashMovement
        # validator guarantee original.kind is one of the 5, so the binary
        # ADD/SUB split is total.
        reversing_kind = (
            "withdraw" if original.kind in _CASH_ADD_KINDS else "deposit"
        )
        resolved_date = date_str or original.date

        # The CANONICAL void ref. _build_void_ref rejects a non-positive id; wrap
        # its ValueError as a clean ClickException (the service-ValueError-at-the-
        # CLI-boundary discipline) rather than a traceback. (A click type=int
        # positional already constrains the input, but a 0/negative arg reaches
        # here.)
        try:
            void_ref = _build_void_ref(cash_movement_id)
        except ValueError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        note = f"VOID #{cash_movement_id}: {reason_clean}"

        def _collision_error(existing) -> click.ClickException:
            """FAIL LOUD on a void-ref collision (the original is ALREADY
            voided). There is NO legitimate double-void of the same id, so this
            is FLAT + unconditional -- name the existing void row + ref; NEVER a
            silent no-op, NEVER an escape hatch. Shared by the SELECT-first path
            AND the IntegrityError belt so a TOCTOU race fails loud identically.
            """
            return click.ClickException(
                f"cash_movement #{cash_movement_id} is already voided "
                f"(void row #{existing.id}, ref={void_ref}); nothing was "
                f"recorded. A cash movement can only be voided once."
            )

        # 5. SELECT-first idempotency (FAIL LOUD). ux_cash_ref makes void:<id>
        #    unique; surface a clean rejection, not an IntegrityError traceback.
        existing = find_by_ref(conn, void_ref)
        if existing is not None:
            raise _collision_error(existing)

        # 6. WRITE-SCOPED sandbox gate (the LAST gate before the write; mirror
        #    the canonical domain-row gate). cash_movements is a DOMAIN row ->
        #    under a non-production env, audit-only (echo advisory, no row).
        environment = cfg.integrations.schwab.environment
        if environment != "production":
            click.echo(
                f"sandbox (environment={environment!r}): void of cash_movement "
                f"#{cash_movement_id} NOT recorded (domain write "
                f"short-circuited; audit-only)."
            )
            return

        # 7. The domain write (production only) + the IntegrityError belt.
        try:
            with conn:
                vid = insert_cash(conn, CashMovement(
                    id=None, date=resolved_date, kind=reversing_kind,
                    amount=original.amount, ref=void_ref, note=note,
                ))
        except sqlite3.IntegrityError:
            # Belt for a TOCTOU race past the SELECT-first (ux_cash_ref): re-fetch
            # the row that won the race + FAIL LOUD with the same collision error
            # (consistent with the SELECT-first path; NEVER a silent no-op). If
            # the row is somehow gone (not our unique-ref case), re-raise.
            raced = find_by_ref(conn, void_ref)
            if raced is None:
                raise
            raise _collision_error(raced) from None
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    click.echo(
        f"Voided cash_movement #{cash_movement_id} ({original.kind} "
        f"${float(original.amount):.2f}) via {reversing_kind} #{vid} "
        f"(ref={void_ref}) on {resolved_date}. {reason_clean}"
    )


@journal_group.command("correct-entry-date")
@click.argument("trade_id", type=int)
@click.option(
    "--to", "to_date", required=True,
    help=(
        "YYYY-MM-DD the trade actually executed on. This is a CONFIRMATION, "
        "not the source: the service DERIVES the date from the cited "
        "discrepancy's own execution evidence and refuses unless --to equals "
        "it."
    ),
)
@click.option(
    "--discrepancy", "discrepancy_id", type=int, required=True,
    help=(
        "The reconciliation discrepancy that motivated the correction. "
        "Required -- reconciliation_corrections declares discrepancy_id and "
        "reconciliation_run_id NOT NULL, so a correction cannot float."
    ),
)
@click.option(
    "--reason", "reason", required=True,
    help="Why the recorded entry date is wrong (required, non-empty).",
)
@click.option(
    "--allow-active", "allow_active", is_flag=True, default=False,
    help=(
        "Acknowledge the consequences of correcting a LIVE position's entry "
        "date. Required for state entered/managing/partial_exited; the "
        "refusal prints the full consequence inventory."
    ),
)
@click.option(
    "--dry-run", "dry_run", is_flag=True, default=False,
    help="Validate, bind, and print before/after; write nothing.",
)
@click.pass_context
def journal_correct_entry_date_cmd(
    ctx, trade_id, to_date, discrepancy_id, reason, allow_active, dry_run,
):
    """Correct a recorded trades.entry_date under an audited, append-only trail.

    The D19 / `journal cash-void` precedent, one field over: CLI-only, no
    schema, reason-required. `entry_date` is fanned out by `record_entry`, so
    the correction moves the three values that carry the same defective date --
    trades.entry_date, the discrepancy's OWN bound entry fill's fill_datetime,
    and the reason='entered' watchlist_archive row's removed_date -- in ONE
    transaction, then recomputes the trade's fill aggregates and appends a
    reconciliation_corrections row plus a trade_events row.

    Correcting fills.fill_datetime is not optional: the session-distance guard
    that raises these findings measures against that column and never against
    trades.entry_date, so a trades-only correction would ship, be witnessed,
    and the very next reconciliation would re-raise the identical finding.

    trades.pre_trade_locked_at is DELIBERATELY LEFT ALONE (RD 2026-08-09). It
    is written as entry_date + 'T16:00:00' and equals exactly that on every
    live trade -- a synthetic restatement of the column under correction, not
    independent evidence -- so moving it would manufacture a lock time nothing
    supports. The resulting staleness is NAMED in the stored reason.

    This command does NOT resolve the discrepancy. Ordering is binding:
    correct first, resolve second, because the resolution's reason text
    asserts a correction that must already have happened. On success the
    command prints the ready-to-paste follow-up with the real correction id
    substituted.
    """
    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.trades.entry import ascii_safe
    from swing.trades.entry_date_correction import (
        EntryDateCorrectionError,
        correct_entry_date,
        preview_entry_date_correction,
    )

    cfg = apply_overrides(ctx.obj["config"])
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `correct_entry_date`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        if dry_run:
            try:
                preview = preview_entry_date_correction(
                    conn, trade_id=trade_id, to_date=to_date,
                    discrepancy_id=discrepancy_id, reason=reason,
                    allow_active=allow_active,
                )
            except EntryDateCorrectionError as exc:
                raise click.ClickException(ascii_safe(str(exc))) from exc
            click.echo(
                f"DRY RUN -- nothing written. trade {preview.trade_id} "
                f"({preview.ticker}, state={preview.state}), discrepancy "
                f"{preview.discrepancy_id}, fill {preview.fill_id}, "
                f"watchlist_archive row {preview.watchlist_archive_id}."
            )
            click.echo(f"Server-derived target date: {preview.target_date}")
            click.echo("")
            click.echo("  field                             before -> after")
            for fname in preview.pre_values:
                click.echo(
                    f"  {fname:<33} {preview.pre_values[fname]} -> "
                    f"{preview.post_values[fname]}"
                )
            click.echo("")
            click.echo("  aggregate                         before -> after")
            for agg, val in preview.aggregates_before.items():
                click.echo(
                    f"  trades.{agg:<26} {val} -> (recomputed on apply)"
                )
            if preview.pre_trade_locked_at_left_stale is not None:
                click.echo("")
                click.echo(
                    "  trades.pre_trade_locked_at stays at "
                    f"{preview.pre_trade_locked_at_left_stale} and becomes a "
                    "LABELLED stale derivative of the pre-correction "
                    "entry_date (RD 2026-08-09). It is not moved because it "
                    "is derived from the very column being corrected."
                )
            if preview.allow_active_used:
                click.echo("")
                click.echo("  --allow-active consequences:")
                for item in preview.active_trade_consequences:
                    click.echo(f"    {item}")
            return

        try:
            result = correct_entry_date(
                conn, trade_id=trade_id, to_date=to_date,
                discrepancy_id=discrepancy_id, reason=reason,
                allow_active=allow_active,
            )
        except EntryDateCorrectionError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    click.echo(
        f"correction {result.correction_id} applied to trade "
        f"{result.trade_id} (entry_date {result.pre_entry_date} -> "
        f"{result.target_date}; fill {result.fill_id}; watchlist_archive row "
        f"{result.watchlist_archive_id})."
    )
    click.echo("")
    click.echo("Next, close the finding that motivated it:")
    click.echo("")
    click.echo(f"  {result.follow_up_command}")


def _fmt_basis(value: float) -> str:
    """A price at >= 2 dp, never rounding away a digit it carries (13.0 ->
    13.00, 12.305 -> 12.305). Display only; nothing compares on it."""
    two = f"{value:.2f}"
    return two if float(two) == value else repr(value)


def _fmt_realized_r(value: float | None, undefined_reason: str | None) -> str:
    """A realized R at 4 dp, or -- where the formula returned ``None`` --
    ``undefined (<reason>)`` (R1-01): never a traceback, never a number the
    formula did not produce."""
    if value is None:
        return f"undefined ({undefined_reason})"
    return f"{value:.4f}"


def _echo_entry_price_sync_view(view, anchor_id: int | None) -> None:
    """The D113 dry run (ASCII only: cp1252 stdout)."""
    from swing.trades.entry import ascii_safe

    def line(text: str) -> None:
        click.echo(ascii_safe(text))

    line(f"DRY RUN -- nothing written. trade {view.trade_id} ({view.ticker}, "
         f"state={view.state}, voided={'yes' if view.voided else 'no'})")
    for fill_id, qty, price in view.entry_fills:
        line(f"  entry fill {fill_id}: {qty!r} @ {price!r}")
    line(f"  entry-fill VWAP: {view.vwap!r}")
    line(f"  stored rule: {view.stored_rule}; stored value: {view.stored!r}")
    line(f"  entry_price {view.pre!r} -> {view.stored!r}")
    line(f"  A-5 difference: {view.diff_before!r} before -> "
         f"{view.diff_after!r} after (tolerance {view.tolerance!r})")
    line(f"  risk/share: {view.risk_old:.2f} -> {view.risk_new:.2f}")
    line(f"  +1R: {view.plus1r_old:.2f} -> {view.plus1r_new:.2f}")
    line(f"  +2R: {view.plus2r_old:.2f} -> {view.plus2r_new:.2f}")
    if view.has_exit_fills:
        old = "typed" if view.prior_sync_head is None else "prior"
        line(f"  realized R ({old} basis {_fmt_basis(view.pre)}): "
             + _fmt_realized_r(view.realized_R_old,
                               view.realized_R_old_undefined_reason))
        line(f"  realized R (position basis {_fmt_basis(view.stored)}): "
             + _fmt_realized_r(view.realized_R_new,
                               view.realized_R_new_undefined_reason))
        line(f"  cohort label: hypothesis_label={view.hypothesis_label} "
             f"entry_intent={view.entry_intent}")
    line("  review_log rows that would be superseded: "
         + (", ".join(str(i) for i in view.review_log_ids) or "none"))
    line("  prior sync head that would be superseded: "
         + ("none" if view.prior_sync_head is None
            else str(view.prior_sync_head)))
    line(f"  {view.seam_text}")
    line("  WILL-RESOLVE: "
         + (", ".join(str(i) for i in view.will_resolve) or "none"))
    for row in view.stays_open:
        line(f"  STAYS-OPEN {row.discrepancy_id}: {row.reason}; close it "
             f"with: {row.resolve_command}")
    line(f"  candidates (newest first): {list(view.candidate_anchor_ids)}")
    if view.apply_command is not None:
        line(f"  apply with: {view.apply_command}")
    else:
        line("  no apply command: no open divergence row on this trade is "
             "answered by this write; the next reconciliation run produces "
             "one: swing schwab fetch --orders, or the nightly pipeline")
    if anchor_id is not None:
        line(f"  anchor {anchor_id}: an open divergence row this write "
             "answers")


@journal_group.command("sync-entry-price")
@click.argument("trade_id", type=int)
@click.option(
    "--discrepancy-id", "discrepancy_id", type=int, default=None,
    help=(
        "The open fills-vs-trades divergence row of this trade that the "
        "write answers; the correction row cites it. Required to apply; "
        "optional with --dry-run (validated when given). The dry run prints "
        "the candidates and the exact apply command."
    ),
)
@click.option(
    "--reason", "reason", default=None,
    help="Why (required to apply; recorded on the correction row).",
)
@click.option(
    "--dry-run", "dry_run", is_flag=True, default=False,
    help="Print exactly what would change; write nothing.",
)
@click.pass_context
def journal_sync_entry_price_cmd(ctx, trade_id, discrepancy_id, reason,
                                 dry_run):
    """Set trades.entry_price to the trade's entry-fill VWAP (D113).

    RD's ruling (2026-12-12): trades.entry_price is the POSITION's entry
    price, the entry-fill VWAP. One audited write: the column, an
    append-only reconciliation_corrections row (pre-image = the old price),
    the fills-vs-trades divergence rows that the write answers resolved
    (only those), and a trade_events row. Refuses, naming its reason: no
    such trade; a voided trade; no entry fill; a non-finite VWAP; nothing to
    do (and then names the open rows and the command that closes each); an
    anchor that is not an open divergence row this write answers.
    """
    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.trades.entry import ascii_safe
    from swing.trades.entry_price_sync import (
        EntryPriceSyncRefused,
        _check_anchor,
        compute_entry_price_sync_view,
        sync_entry_price,
    )
    from swing.trades.reconciliation_auto_correct import (
        CallerHeldTransactionError,
    )

    cfg = apply_overrides(ctx.obj["config"])
    conn = connect(cfg.paths.db_path)
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        if dry_run:
            try:
                view = compute_entry_price_sync_view(conn, trade_id=trade_id)
                if discrepancy_id is not None:
                    _check_anchor(conn, view, discrepancy_id)
            except EntryPriceSyncRefused as exc:
                raise click.ClickException(ascii_safe(str(exc))) from exc
            _echo_entry_price_sync_view(view, discrepancy_id)
            return
        try:
            result = sync_entry_price(
                conn, trade_id=trade_id, discrepancy_id=discrepancy_id,
                reason=reason or "",
            )
        except (EntryPriceSyncRefused, CallerHeldTransactionError) as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    def line(text: str) -> None:
        click.echo(ascii_safe(text))

    line(f"correction {result.correction_id} applied: trade "
         f"{result.trade_id} entry_price {result.pre!r} -> "
         f"{result.stored!r} (stored rule {result.stored_rule})")
    line("  prior sync head superseded: "
         + ("none" if result.prior_sync_head is None
            else str(result.prior_sync_head)))
    line("  resolved divergence rows: "
         + (", ".join(str(i) for i in result.answered_ids) or "none"))
    for row in result.left_open:
        line(f"  STAYS-OPEN {row.discrepancy_id}: {row.reason}; close it "
             f"with: {row.resolve_command}")
    line("  review_log rows superseded: "
         + (", ".join(str(i) for i in result.review_log_ids) or "none"))
    line(f"  {result.seam_text}")


# The display order for the three cohort keys. Spelled once so the dry-run
# table and the apply summary cannot drift apart, and taken from the model's
# own manifest so it cannot drift from what a correction may touch.
COHORT_FIELD_ORDER: tuple[str, ...] = PROVENANCE_CORRECTED_FIELDS


def _echo_admission_tier(view) -> None:
    """Print WHICH AUTHORITY admitted this correction, and its citation.

    Spelled once and called from BOTH the dry run and the apply, so the two
    surfaces cannot drift apart about what they show the operator -- the same
    reason `COHORT_FIELD_ORDER` exists one line up.

    The tier is DETECTED from the record and never chosen (plan S2.7): under
    `latch_ladder` the citation is FORCED to the fire an append-only broker
    acceptance created, so there is nothing for an operator to select. The
    four ids and the probe's admission basis are printed because a correction
    whose authority is invisible at the surface is one he cannot audit.

    ASCII only -- Windows cp1252 stdout crashes on the arrows and section
    signs that would otherwise be natural here.
    """
    tier = getattr(view, "admission_tier", PROVENANCE_ADMISSION_TIER_LAST_WORD)
    kind = getattr(view, "correction_kind",
                   PROVENANCE_CORRECTION_KIND_FILL_UNSET)
    click.echo(f"  correction kind               {kind}")
    click.echo(f"  admission tier                {tier}")
    if tier == PROVENANCE_ADMISSION_TIER_LAST_WORD:
        click.echo(
            "                                (the framework's LAST WORD "
            "before the fill; no accepted latch order)")
        return
    # sg-label T1.3 (D104): a `last_fire` row (kinds 2 and 3) cites NO latch
    # -- every latch column is NULL by the citation trigger (0042, 0043) --
    # so it must not fall through to the latch rows below, which would print
    # it as a latch admission with four `None`s. The line is shared by both
    # kinds (plan B4).
    if tier == PROVENANCE_ADMISSION_TIER_LAST_FIRE:
        click.echo(
            "                                (the ticker's LAST narrow-rule "
            "fire before the fill; no accepted latch order; no "
            "recommendation cited)")
        return
    click.echo(
        f"  cited latch link              {view.cited_latch_link_id} "
        f"(broker order {view.cited_latch_broker_order_id})")
    click.echo(
        f"  cited latch intents           place "
        f"{view.cited_latch_place_intent_id}, validity "
        f"{view.cited_latch_validity_intent_id}")
    click.echo(
        f"  probe admission basis         "
        f"{getattr(view, 'cited_latch_admission_basis', None)}")
    # 22-A2: a `latch_ladder_tier2` admission prints the four criteria it
    # PASSED, one per line, and the interval prose -- both read off the ONE
    # blob the row carries (the service's `_tier2_surface`), never re-derived
    # here. Empty for every other tier, so nothing prints.
    clauses = getattr(view, "tier2_clauses", ()) or ()
    for criterion, verdict in clauses:
        click.echo(f"  {criterion}: {verdict}")
    prose = getattr(view, "tier2_interval_prose", None)
    if prose:
        click.echo(f"  {'uncovered window':<30}{prose}")


def _echo_tier2_note(view) -> None:
    """E-18: evidence supplied against an ALREADY-APPLIED trade is not
    re-evaluated; say where the read-time verdict lives. ASCII only."""
    note = getattr(view, "tier2_note", None)
    if note:
        click.echo(f"  NOTE: {note}")


# What a kind that cites NO daily_recommendations row prints in its place
# (D108 B4). Keyed by the models constants, so the set it covers is checked
# against PROVENANCE_KINDS_CITING_NO_RECOMMENDATION at import.
_NO_RECOMMENDATION_CITATION: dict[str, str] = {
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE: "(none: watch-fire relabel)",
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET: "(none: watch-fire fill)",
}
if set(_NO_RECOMMENDATION_CITATION) != PROVENANCE_KINDS_CITING_NO_RECOMMENDATION:
    raise AssertionError(
        "_NO_RECOMMENDATION_CITATION must cover exactly "
        "PROVENANCE_KINDS_CITING_NO_RECOMMENDATION")


def _recommendation_citation(kind, rec_id, rec_date) -> str:
    """The recommendation half of a citation, by KIND (sg-label T1.3).

    Kinds 2 and 3 cite NO daily_recommendations row (the presence CHECK,
    0042 and 0043), and printing their NULLs would read as a citation of row
    `None`. ASCII only."""
    if kind in PROVENANCE_KINDS_CITING_NO_RECOMMENDATION:
        return _NO_RECOMMENDATION_CITATION[kind]
    return f"{rec_id} (action session {rec_date})"


_CURRENT_REGISTRY_LABEL_LINE = (
    "  current-registry label for this night (the entry form's; not "
    "written): ")


def _kind3_current_registry_label(
    conn, cfg, *, trade_id: int, fill_session: str, fire_candidate_id: int,
) -> str:
    """`L-RD-F14` (D108 B4): the label the ENTRY FORM offers today for the
    night kind 3 cites -- ``list_decision_nights`` at the fill session, the
    night whose candidate is the fire -- printed beside the AS-OF label kind
    3 writes, so the copy pre-run can compare the two. Called with NO
    transaction open (the progress read refuses a caller-held one); a raced
    read prints the prefill text in the label's place. Never written."""
    from swing.data.repos.trades import get_trade
    from swing.metrics.cohort import CohortReadRacedError
    from swing.recommendations import hypothesis_prefill

    trade = get_trade(conn, trade_id)
    try:
        nights = hypothesis_prefill.list_decision_nights(
            conn, ticker=str(trade.ticker), entry_date=fill_session,
            starting_equity=cfg.account.starting_equity)
    except CohortReadRacedError:
        return hypothesis_prefill.PREFILL_UNAVAILABLE_TEXT
    night = next((n for n in nights if n.candidate_id == fire_candidate_id),
                 None)
    if night is None:
        return "(the entry form offers no night for this fire)"
    if night.label is None:
        return "(no current-registry match)"
    return night.label


def _contained_registry_label(read: Callable[[], str]) -> str:
    """E17 (`L-CHARC-U5`): a display-only read that follows the commit never
    decides whether the report prints. ``read`` is the WHOLE display block --
    on the apply the stored-row read AND the registry read, on the dry run
    the registry read -- and both paths come through here so they read
    alike. ``Exception`` is contained and its class takes the label's place;
    an interrupt (a ``BaseException`` that is not an ``Exception``) is never
    contained. A raced read is answered inside the block, with
    ``PREFILL_UNAVAILABLE_TEXT``, before this sees anything."""
    try:
        return read()
    except Exception as exc:  # noqa: BLE001 -- display only, named below
        return ("(current-registry label unavailable: "
                f"{type(exc).__name__})")


@journal_group.command("correct-cohort-provenance")
@click.argument("trade_id", type=int)
# NOT `required=True` since sg-label T1.3: the command has TWO modes and the
# body enforces exactly one -- (--cited-candidate AND --cited-recommendation)
# XOR --cite-fire-candidate -- as a click.UsageError.
@click.option(
    "--cited-candidate", "cited_candidate_id", type=int, required=False,
    default=None,
    help=(
        "The candidates.id this trade's cohort keys are DERIVED FROM. Must be "
        "an `aplus` row. WHICH row is admissible depends on the authority: "
        "with NO accepted latch order it must be the framework's LAST WORD "
        "before the entry fill; with one, it must be that order's OWN fire, "
        "which is allowed to have drifted out of the current bucket."
    ),
)
@click.option(
    "--cited-recommendation", "cited_recommendation_id", type=int,
    required=False, default=None,
    help=(
        "The daily_recommendations.id cited. This CONFIRMS the today_decision "
        "row derived from the candidate's own evaluation run; it never "
        "selects it."
    ),
)
# NOT `required=True`, and this is the one place the CLI could silently void a
# service-level guarantee. The refusal ladder promises that an already-applied
# replay returns its existing correction id BEFORE any payload is inspected --
# including with no reason at all. Click rejects a missing required option
# during PARSING, before the command body runs, so `required=True` would make
# that promise true for direct service calls and FALSE for the commissioned
# operator-facing surface: the operator replaying a correction would get
# "Missing option '--reason'" instead of the existing id. A service-level test
# passes under either declaration and therefore cannot pin this.
@click.option(
    "--reason", "reason", required=False, default=None,
    help=(
        "Why the cohort keys are empty and why this citation is the right one "
        "(required, non-empty, on the path that WRITES)."
    ),
)
@click.option(
    "--dry-run", "dry_run", is_flag=True, default=False,
    help="Full validation + before/after + the exact derived label; writes nothing.",
)
# 22-A2 (Task 8). Declared LAST so it is the last entry of `cmd.params` (the
# manifest the CLI test reads). NO `exists=True` and NO parsing here: click
# existence-checks and rejects DURING PARSING, before the command body runs, so
# a missing file on an ALREADY-APPLIED trade would exit 2 instead of returning
# the existing correction id -- the same reason `--reason` is not required.
# The service owns every check on this file (E-6) and consults its result only
# at rung 9's escape, after SELECT-first.
@click.option(
    "--frozen-value-evidence", "frozen_value_evidence",
    type=click.Path(dir_okay=False, path_type=Path), default=None,
    help=(
        "Tier-2 evidence for a pre-barrier linked mandate: a JSON file with "
        "exactly three keys -- artifact_path, artifact_commit_sha, quoted_text "
        "-- naming WHERE the contemporaneous record of the frozen values is "
        "(a file at a commit on origin/main, and one WHOLE line of it quoted "
        "verbatim). It is a SELECTION: the ticker, session, pivot and "
        "invalidation values are never typed; the service reads them from the "
        "record and checks them against the cited candidate row."
    ),
)
# sg-label T1.3 (D104). Declared LAST, after `--frozen-value-evidence`, so the
# parameter manifest only APPENDS. Like the two citation ids it is a ROW ID,
# never a value: the label is derived from the cited row, and the service
# DERIVES the last fire itself -- this id only CONFIRMS it.
@click.option(
    "--cite-fire-candidate", "cite_fire_candidate_id", type=int,
    required=False, default=None,
    help=(
        "WATCH-FIRE mode (instead of --cited-candidate + "
        "--cited-recommendation): the candidates.id of the watch fire this "
        "by-design trade was entered on. The KIND is DETECTED from the "
        "trade and printed first: a pipeline_watch_manual trade is the "
        "watch-fire relabel, a manual_off_pipeline trade with no label and "
        "no candidate is the watch-fire fill. The service DERIVES the fire "
        "and refuses unless this id IS that row; the label is the fire's "
        "own."
    ),
)
@click.pass_context
def journal_correct_cohort_provenance_cmd(
    ctx, trade_id, cited_candidate_id, cited_recommendation_id, reason,
    dry_run, frozen_value_evidence, cite_fire_candidate_id,
):
    """Fill a trade's EMPTY cohort keys from the framework's own record.

    Writes trades.hypothesis_label, trades.candidate_id and
    trades.trade_origin on ONE trade, deriving every value from a
    STRUCTURALLY CITED pair of contemporaneous pipeline records and appending
    a provenance_corrections row whose schema refuses a correction without its
    citation.

    THERE IS DELIBERATELY NO --label, NO --origin AND NO --hypothesis OPTION.
    The surface takes no value parameter at all, so free-typing a cohort key
    is not refused at runtime -- it is UNREPRESENTABLE. The operator supplies
    two row ids and a reason; the framework supplies the values.

    A citation is admissible only if BOTH cited rows' own action_session_date
    does not POST-DATE the session of the trade's authoritative entry fill and
    the matched hypothesis was ACTIVE when the framework wrote the record.

    THE THIRD CONDITION DEPENDS ON THE AUTHORITY, and the tier is DETECTED
    from the record rather than chosen. Where the entry fill names no accepted
    latch order the tier is `last_word` and the cited candidate must be the
    framework's LAST WORD before the fill. Where it names one, the tier is
    `latch_ladder`: the citation is FORCED to that order's own fire -- which
    may have drifted out of the current bucket, because a mandate does not die
    of drift -- and the last-word ranking is not consulted at all.

    A latch order linked from a PRE-BARRIER fire is refused unless
    --frozen-value-evidence proves the fire's values were recorded before the
    fill; then the tier is `latch_ladder_tier2` and the four criteria it
    passed are printed one per line with the uncovered-window prose.

    V1 records provenance ONCE per trade. There is no re-correction path, so
    the --dry-run reading is the decision point.

    WATCH-FIRE RELABEL MODE (--cite-fire-candidate, migration 0042): for a
    pipeline_watch_manual trade with entry intent hypothesis_test_by_design
    whose label and candidate_id were stamped from the FILL night (the batch
    night), moves both to the ticker's LAST narrow-rule fire before the fill.
    The service derives that fire from the framework's record -- newest first
    over the ticker's five newest rows at or before the fill -- and the id
    given here only CONFIRMS it; a mismatch is refused naming both. No
    recommendation is cited, the origin is unchanged, and --reason is
    required on every path that is not a replay, --dry-run included. The
    two-id options and --frozen-value-evidence do not combine with it.

    WATCH-FIRE FILL (D108, migration 0043): the same flag, the kind DETECTED
    from the trade and printed as the first line. A manual_off_pipeline,
    by-design trade with no label and no candidate gets all three keys from
    the bounded watch fire the entry-night resolver reads at the fill
    session: the fire's as-of label, its candidate, and origin
    pipeline_watch_manual. The current-registry label the entry form would
    offer for that night is printed beside it and is not written.
    """
    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.data.repos.provenance_corrections import get_correction_for_trade
    from swing.trades.cohort_provenance_correction import (
        CohortProvenanceCorrectionError,
        correct_cohort_provenance,
        correct_fire_provenance,
        preview_cohort_provenance_correction,
        preview_fire_correction,
    )
    from swing.trades.entry import ascii_safe

    # EXACTLY ONE MODE, decided BEFORE any connection opens (sg-label T1.3).
    fire_mode = cite_fire_candidate_id is not None
    if fire_mode:
        if cited_candidate_id is not None or cited_recommendation_id is not None:
            raise click.UsageError(
                "--cite-fire-candidate is its own mode; do not combine it with "
                "--cited-candidate / --cited-recommendation.")
        if frozen_value_evidence is not None:
            raise click.UsageError(
                "--frozen-value-evidence belongs to the latch ladder's tier-2 "
                "escape; the watch-fire relabel (--cite-fire-candidate) "
                "refuses a latched fill and takes no evidence.")
    elif cited_candidate_id is None or cited_recommendation_id is None:
        raise click.UsageError(
            "give either BOTH --cited-candidate and --cited-recommendation, or "
            "--cite-fire-candidate (the watch-fire relabel).")

    cfg = apply_overrides(ctx.obj["config"])
    conn = connect(cfg.paths.db_path)
    # D108 B4: the fire mode wraps ANY service ValueError as a refusal (the
    # CLAUDE.md gotcha); the two-id mode keeps its typed catch, unchanged.
    refusals: tuple[type[BaseException], ...] = (
        (ValueError,) if fire_mode else (CohortProvenanceCorrectionError,))
    registry_label: str | None = None
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `correct_cohort_provenance`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        if dry_run:
            try:
                if fire_mode:
                    # The DETECTING entry point (D108 B4): kind 2 or kind 3,
                    # detected from the trade, never chosen.
                    preview = preview_fire_correction(
                        conn, trade_id=trade_id,
                        fire_candidate_id=cite_fire_candidate_id,
                        reason=reason, cfg=cfg)
                else:
                    preview = preview_cohort_provenance_correction(
                        conn, trade_id=trade_id,
                        cited_candidate_id=cited_candidate_id,
                        cited_recommendation_id=cited_recommendation_id,
                        reason=reason,
                        # 22-A: the config is what lets the ladder run at
                        # all. WITHOUT it the resolver returns `no_config`
                        # and every correction silently reports the
                        # `last_word` tier -- a true statement about a probe
                        # that never happened.
                        cfg=cfg,
                        frozen_value_evidence=frozen_value_evidence,
                    )
            except refusals as exc:
                raise click.ClickException(ascii_safe(str(exc))) from exc
            # The savepoint is unwound: the registry read runs with no
            # transaction open (kind 3 only), contained like the apply's (E17).
            if (preview.correction_kind
                    == PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET):
                registry_label = _contained_registry_label(
                    lambda: _kind3_current_registry_label(
                        conn, cfg, trade_id=preview.trade_id,
                        fill_session=preview.entry_fill_session_date,
                        fire_candidate_id=preview.cited_candidate_id))
            detection = getattr(preview, "detection", None)
            if detection is not None:
                click.echo(detection.first_line)
            if preview.already_applied_correction_id is not None:
                click.echo(
                    f"DRY RUN -- trade {preview.trade_id} ALREADY has "
                    f"provenance correction "
                    f"{preview.already_applied_correction_id}; the values "
                    "below are what is RECORDED, not a fresh derivation."
                )
                _echo_tier2_note(preview)
            else:
                click.echo(
                    f"DRY RUN -- nothing written. trade {preview.trade_id} "
                    f"({preview.ticker}, state={preview.state})."
                )
            click.echo(
                f"  cited candidates row          {preview.cited_candidate_id} "
                f"(action session {preview.candidate_action_session_date})"
            )
            click.echo(
                "  cited daily_recommendations   "
                + _recommendation_citation(
                    preview.correction_kind,
                    preview.cited_daily_recommendation_id,
                    preview.recommendation_action_session_date)
            )
            click.echo(
                f"  cited evaluation run          "
                f"{preview.cited_evaluation_run_id}"
            )
            click.echo(
                f"  cited pipeline run            "
                f"{preview.cited_pipeline_run_id}"
            )
            click.echo(
                f"  authoritative entry fill      {preview.entry_fill_id} "
                f"(session F = {preview.entry_fill_session_date})"
            )
            click.echo(
                f"  hypothesis                    "
                f"{preview.cited_hypothesis_id} "
                f"({preview.cited_hypothesis_name}), status-history row "
                f"{preview.cited_hypothesis_status_history_id}"
            )
            click.echo(
                f"  status window (UTC)           {preview.run_ts_utc} -> "
                f"{preview.status_window_upper_utc}"
            )
            click.echo(
                f"  status window (raw, local)    {preview.run_ts_raw} -> "
                f"{preview.pipeline_finished_ts_raw}"
            )
            click.echo(
                f"  derivation rule               "
                f"{preview.derivation_rule_version}"
            )
            _echo_admission_tier(preview)
            click.echo("")
            click.echo("  field                        before -> after")
            for fname in COHORT_FIELD_ORDER:
                click.echo(
                    f"  {fname:<28} {preview.pre_values[fname]!r} -> "
                    f"{preview.post_values[fname]!r}"
                )
                if (fname == "trades.hypothesis_label"
                        and registry_label is not None):
                    click.echo(ascii_safe(
                        _CURRENT_REGISTRY_LABEL_LINE + registry_label))
            if preview.na_criterion_suffix_note:
                click.echo("")
                click.echo(f"  NOTE: {preview.na_criterion_suffix_note}")
            click.echo("")
            click.echo(
                "  V1 records provenance ONCE per trade; there is no "
                "supported re-correction path, so THIS reading is the "
                "decision point."
            )
            return

        try:
            if fire_mode:
                result = correct_fire_provenance(
                    conn, trade_id=trade_id,
                    fire_candidate_id=cite_fire_candidate_id,
                    reason=reason, cfg=cfg)
            else:
                result = correct_cohort_provenance(
                    conn, trade_id=trade_id,
                    cited_candidate_id=cited_candidate_id,
                    cited_recommendation_id=cited_recommendation_id,
                    reason=reason,
                    cfg=cfg,
                    frozen_value_evidence=frozen_value_evidence,
                )
        except refusals as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        # 22-F R1-05 (CHARC): an already-applied correction is a no-op
        # the service REPORTS; nothing was written.
        durable = not result.already_applied
        # The apply has COMMITTED: the registry read runs with no
        # transaction open, on the session the row froze (kind 3 only). It is
        # display only, so the WHOLE block -- the stored-row read and the
        # registry read -- is contained and never decides whether the report
        # prints (E17).
        if (durable and result.correction_kind
                == PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET):
            def _post_commit_label() -> str:
                stored = get_correction_for_trade(conn, result.trade_id)
                return _kind3_current_registry_label(
                    conn, cfg, trade_id=result.trade_id,
                    fill_session=str(stored.entry_fill_session_date),
                    fire_candidate_id=int(result.cited_candidate_id))

            registry_label = _contained_registry_label(_post_commit_label)
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    detection = getattr(result, "detection", None)
    if detection is not None:
        click.echo(detection.first_line)
    if result.already_applied:
        click.echo(
            f"ALREADY APPLIED -- trade {result.trade_id} already carries "
            f"provenance correction {result.correction_id} citing candidate "
            f"{result.cited_candidate_id} and daily_recommendations row "
            + (_recommendation_citation(result.correction_kind, None, None)
               if result.correction_kind
               in PROVENANCE_KINDS_CITING_NO_RECOMMENDATION
               else str(result.cited_daily_recommendation_id))
            + ". Nothing was written."
        )
        _echo_tier2_note(result)
    else:
        click.echo(
            f"provenance correction {result.correction_id} applied to trade "
            f"{result.trade_id}."
        )
        # THE ANCHORS THIS APPLY ACTUALLY USED, printed at the moment of the
        # write. The dry run and the apply are separate commands and the apply
        # re-runs the whole authorization ladder, so it can never write on
        # stale inputs -- but the operator could still be shown one reading and
        # get another outcome. Printing the citation here makes a divergence
        # from the dry-run reading visible where he can act on it.
        click.echo(
            f"  cited candidates {result.cited_candidate_id} + "
            "daily_recommendations "
            + (_recommendation_citation(result.correction_kind, None, None)
               if result.correction_kind
               in PROVENANCE_KINDS_CITING_NO_RECOMMENDATION
               else str(result.cited_daily_recommendation_id))
        )
        _echo_admission_tier(result)
        for fname in COHORT_FIELD_ORDER:
            click.echo(
                f"  {fname:<28} {result.pre_values[fname]!r} -> "
                f"{result.applied_values[fname]!r}"
            )
            if (fname == "trades.hypothesis_label"
                    and registry_label is not None):
                click.echo(ascii_safe(
                    _CURRENT_REGISTRY_LABEL_LINE + registry_label))
    click.echo("")
    click.echo("Read it back with:")
    click.echo("")
    click.echo(f"  {result.follow_up_command}")


@journal_group.command("provenance-corrections")
@click.argument("trade_id", type=int, required=False, default=None)
@click.pass_context
def journal_provenance_corrections_cmd(ctx, trade_id):
    """Read the cohort-provenance audit trail, with any CITATION DRIFT.

    Without this the audit table has no supported reader and verifying a
    correction against the trail would need raw SQL. A frozen snapshot nobody
    compares is decoration: a silent contradiction between the audit row and
    the row it cites is the failure mode; a loud one is a finding.
    """
    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.trades.cohort_provenance_correction import (
        read_provenance_corrections,
    )

    cfg = apply_overrides(ctx.obj["config"])
    conn = connect(cfg.paths.db_path)
    try:
        reports = read_provenance_corrections(conn, trade_id=trade_id)
    finally:
        conn.close()

    if not reports:
        scope = "" if trade_id is None else f" for trade {trade_id}"
        click.echo(f"No provenance corrections recorded{scope}.")
        return

    for report in reports:
        c = report.correction
        click.echo(
            f"correction {c.provenance_correction_id} -- trade {c.trade_id} "
            f"-- applied {c.applied_at} by {c.applied_by}"
        )
        click.echo(
            f"  correction_kind {c.correction_kind}, admission tier "
            f"{c.admission_tier}"
        )
        click.echo(
            f"  cites candidates {c.cited_candidate_id} (action session "
            f"{c.cited_candidate_action_session_date}) + "
            "daily_recommendations "
            + _recommendation_citation(
                c.correction_kind, c.cited_daily_recommendation_id,
                c.cited_recommendation_action_session_date)
        )
        click.echo(
            f"  evaluation run {c.cited_evaluation_run_id}, pipeline run "
            f"{c.cited_pipeline_run_id}"
        )
        click.echo(
            f"  entry fill {c.entry_fill_id_at_correction} (session "
            f"{c.entry_fill_session_date}); live FK "
            f"{c.entry_fill_id if c.entry_fill_id is not None else 'NULL'}"
        )
        click.echo(
            f"  hypothesis {c.cited_hypothesis_id} "
            f"({c.cited_hypothesis_name_at_correction}) status "
            f"{c.cited_hypothesis_status_at_record!r} per status-history row "
            f"{c.cited_hypothesis_status_history_id} recorded "
            f"{c.cited_hypothesis_status_recorded_at}"
        )
        click.echo(
            f"  status window raw {c.cited_run_ts_raw} -> "
            f"{c.cited_pipeline_finished_ts_raw} (local); UTC "
            f"{c.cited_run_ts_utc} -> {c.cited_status_window_upper_utc}"
        )
        click.echo(f"  derivation rule {c.derivation_rule_version}")
        if report.replay is not None:
            # 22-A2 Task 9: a tier-2 row's READ-TIME verdict (RD's F10) --
            # computed now against origin/main and the current rows, never
            # the stored tier.
            v = report.replay
            reason = "" if v.reason is None else f" ({v.reason})"
            # Codex R1-05 (AL2-10's distinguisher): the resolved origin/main
            # sha AND the ref's age, kept even when a later artifact read
            # failed -- a fetch cures a stale ref, nothing cures a rewrite.
            ref_age = ("unknown" if v.remote_ref_age_seconds is None
                       else f"{v.remote_ref_age_seconds}s")
            click.echo(
                f"  read-time verdict: {v.verdict}{reason} evaluated_at "
                f"{v.evaluated_at}, origin/main "
                f"{v.resolved_origin_main_sha or 'unresolved'} (ref age "
                f"{ref_age}), barrier installed at read "
                f"{v.barrier_installed_at_read}")
            if v.derivation_observation is not None:
                # G-T7F-AMEND: a moved derivation version is CONTEXT beside
                # the verdict, on its own line; never persisted.
                click.echo(f"  observation: {v.derivation_observation}")
        click.echo(f"  applied {c.applied_value_json}")
        click.echo(f"  reason  {c.correction_reason}")
        if report.drift_lines:
            for line in report.drift_lines:
                click.echo(f"  {line}")
        else:
            click.echo("  no citation drift.")
        click.echo("")


@journal_group.command("reconcile-tos")
@click.option(
    "--csv-path", "csv_path", required=True,
    type=click.Path(exists=True, dir_okay=False),
    help="Path to TOS Account Statement CSV.",
)
@click.option(
    "--period-end", default=None,
    help="Reconciliation period inclusive upper bound (YYYY-MM-DD).",
)
@click.option(
    "--period-start", default=None,
    help="Reconciliation period inclusive lower bound (YYYY-MM-DD).",
)
@click.option("--notes", default=None, help="Free-text operator note.")
@click.option(
    "--price-tolerance", type=float, default=0.01,
    help="Dollar threshold for price-mismatch detection (strict-greater-than).",
)
@click.pass_context
def journal_reconcile_tos_cmd(
    ctx, csv_path, period_end, period_start, notes, price_tolerance,
):
    """Reconcile a TOS Account Statement against the journal (Phase 9).

    Drives ``swing.trades.reconciliation.run_tos_reconciliation`` —
    INSERTs a ``reconciliation_runs`` row with discrepancies persisted
    in ``reconciliation_discrepancies``. Failure-path PRESERVES the
    row with ``state='failed'`` per spec §3.3.3.
    """
    from pathlib import Path as _Path

    from swing.data.db import connect
    from swing.trades.entry import ascii_safe, safe_text
    from swing.trades.reconciliation import (
        TosReconciliationFailedError,
        run_tos_reconciliation,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `run_tos_reconciliation`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        try:
            run = run_tos_reconciliation(
                conn,
                csv_path=_Path(csv_path),
                period_end=period_end,
                period_start=period_start,
                notes=notes,
                price_tolerance=price_tolerance,
            )
        except TosReconciliationFailedError as failed:
            # 22-F R2-07 (CHARC): the service COMMITTED the failed run row;
            # NAME it and the cause, held as the pending refusal so a close
            # failure is named in it and chained (S-R8), never in its place.
            cause = failed.__cause__ if failed.__cause__ is not None else failed
            raise click.ClickException(ascii_safe(
                f"reconciliation run {failed.run_id} IS recorded as failed; "
                f"cause: {safe_text(cause)}")) from failed
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    click.echo(
        f"Reconciliation run #{run.run_id}: state={run.state} "
        f"discrepancies={run.discrepancies_count or 0} "
        f"unresolved={run.unresolved_discrepancies_count or 0}"
    )
    if run.error_message:
        click.echo(f"Error: {run.error_message}", err=True)
        ctx.exit(1)
    if run.summary_json:
        import json as _json
        try:
            summary = _json.loads(run.summary_json)
            for k in sorted(summary.keys()):
                click.echo(f"  {k}: {summary[k]}")
        except (ValueError, TypeError):
            pass


@journal_group.command("import-tos")
@click.option(
    "--csv-path", "csv_path", required=True,
    type=click.Path(exists=True, dir_okay=False),
)
@click.option("--period-end", default=None)
@click.option("--period-start", default=None)
@click.option("--notes", default=None)
@click.option("--price-tolerance", type=float, default=0.01)
@click.pass_context
def journal_import_tos_cmd(
    ctx, csv_path, period_end, period_start, notes, price_tolerance,
):
    """Deprecated alias for ``swing journal reconcile-tos``.

    V1 retains this alias for one phase; alias removed in V2 per plan
    §A.2.2. Operator-visible stderr WARNING fires on every invocation.
    """
    click.echo(
        "WARNING: `swing journal import-tos` is deprecated; "
        "use `swing journal reconcile-tos` instead.",
        err=True,
    )
    ctx.invoke(
        journal_reconcile_tos_cmd,
        csv_path=csv_path,
        period_end=period_end,
        period_start=period_start,
        notes=notes,
        price_tolerance=price_tolerance,
    )


@journal_group.command("reconcile-backfill")
@click.option(
    "--apply", "apply_flag", is_flag=True, default=False,
    help=(
        "Actually execute backfill (mutates journal). Mutually exclusive "
        "with --dry-run."
    ),
)
@click.option(
    "--dry-run", "dry_run_flag", is_flag=True, default=False,
    help=(
        "Print projected classification only; no mutation. Mutually "
        "exclusive with --apply. Default mode when neither flag set."
    ),
)
@click.option(
    "--ticker", "ticker", type=str, default=None,
    help="Restrict iteration to a single ticker.",
)
@click.option(
    "--limit", "limit", type=int, default=None,
    help="Cap the number of discrepancies iterated.",
)
@click.option(
    "--no-pass-2-on-dry-run", "no_pass_2_on_dry_run", is_flag=True,
    default=False,
    help=(
        "Skip Pass-2 Schwab API calls during dry-run (T-D.8 consumer; "
        "no-op at T-D.6 scaffold)."
    ),
)
@click.option(
    "--retry-pass-2-failures", "retry_pass_2_failures", is_flag=True,
    default=False,
    help=(
        "Re-attempt Pass-2 on discrepancies whose previous backfill "
        "attempt failed at Pass 2 (idempotency hook; T-D.9 consumer)."
    ),
)
@click.pass_context
def journal_reconcile_backfill_cmd(
    ctx, apply_flag, dry_run_flag, ticker, limit,
    no_pass_2_on_dry_run, retry_pass_2_failures,
):
    """Backfill auto-correct + Tier-2 stamp across unresolved discrepancies.

    Phase 12 Sub-bundle C T-D.6 SCAFFOLD — iterates unresolved
    discrepancies + emits a per-row projection table. The actual
    Pass-1 / Pass-2 dispatch + tier-1 auto-apply + tier-2 stamp
    lands at T-D.7 / T-D.8 / T-D.9.

    Default mode is dry-run; pass ``--apply`` to actually execute.
    The two flags are mutually exclusive.
    """
    from swing.data.db import connect
    from swing.trades.entry import ascii_safe
    from swing.trades.reconciliation_backfill import (
        BackfillPipelineActiveError,
        format_projection_row,
        format_projection_table_header,
        format_projection_table_separator,
        format_summary_block,
        run_backfill,
    )

    # Mutually-exclusive --apply / --dry-run check per plan §E.6 #3.
    if apply_flag and dry_run_flag:
        raise click.UsageError(
            "--apply and --dry-run are mutually exclusive. Pass exactly "
            "one (or neither, for default dry-run).",
        )
    # Default behavior is dry-run unless --apply is explicit.
    dry_run = not apply_flag

    # Codex R1 Major #1 fix — apply_overrides() at CLI entry so the
    # cfg-cascade (env vars > user-config.toml > prompt) resolves
    # end-to-end. Mirrors Phase 12 Sub-bundle B forward-binding lesson
    # #6 (apply_overrides discipline at Schwab entry points). Fall back
    # to raw cfg if the helper can't operate on it (test fixtures supply
    # SimpleNamespace cfgs that bypass the Config dataclass round-trip).
    try:
        from swing.config_overrides import apply_overrides
        cfg = apply_overrides(ctx.obj["config"])
    except (AttributeError, TypeError):
        cfg = ctx.obj["config"]

    conn = connect(cfg.paths.db_path)
    try:
        environment = cfg.integrations.schwab.environment
        account_hash = getattr(
            cfg.integrations.schwab, "account_hash", None,
        )

        # Codex R1 Major #1 fix — construct the Schwab client at the CLI
        # entry so Pass 2 (T-D.8) actually has a live client to call
        # ``account_orders`` on. Without this, the previous scaffold
        # passed ``schwab_client=None`` and Pass 2's
        # ``get_account_orders_audited`` dereferenced ``client.account_orders``
        # → AttributeError; production --apply for DHC/VSAT would not
        # perform the audited Schwab re-fetch + would persist a fake
        # Pass-2 failure instead of real tier-2 ambiguity classification.
        #
        # Construction is short-circuited when:
        #   * environment == 'sandbox' (the C.C sandbox short-circuit
        #     LOCK fires at the inner service function regardless of
        #     whether the client was constructed — pass None to avoid
        #     burning OAuth state on a sandbox run);
        #   * dry_run AND no_pass_2_on_dry_run (caller opted out of
        #     Pass 2 entirely; client construction would be pure waste
        #     + would prompt unnecessarily when env vars are unset).
        #
        # Otherwise mirror ``swing schwab fetch`` preflight verbatim:
        # preflight account_hash + resolve credentials via cfg-cascade +
        # build schwabdev client.
        from swing.cli_schwab import (
            _build_schwabdev_client_for_fetch,
            _resolve_credentials_for_cli,
        )
        from swing.integrations.schwab.client import (
            SchwabAuthError,
            SchwabConfigMissingError,
        )

        schwab_client = None
        # Skip construction entirely under sandbox (C.C inner short-circuit
        # fires regardless) and under --dry-run + --no-pass-2-on-dry-run
        # (operator explicitly opted out of Pass 2).
        skip_client_construction = (
            environment == "sandbox"
            or (dry_run and no_pass_2_on_dry_run)
        )
        if not skip_client_construction:
            # --apply mode REQUIRES the client (Pass-2 dispatch must
            # actually re-fetch Schwab orders). Dry-run mode without
            # --no-pass-2-on-dry-run also wants the client (Pass 2 still
            # fires unless explicitly skipped). For both modes,
            # account_hash + credentials are mandatory preflight.
            if not account_hash:
                if not dry_run:
                    raise click.ClickException(
                        f"Schwab account_hash not configured. "
                        f"Run `swing schwab setup --environment "
                        f"{environment}` first."
                    )
                # Dry-run: emit advisory + leave client=None. If a
                # Pass-2-required discrepancy is reached, dispatch will
                # surface a Pass-2 re-fetch failure with descriptive
                # reason. This preserves the operator's ability to run
                # dry-run previews against pre-Phase-11 DBs where
                # account_hash was never configured.
                click.echo(
                    "(advisory) Schwab account_hash not configured; "
                    "Pass-2 dispatch will fail for unmatched_*_fill "
                    "discrepancies. Run `swing schwab setup` to enable "
                    "Pass-2 re-fetch.",
                    err=True,
                )
            else:
                try:
                    client_id, client_secret = _resolve_credentials_for_cli(
                        cfg, environment,
                    )
                except (click.ClickException, SchwabConfigMissingError) as exc:
                    # Codex R2 Major #1 fix — ``_resolve_credentials_for_cli``
                    # translates ``SchwabConfigMissingError`` into
                    # ``click.ClickException`` BEFORE the exception escapes
                    # (see ``swing/cli_schwab.py:126``). Catching ONLY
                    # ``SchwabConfigMissingError`` here was a no-op: the
                    # original exception was already a ``ClickException``
                    # by the time it reached this frame, so missing
                    # credentials still hard-failed even under ``--dry-run``.
                    # Catching both types preserves both paths:
                    #   * ``click.ClickException`` — actual cfg-cascade
                    #     resolution failure (what R1 surfaced).
                    #   * ``SchwabConfigMissingError`` — defense-in-depth
                    #     for any future surface that returns the typed
                    #     exception unwrapped.
                    if not dry_run:
                        # Re-raise ClickException as-is (already formatted);
                        # wrap raw SchwabConfigMissingError for parity.
                        if isinstance(exc, click.ClickException):
                            raise
                        raise click.ClickException(ascii_safe(str(exc))) from exc
                    # Dry-run soft-fail (operator may not have shell
                    # env vars set for a non-destructive preview).
                    click.echo(
                        f"(advisory) Schwab credentials unavailable: "
                        f"{exc}. Pass-2 dispatch will fail for "
                        "unmatched_*_fill discrepancies.",
                        err=True,
                    )
                    client_id = None
                    client_secret = None
                if client_id is not None:
                    try:
                        schwab_client = _build_schwabdev_client_for_fetch(
                            cfg, environment, client_id, client_secret,
                        )
                    except SchwabAuthError as exc:
                        if not dry_run:
                            raise click.ClickException(
                                f"Authentication failed: {ascii_safe(str(exc))}",
                            ) from exc
                        click.echo(
                            f"(advisory) Schwab authentication failed: "
                            f"{exc}. Pass-2 dispatch will fail.",
                            err=True,
                        )
                    except SchwabConfigMissingError as exc:
                        if not dry_run:
                            raise click.ClickException(ascii_safe(str(exc))) from exc
                        click.echo(
                            f"(advisory) Schwab config missing: {exc}. "
                            "Pass-2 dispatch will fail.",
                            err=True,
                        )

        try:
            summary = run_backfill(
                conn,
                dry_run=dry_run,
                schwab_client=schwab_client,
                environment=environment,
                account_hash=account_hash,
                ticker=ticker,
                limit=limit,
                no_pass_2_on_dry_run=no_pass_2_on_dry_run,
                retry_pass_2_failures=retry_pass_2_failures,
            )
        except BackfillPipelineActiveError as exc:
            # Codex R2 Major #3 — surface partial-progress summary before
            # the user-friendly error so the operator sees which rows
            # were already committed. The exception carries the partial
            # summary as ``exc.partial_summary`` when the abort happened
            # mid-iteration (rows already processed have committed via
            # their own service-layer txs). When the abort happened at
            # entry (no iteration ran), partial_summary is None.
            partial = getattr(exc, "partial_summary", None)
            if partial is not None and partial.per_discrepancy_outcomes:
                click.echo("Backfill aborted mid-iteration:\n")
                click.echo(format_projection_table_header())
                click.echo(format_projection_table_separator())
                for outcome in partial.per_discrepancy_outcomes:
                    click.echo(format_projection_row(outcome))
                click.echo(format_summary_block(partial))
            raise click.ClickException(ascii_safe(str(exc))) from exc
    finally:
        conn.close()

    if not summary.per_discrepancy_outcomes:
        click.echo("(no unresolved discrepancies)")
        return

    # Acceptance criterion #4 — dry-run projection matrix preamble.
    if dry_run:
        click.echo("Backfill --dry-run projection:\n")
    else:
        click.echo("Backfill --apply results:\n")
    click.echo(format_projection_table_header())
    click.echo(format_projection_table_separator())
    for outcome in summary.per_discrepancy_outcomes:
        click.echo(format_projection_row(outcome))
    click.echo(format_summary_block(summary))


@journal_group.group("discrepancy")
def discrepancy_group() -> None:
    """Phase 9 reconciliation discrepancy review + resolution."""


@discrepancy_group.command("list")
@click.option("--unresolved", is_flag=True, help="Only show unresolved rows.")
@click.option(
    "--material", is_flag=True,
    help="Only show rows with material_to_review=1.",
)
@click.option(
    "--trade-id", type=int, default=None, help="Filter to a specific trade.",
)
@click.option("--limit", type=int, default=50, help="Max rows to show.")
@click.option(
    "--resolved-by",
    type=str,
    default=None,
    help=(
        "Filter to a specific resolved_by value (e.g., "
        "'auto_tier1_multi_leg' for multi-leg auto-corrections)."
    ),
)
@click.pass_context
def discrepancy_list_cmd(
    ctx, unresolved, material, trade_id, limit, resolved_by,
):
    """List reconciliation discrepancies with optional filters."""
    from swing.data.db import connect

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        where = []
        params: list = []
        if unresolved:
            where.append("resolution = 'unresolved'")
        if material:
            where.append("material_to_review = 1")
        if trade_id is not None:
            where.append("trade_id = ?")
            params.append(trade_id)
        if resolved_by is not None:
            where.append("resolved_by = ?")
            params.append(resolved_by)
        sql = (
            "SELECT discrepancy_id, run_id, discrepancy_type, trade_id, "
            "ticker, field_name, material_to_review, resolution, delta_text "
            "FROM reconciliation_discrepancies"
        )
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY discrepancy_id DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    if not rows:
        click.echo("(no discrepancies)")
        return
    click.echo(
        f"{'ID':>5} {'Run':>4} {'Type':<22} {'Trade':>6} "
        f"{'Ticker':<8} {'Field':<14} {'Mat':>3} {'Resolution':<22} Delta"
    )
    for r in rows:
        did, rid, dtype, tid, tk, fn, mat, res, dt = r
        click.echo(
            f"{did:>5} {rid:>4} {dtype:<22} "
            f"{(tid if tid is not None else '-'):>6} "
            f"{(tk or '-'):<8} {fn:<14} {mat:>3} {res:<22} {dt or ''}"
        )


@discrepancy_group.command("list-pending-ambiguities")
@click.option(
    "--ambiguity-kind", type=str, default=None,
    help="Filter to a specific ambiguity_kind value.",
)
@click.option(
    "--ticker", type=str, default=None,
    help="Filter to a specific ticker.",
)
@click.option("--limit", type=int, default=50, help="Max rows to show.")
@click.pass_context
def discrepancy_list_pending_ambiguities_cmd(
    ctx, ambiguity_kind, ticker, limit,
):
    """List discrepancies pending operator ambiguity resolution.

    Surfaces rows in ``resolution='pending_ambiguity_resolution'`` (Phase
    12 Sub-bundle C Tier-2 state) for operator review before invoking
    ``resolve-ambiguity`` (T-D.3). Mirrors the existing ``discrepancy
    list`` shape; adds an ``Ambiguity`` column for the per-row
    ``ambiguity_kind`` discriminator.
    """
    from swing.data.db import connect

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        where = ["resolution = 'pending_ambiguity_resolution'"]
        params: list = []
        if ambiguity_kind:
            where.append("ambiguity_kind = ?")
            params.append(ambiguity_kind)
        if ticker:
            where.append("ticker = ?")
            params.append(ticker)
        sql = (
            "SELECT discrepancy_id, run_id, discrepancy_type, trade_id, "
            "ticker, field_name, ambiguity_kind, created_at "
            "FROM reconciliation_discrepancies WHERE "
            + " AND ".join(where)
            + " ORDER BY discrepancy_id DESC LIMIT ?"
        )
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    if not rows:
        click.echo("(no pending ambiguities)")
        return
    click.echo(
        f"{'ID':>5} {'Run':>4} {'Type':<22} {'Trade':>6} "
        f"{'Ticker':<8} {'Field':<14} {'Ambiguity':<32} Created"
    )
    for r in rows:
        did, rid, dtype, tid, tk, fn, ak, created = r
        click.echo(
            f"{did:>5} {rid:>4} {dtype:<22} "
            f"{(tid if tid is not None else '-'):>6} "
            f"{(tk or '-'):<8} {fn:<14} {(ak or '-'):<32} {created or ''}"
        )


@discrepancy_group.command("show")
@click.argument("discrepancy_id", type=int)
@click.pass_context
def discrepancy_show_cmd(ctx, discrepancy_id):
    """Print full detail for a single discrepancy."""
    from swing.data.db import connect
    from swing.data.repos.reconciliation import get_discrepancy

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        d = get_discrepancy(conn, discrepancy_id)
    finally:
        conn.close()
    if d is None:
        raise click.ClickException(f"discrepancy {discrepancy_id} not found")
    click.echo(f"discrepancy_id: {d.discrepancy_id}")
    click.echo(f"run_id:         {d.run_id}")
    click.echo(f"type:           {d.discrepancy_type}")
    click.echo(f"trade_id:       {d.trade_id}")
    click.echo(f"fill_id:        {d.fill_id}")
    click.echo(f"cash_id:        {d.cash_movement_id}")
    click.echo(f"ticker:         {d.ticker}")
    click.echo(f"field:          {d.field_name}")
    click.echo(f"material:       {d.material_to_review}")
    click.echo(f"expected:       {d.expected_value_json}")
    click.echo(f"actual:         {d.actual_value_json}")
    click.echo(f"delta:          {d.delta_text}")
    click.echo(f"resolution:     {d.resolution}")
    click.echo(f"reason:         {d.resolution_reason}")
    click.echo(f"resolved_at:    {d.resolved_at}")
    click.echo(f"resolved_by:    {d.resolved_by}")
    click.echo(f"mistake_tag:    {d.mistake_tag_assigned}")
    click.echo(f"created_at:     {d.created_at}")


@discrepancy_group.command("show-ambiguity")
@click.argument("discrepancy_id", type=int)
@click.pass_context
def discrepancy_show_ambiguity_cmd(ctx, discrepancy_id):
    """Print discrepancy detail + the per-``ambiguity_kind`` choice menu.

    Surfaces the choices the operator can pass to ``resolve-ambiguity``
    via ``--choice <code>``. For ``multi_match_within_window``, the
    parametric ``pick_schwab_record_<N>`` entries are constructed from
    the candidate count parsed best-effort out of ``resolution_reason``
    (V1 source per plan §E.2 acceptance criterion #4; no dedicated
    ``candidate_choices_json`` column — banked V2 candidate §I.13).
    """
    import json
    import re

    from swing.data.db import connect
    from swing.data.repos.reconciliation import get_discrepancy
    from swing.trades.reconciliation_ambiguity_choices import (
        ChoiceMenuItem,
        choice_menu_for_discrepancy,
    )
    from swing.trades.reconciliation_render import (
        build_compared_pairs,
        render_journal_schwab_comparison_table_ascii,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        d = get_discrepancy(conn, discrepancy_id)
    finally:
        conn.close()
    if d is None:
        raise click.ClickException(
            f"discrepancy {discrepancy_id} not found"
        )
    # --- Shared discrepancy detail (mirrors discrepancy_show_cmd). ---
    click.echo(f"discrepancy_id: {d.discrepancy_id}")
    click.echo(f"run_id:         {d.run_id}")
    click.echo(f"type:           {d.discrepancy_type}")
    click.echo(f"trade_id:       {d.trade_id}")
    click.echo(f"fill_id:        {d.fill_id}")
    click.echo(f"ticker:         {d.ticker}")
    click.echo(f"field:          {d.field_name}")
    click.echo(f"material:       {d.material_to_review}")
    click.echo(f"expected:       {d.expected_value_json}")
    click.echo(f"actual:         {d.actual_value_json}")
    click.echo(f"delta:          {d.delta_text}")
    click.echo(f"resolution:     {d.resolution}")
    click.echo(f"ambiguity_kind: {d.ambiguity_kind}")
    click.echo(f"reason:         {d.resolution_reason}")
    click.echo(f"created_at:     {d.created_at}")

    # ----------------------------------------------------------------
    # Journal vs Schwab comparison table (T-Q2.4; brief §A.4).
    # Render the shared compared-pairs table after the disc detail header
    # and before the choice menu.  ASCII-only via cp1252-safe renderer.
    # Defensive JSON parsing matches the web VM's _render_pre_resolution_context
    # graceful-degradation contract: silently skip the table on parse failure.
    # ----------------------------------------------------------------
    try:
        _exp = json.loads(d.expected_value_json) if d.expected_value_json else {}
        _act = json.loads(d.actual_value_json) if d.actual_value_json else {}
    except (json.JSONDecodeError, TypeError):
        _exp = {}
        _act = {}
    if isinstance(_exp, dict) and isinstance(_act, dict):
        try:
            _pairs = build_compared_pairs(d.discrepancy_type, _exp, _act)
        except (KeyError, ValueError, TypeError):
            _pairs = None
        if _pairs is not None:
            click.echo("")
            if len(_pairs) > 0:
                click.echo(
                    render_journal_schwab_comparison_table_ascii(list(_pairs))
                )
            else:
                click.echo("(no comparison data)")

    # --- Choice menu per spec §6.2.1. ---
    click.echo("")
    if d.ambiguity_kind is None:
        click.echo(
            "(no candidate choices: discrepancy has no ambiguity_kind; "
            "not a Tier-2 pending row)"
        )
        return

    menu = choice_menu_for_discrepancy(d)

    # multi_match_within_window: prepend parametric pick_schwab_record_<N>
    # entries derived best-effort from resolution_reason text. V1 source
    # per plan §E.2 acceptance criterion #4 — the classifier emits
    # ``Schwab returned <N> orders within the match window`` in the
    # reason. Fall through to static-only menu on parse failure
    # (defense-in-depth).
    if d.ambiguity_kind == "multi_match_within_window":
        parametric: list[ChoiceMenuItem] = []
        reason = d.resolution_reason or ""
        m = re.search(
            r"Schwab returned\s+(\d+)\s+orders within the match window",
            reason,
        )
        if m:
            n = int(m.group(1))
            for i in range(n):
                parametric.append(
                    ChoiceMenuItem(
                        code=f"pick_schwab_record_{i + 1}",
                        description=(
                            f"Pick Schwab candidate #{i + 1} as the "
                            f"canonical source for this fill (REQUIRES "
                            f"--custom-value with operator-supplied "
                            f"execution-level field values; Pass-2 "
                            f"candidates are order-grain not "
                            f"execution-grain per spec §4.3.2 LOCK)."
                        ),
                        requires_custom_value=True,
                        expected_payload_shape_description=(
                            '{"price": X.XX, "quantity": Q, '
                            '"fill_datetime": "..."}'
                        ),
                    )
                )
        menu = parametric + menu

    if not menu:
        click.echo(
            f"(no candidate choices for ambiguity_kind="
            f"{d.ambiguity_kind!r}; helper module not updated for "
            f"this kind — V1 forward-compatibility surface)"
        )
        return

    click.echo("Candidate choices (pass to resolve-ambiguity via --choice):")
    click.echo("")
    # RECOMMENDED entries surface first (operator scan-first per OQ-4).
    recommended_items = [it for it in menu if it.recommended]
    other_items = [it for it in menu if not it.recommended]
    for it in recommended_items + other_items:
        prefix = "[RECOMMENDED] " if it.recommended else "  "
        marker = " *" if it.requires_custom_value else ""
        click.echo(f"{prefix}{it.code}{marker}")
        click.echo(f"    {it.description}")
        if it.requires_custom_value:
            shape = it.expected_payload_shape_description
            if shape is not None:
                click.echo(
                    f"    * REQUIRES --custom-value with shape "
                    f"{shape}"
                )
            else:
                click.echo(
                    "    * REQUIRES --custom-value '<json>' payload"
                )
        click.echo("")


# Phase 12 Sub-bundle C.C lesson #1 — the 4 service-owned ``resolution``
# values must NOT be accepted as ``--choice`` values on the manual
# resolve-ambiguity surface (per plan §E.3 acceptance criterion + brief
# §0.5 #1 LOCK). These route through canonical C.C service entries
# (apply_tier1_correction via the pivot dispatcher; apply_tier2_resolution
# via this very CLI surface; apply_tier3_override via the override-
# correction CLI at T-D.4; stamp_pending_ambiguity via the pivot stamp).
# Mirrors ``_MANUAL_RESOLVE_ALLOWED_RESOLUTIONS`` discipline introduced
# in C.C for ``resolve_discrepancy`` (CLAUDE.md gotcha
# "Schema-coverage Python constant is NOT necessarily the manual-input
# allowlist").
_TIER2_SERVICE_OWNED_RESOLUTION_VALUES = frozenset({
    "auto_corrected_from_schwab",
    "pending_ambiguity_resolution",
    "operator_resolved_ambiguity",
    "operator_overridden",
})


@discrepancy_group.command("resolve-ambiguity")
@click.argument("discrepancy_id", type=int)
@click.option(
    "--choice", "choice_code", required=False, default=None,
    help=(
        "Choice code from the per-ambiguity_kind menu surfaced by "
        "`swing journal discrepancy show-ambiguity <id>`. Must NOT be one "
        "of the 4 service-owned resolution values (those route through "
        "canonical service entries, not this manual surface). REQUIRED for "
        "tier-2 rows; OPTIONAL (and ignored) for an FK-orphan whose "
        "referenced subject row was raw-deleted -- only --reason is needed."
    ),
)
@click.option(
    "--custom-value", "custom_value", default=None,
    help=(
        "JSON payload for choices flagged `requires_custom_value=True` "
        "(per spec §6.2.1 menu). Parsed via json.loads; deeper shape "
        "validation lives at service-layer apply-time per-handler."
    ),
)
@click.option(
    "--reason", "reason", required=True,
    help=(
        "Operator-supplied free-text rationale (REQUIRED per spec §6.4 "
        "mandatory + §6.2 Codex R5 LOCK). Persisted on the new "
        "reconciliation_corrections row as `correction_reason`."
    ),
)
@click.option(
    "--schwab-api-call-id", "schwab_api_call_id", type=int, default=None,
    help=(
        "Optional `schwab_api_calls.call_id` to back-link the new "
        "correction row to. When supplied, the new row's "
        "`schwab_api_call_id` populates AND "
        "`schwab_api_calls.linked_correction_id` back-links via the C.C "
        "audit-chain helper. Operator-facing discovery: the backfill "
        "Pass-2 dry-run output (T-D.5) emits per-discrepancy "
        "`call_id=<N>` lines for copy-paste."
    ),
)
@click.pass_context
def discrepancy_resolve_ambiguity_cmd(
    ctx,
    discrepancy_id,
    choice_code,
    custom_value,
    reason,
    schwab_api_call_id,
):
    """Resolve a pending_ambiguity_resolution discrepancy via operator choice.

    Operator workflow (per plan §E.1 + §E.2 + §E.3):

    1. ``swing journal discrepancy list-pending-ambiguities`` — surface
       the discrepancy_id of interest.
    2. ``swing journal discrepancy show-ambiguity <id>`` — read the
       per-ambiguity_kind candidate choice menu (REQUIRES markers tell
       you which need --custom-value + the expected JSON shape).
    3. ``swing journal discrepancy resolve-ambiguity <id> --choice
       <code> --reason '<rationale>' [--custom-value '<json>']
       [--schwab-api-call-id <N>]`` — this surface.

    The CLI delegates to ``apply_tier2_resolution`` in
    ``swing.trades.reconciliation_auto_correct`` which owns the
    BEGIN IMMEDIATE / COMMIT / ROLLBACK transaction envelope + the
    per-(``ambiguity_kind``, ``choice_code``) handler dispatch + the
    validator-chain re-invocation defense-in-depth + the journal
    mutation + the audit row INSERT + the discrepancy resolution
    UPDATE.

    Arc 19-F FK-orphan short-circuit: when the discrepancy's referenced
    FK subject row (fill / cash_movement / trade) no longer exists (a
    raw-delete orphan, e.g. D19's cash_movement_id=5), the tier-2 path
    cannot run (it RAISES reading the gone row). Such a row is resolved
    terminally to ``acknowledged_immaterial`` via ``resolve_discrepancy``
    with an orphan-marked reason; ``--choice`` is omitted/ignored (only
    ``--reason`` is used). This mirrors the web resolve form + the
    ``discrepancy resolve`` command.
    """
    import json as _json

    from swing.data.db import connect
    from swing.data.repos.reconciliation import get_discrepancy
    from swing.data.repos.risk_policy import NoActivePolicyError
    from swing.trades.entry import ascii_safe
    from swing.trades.reconciliation_ambiguity_choices import (
        choice_menu_for_discrepancy,
    )
    from swing.trades.reconciliation_auto_correct import (
        AlreadySupersededError,
        CallerHeldTransactionError,
        MultiRowCorrectionOverrideError,
        ReservedJournalFieldError,
        ValidatorRejectedError,
        apply_source_direction_resolution,
        apply_tier2_resolution,
    )
    from swing.trades.risk_policy import (
        NO_ACTIVE_POLICY_REFUSAL,
        read_active_policy,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at each writer's OWN return
    # -- the orphan branch's `resolve_discrepancy`, or the tier-2 /
    # source-direction resolver (BEFORE the best-effort back-link, which is
    # a separate transaction); `pending_refusal` is whichever typed refusal
    # is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        d = get_discrepancy(conn, discrepancy_id)
        if d is None:
            raise click.ClickException(
                f"discrepancy {discrepancy_id} not found"
            )

        # Arc 19-F — FK-orphan short-circuit. A discrepancy whose referenced
        # fill/cash_movement/trade row was RAW-DELETED (D19's interim doctrine;
        # e.g. disc 73's cash_movement_id=5) cannot route through the
        # FK-requiring tier-2 resolver -- it RAISES reading the gone row.
        # Recognize the orphan + resolve it terminally to
        # acknowledged_immaterial with an orphan-marked reason (symmetric with
        # the web + the existing `discrepancy resolve` command). Placed BEFORE
        # the `d.ambiguity_kind is None` guard so an UNRESOLVED FK-orphan (a
        # raw-deleted fill/trade referenced by an ambiguity_kind-null
        # discrepancy) is NOT wrongly rejected by that guard. --choice is moot
        # for an orphan (mirrors the web, which shows no choice menu).
        from swing.trades.schwab_reconciliation import (
            compose_orphan_reason,
            orphaned_affected_target,
        )
        orphan_target = orphaned_affected_target(conn, d)
        if orphan_target is not None:
            from swing.trades.reconciliation import (
                DiscrepancyResolutionStateError,
                resolve_discrepancy,
            )
            table, rid = orphan_target
            # Clearable-resolution gate (symmetric with the web
            # _FK_ORPHAN_CLEARABLE_RESOLUTIONS): a terminal orphan is NOT
            # re-resolved -> idempotent error, no re-mutation.
            if d.resolution not in ("unresolved", "pending_ambiguity_resolution"):
                raise click.ClickException(
                    f"discrepancy {discrepancy_id} (orphaned; referenced "
                    f"{table} id={rid} no longer exists) is already resolved "
                    f"(resolution={d.resolution!r})"
                )
            try:
                resolve_discrepancy(
                    conn,
                    discrepancy_id=discrepancy_id,
                    resolution="acknowledged_immaterial",
                    resolution_reason=compose_orphan_reason(table, rid, reason),
                    resolved_by="operator",
                    require_current_resolution=d.resolution,
                )
            except DiscrepancyResolutionStateError as e:
                raise click.ClickException(ascii_safe(str(e))) from None
            except ValueError as e:
                raise click.UsageError(ascii_safe(str(e))) from None
            durable = True
            click.echo(
                f"resolved orphan discrepancy {discrepancy_id} (referenced "
                f"{table} id={rid} no longer exists) to acknowledged_immaterial"
            )
            return

        # NEW C.C lesson #1 — service-owned-state rejection on the manual
        # surface. Routing-hint substring in the error message tells operator
        # where to go next.
        #
        # Arc 19-F R1M1 — RELOCATED to AFTER the orphan short-circuit (was a
        # pre-DB-open boundary check). --choice is moot/ignored for an FK-orphan
        # (mirrors the web, which shows no choice menu), so a supplied
        # service-owned value must NOT block an orphan resolve; it only gates
        # the NON-orphan tier-2 dispatch path below. Non-orphan behavior is
        # byte-identical (this still fires before the ambiguity_kind guard +
        # menu dispatch for a real tier-2 row).
        #
        # Codex R1 Minor #1 fix — normalize the operator-supplied --choice
        # value (strip surrounding whitespace + lowercase) BEFORE the
        # membership check. Without normalization a copy/paste with stray
        # whitespace or upper-case drift (' auto_corrected_from_schwab ' /
        # 'AUTO_CORRECTED_FROM_SCHWAB') falls through to generic-incompatible
        # handling, losing the routing-hint substring. The downstream
        # ``apply_tier2_resolution`` dispatch table is case-sensitive so we
        # only apply the normalization to THIS rejection check; the original
        # `choice_code` is passed through verbatim to the service layer
        # (which will then surface its own incompatible-choice error if the
        # case-drift was genuinely a typo rather than a service-owned value).
        if (
            choice_code is not None
            and choice_code.strip().lower()
            in _TIER2_SERVICE_OWNED_RESOLUTION_VALUES
        ):
            raise click.UsageError(
                f"--choice {choice_code!r} is a service-owned resolution "
                "value and is NOT accepted on this manual surface; those "
                "values route through canonical service entries (the pivot "
                "dispatcher in `apply_tier1_correction` / "
                "`apply_tier2_resolution` / `apply_tier3_override` — "
                "operator-driven via `override-correction` for "
                "tier-3 + this `resolve-ambiguity` for tier-2). Pick a "
                "choice from the per-ambiguity_kind menu surfaced by "
                "`swing journal discrepancy show-ambiguity <id>`."
            )

        if d.ambiguity_kind is None:
            raise click.UsageError(
                f"discrepancy {discrepancy_id} has no ambiguity_kind "
                f"(resolution={d.resolution!r}); resolve-ambiguity is "
                f"only valid for Tier-2 pending_ambiguity_resolution "
                f"rows. Use `swing journal discrepancy resolve` for the "
                f"manual resolution surface, or `swing journal "
                f"discrepancy override-correction` for tier-3 overrides."
            )

        # Non-orphan tier-2 rows REQUIRE --choice (the menu-dispatch block
        # below dereferences choice_code without a None-guard). Enforce it here
        # so omitting --choice on a tier-2 row stays exit-2 (the preserved
        # contract), while an orphan resolves with just --reason above.
        if choice_code is None:
            raise click.UsageError(
                "--choice is required for a Tier-2 pending_ambiguity_resolution "
                "discrepancy (only an FK-orphan may omit it)."
            )

        # Validate --choice against the per-ambiguity_kind menu BEFORE
        # touching the service layer (per plan §E.3 acceptance criterion
        # #3 + #4). The classifier's menu for multi_match_within_window
        # is static + parametric — for the parametric pick_schwab_record_<N>
        # branch we delegate to the service-layer dispatcher (which has
        # access to the actual candidate count via its handler-key
        # parametric-prefix dispatch); here we only enforce the static
        # member list + the per-choice --custom-value requirement.
        # Arc 4b: source-direction rows (field_name='missing_journal_row') route
        # to the no-FK-safe menu; others fall through (superset).
        menu = choice_menu_for_discrepancy(d)
        static_codes = {it.code for it in menu}
        # Per-choice --custom-value enforcement requires the
        # `requires_custom_value` flag from the menu entry; record it.
        is_parametric_pick = (
            d.ambiguity_kind == "multi_match_within_window"
            and choice_code.startswith("pick_schwab_record_")
        )

        if choice_code in static_codes:
            menu_item = next(it for it in menu if it.code == choice_code)
            if menu_item.requires_custom_value and custom_value is None:
                shape = (
                    menu_item.expected_payload_shape_description
                    or "<json>"
                )
                raise click.UsageError(
                    f"--custom-value is required for choice "
                    f"{choice_code!r}; expected JSON shape: {shape}"
                )
        elif is_parametric_pick:
            # Parametric pick_schwab_record_<N> ALWAYS requires
            # --custom-value (per T-D.2's parametric entry's
            # `requires_custom_value=True`).
            if custom_value is None:
                raise click.UsageError(
                    f"--custom-value is required for choice "
                    f"{choice_code!r}; expected JSON shape: "
                    '{"price": X.XX, "quantity": Q, '
                    '"fill_datetime": "..."}'
                )
        else:
            valid = sorted(static_codes)
            raise click.UsageError(
                f"--choice {choice_code!r} is not compatible with "
                f"ambiguity_kind={d.ambiguity_kind!r}; valid choices "
                f"per spec §6.2.1 menu: {valid}"
            )

        # Parse --custom-value as JSON (per plan §E.3 acceptance criterion
        # #5 — shape predicate tightening lives at service layer; CLI does
        # basic parse + service handles deeper shape rejection).
        parsed_payload = None
        if custom_value is not None:
            try:
                parsed_payload = _json.loads(custom_value)
            except _json.JSONDecodeError as e:
                raise click.UsageError(
                    f"--custom-value is not valid JSON: {e}; "
                    "expected a JSON object/array per the choice's "
                    "expected_payload_shape_description"
                ) from None

        # Resolve active risk policy id (Phase 9 Sub-bundle A surface).
        try:
            active_policy = read_active_policy(conn)
        except NoActivePolicyError as exc:  # 22-F T-D5 (S-CLICK)
            raise click.ClickException(NO_ACTIVE_POLICY_REFUSAL) from exc

        try:
            if d.field_name == "missing_journal_row":
                # Arc 4b §4.3 — no-FK-safe source-direction resolver (returns
                # None; the back-link + correction_id echo below guard on it).
                apply_source_direction_resolution(
                    conn,
                    discrepancy_id=discrepancy_id,
                    choice_code=choice_code,
                    operator_reason=reason,
                    operator_custom_payload=parsed_payload,
                )
                result = None
                # The source-direction resolver REFUSES a non-pending row
                # (SourceResolutionRejected), so a normal return wrote.
                durable = True
            else:
                result = apply_tier2_resolution(
                    conn,
                    discrepancy_id=discrepancy_id,
                    choice_code=choice_code,
                    operator_custom_payload=parsed_payload,
                    operator_reason=reason,
                    risk_policy_id=active_policy.policy_id,
                    schwab_api_call_id=schwab_api_call_id,
                )
                # 22-F R1-05 + R2-04 (CHARC, option (b)): bound from the
                # WRITER's report -- `wrote` is set inside the service's
                # transaction (False at its step-2 terminal-state idempotent
                # return, which writes nothing).
                durable = result.wrote
            # The C.C tier-2 handlers stamp the forward FK
            # (reconciliation_corrections.schwab_api_call_id) but only
            # the tier-1 path invokes `_back_link_schwab_api_call`. To
            # close the bidirectional audit chain per plan §E.3
            # acceptance criterion #5, back-link from the CLI in a
            # separate-but-immediate transaction. Best-effort: if the
            # service returned a sandbox-style no-op (correction_id is
            # None) or no --schwab-api-call-id was supplied, skip.
            if (
                result is not None
                and schwab_api_call_id is not None
                and result.correction_id is not None
            ):
                from swing.data.repos.schwab_api_calls import (
                    update_call_linked_correction,
                )
                # 22-F T-F2 (C2-05, S-D39): BEGIN inside the try, the
                # rollback trigger is the CLASS, and a rollback that also
                # fails is raised CHAINED from the write error with one
                # MUST BE DISCARDED record (never instead of it, unguarded).
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    update_call_linked_correction(
                        conn,
                        call_id=schwab_api_call_id,
                        correction_id=result.correction_id,
                    )
                    conn.commit()
                except BaseException as link_error:  # noqa: BLE001
                    if conn.in_transaction:
                        try:
                            conn.rollback()
                        except BaseException as cleanup_error:  # noqa: BLE001
                            from swing.trades.entry import log_contained_note
                            log_contained_note(
                                _pe_backfill_logging.getLogger(__name__),
                                cleanup_error,
                                "22-F: the schwab_api_calls back-link of "
                                "correction %s failed (%s) AND its rollback "
                                "failed (%s); in_transaction reads %s after "
                                "the failed rollback; this connection MUST BE "
                                "DISCARDED either way. The tier-2 correction "
                                "itself is already committed.",
                                result.correction_id, link_error,
                                cleanup_error, conn.in_transaction)
                            raise cleanup_error from link_error
                    if not isinstance(link_error, Exception):
                        # An interrupt stays an interrupt.
                        raise
                    # 22-F R1-01 (CHARC-ruled): the tier-2 correction is
                    # already COMMITTED -- the refusal names it (exit 1
                    # stays: the back-link is a real failure).
                    raise click.ClickException(ascii_safe(
                        f"correction {result.correction_id} IS recorded; "
                        f"the schwab_api_calls back-link to call "
                        f"{schwab_api_call_id} failed: {link_error}"
                    )) from link_error
        except CallerHeldTransactionError as e:
            # Should not happen in the CLI path (connection is fresh) —
            # surface as a friendly error rather than a stack trace.
            raise click.ClickException(
                f"transactional discipline violation: {ascii_safe(str(e))}"
            ) from None
        except AlreadySupersededError as e:
            raise click.ClickException(ascii_safe(str(e))) from None
        except ValidatorRejectedError as e:
            raise click.ClickException(
                f"validator rejected the operator choice: {ascii_safe(str(e))}"
            ) from None
        except (ReservedJournalFieldError,
                MultiRowCorrectionOverrideError) as exc:
            # 22-F C1-05/C1-06: bare-`Exception` refusals (deliberately NOT
            # `ValueError`s -- CHARC F-F2 RJFE, no re-base); nothing was
            # written. Typed, not a traceback.
            raise click.ClickException(ascii_safe(str(exc))) from exc
        except ValueError as e:
            # Service-layer ValueError covers: incompatible (kind,
            # choice); missing required payload on the handler; malformed
            # payload at handler-level shape validation. Map to
            # UsageError (exit 2) per plan §E.3 acceptance criterion #9.
            raise click.UsageError(ascii_safe(str(e))) from None
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    if result is not None:
        click.echo(
            f"resolved discrepancy {discrepancy_id} via choice "
            f"{choice_code!r}; correction_id={result.correction_id}"
        )
    else:
        click.echo(
            f"resolved discrepancy {discrepancy_id} via source-direction "
            f"choice {choice_code!r} (terminal; no correction row)"
        )


# ---------------------------------------------------------------------------
# T-D.4 — `swing journal discrepancy override-correction` CLI surface
# (per plan §E.4 + spec §6.4 + OQ-8 confirmation prompt + OQ-15
# AlreadySupersededError chain-head guidance). Routes through the
# canonical C.C service entry `apply_tier3_override` which owns the
# BEGIN IMMEDIATE / COMMIT / ROLLBACK transaction envelope + validator
# chain re-run defense-in-depth + journal mutation + audit row INSERT.
# ---------------------------------------------------------------------------

# Sub-bundle 1 T-1.12 — GENERIC + ID-FREE historical-correction addendum
# (per spec §8.3 OQ-G + plan §A.1.12 R1 M#8 + R2 M#3 + R3 m#1 LOCK).
#
# Single source of truth — appears verbatim as the `--help` epilog on
# `swing journal discrepancy show-correction` AND `override-correction`
# subcommands. Operators reviewing pre-Sub-bundle-1 correction chains see
# this addendum at help-time + know the V1 historical context (order-grain
# vs execution-grain price provenance) without needing the implementer to
# bake operator-local correction IDs into help text.
_HISTORICAL_CORRECTION_NOTE: str = (
    "Note: reconciliation_corrections rows recorded PRIOR to the V2 "
    "mapper widening (swing/integrations/schwab/mappers.py extension to "
    "surface orderActivityCollection[].executionLegs[]; design doc: "
    "docs/superpowers/specs/2026-05-17-schwab-mapper-execution-grain-widening-design.md) "
    "carry ORDER-grain prices in schwab_said_value_json -- the V1 mapper "
    "read order.price (LIMIT for buy/sell, trigger for stops), NOT the "
    "actual execution price. For any correction chain you are reviewing: "
    "the chain head's operator_truth_value_json (when the chain head's "
    "resolution is 'operator_overridden') is the AUTHORITATIVE truth; "
    "intermediate \"Schwab said\" values from V1-era rows may reflect "
    "order-grain limits. From the V2 widening's ship forward, "
    "schwab_said_value_json carries EXECUTION-grain prices via the new "
    "SchwabExecutionLeg dataclass."
)


@discrepancy_group.command(
    "show-correction",
    epilog=_HISTORICAL_CORRECTION_NOTE,
    # Prevent Click from word-wrapping the long spec path inside the epilog
    # at terminal-width-80 (which would break the path on a hyphen and
    # defeat substring searches in operator-actionable tooling). Per
    # plan §A.1.12 acceptance test 4 spec-path verbatim citation lock.
    context_settings={"max_content_width": 200},
)
@click.argument("correction_id", type=int)
@click.pass_context
def discrepancy_show_correction_cmd(ctx, correction_id):
    """Print full detail for a single reconciliation_corrections row.

    Sub-bundle 1 T-1.12 per spec §8.3 OQ-G + plan §A.1.12. Renders the
    audit-history row (~17 columns) analogous to ``discrepancy show`` —
    operator inspects which discrepancy was corrected, what the V1-era
    Schwab-said value was, what the applied correction wrote, and (for
    operator_overridden chains) what the operator-truth value is.

    See the --help epilog for the generic V1 historical-context addendum
    (ORDER-grain vs EXECUTION-grain price provenance for pre-Sub-bundle-1
    correction chains).
    """
    from swing.data.db import connect
    from swing.data.repos.reconciliation_corrections import get_correction

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        c = get_correction(conn, correction_id)
    finally:
        conn.close()
    if c is None:
        raise click.ClickException(f"correction {correction_id} not found")
    # Render correction detail per migration 0019 + dataclass at
    # swing/data/models.py:ReconciliationCorrection field order.
    click.echo(f"correction_id:            {c.correction_id}")
    click.echo(f"discrepancy_id:           {c.discrepancy_id}")
    click.echo(f"correction_action:        {c.correction_action}")
    click.echo(f"correction_choice:        {c.correction_choice}")
    click.echo(f"affected_table:           {c.affected_table}")
    click.echo(f"affected_row_id:          {c.affected_row_id}")
    click.echo(f"field_name:               {c.field_name}")
    click.echo(f"pre_correction_value:     {c.pre_correction_value_json}")
    click.echo(f"source_canonical_value:   {c.source_canonical_value_json}")
    click.echo(f"applied_value:            {c.applied_value_json}")
    click.echo(f"operator_truth_value:     {c.operator_truth_value_json}")
    click.echo(f"applied_at:               {c.applied_at}")
    click.echo(f"applied_by:               {c.applied_by}")
    click.echo(f"correction_set_id:        {c.correction_set_id}")
    click.echo(f"superseded_by_correction: {c.superseded_by_correction_id}")
    click.echo(f"risk_policy_id:           {c.risk_policy_id_at_correction}")
    click.echo(f"schwab_api_call_id:       {c.schwab_api_call_id}")
    click.echo(f"reconciliation_run_id:    {c.reconciliation_run_id}")
    click.echo(f"correction_reason:        {c.correction_reason}")
    click.echo(f"notes:                    {c.notes}")


@discrepancy_group.command(
    "override-correction",
    epilog=_HISTORICAL_CORRECTION_NOTE,
    context_settings={"max_content_width": 200},  # Sub-bundle 1 T-1.12 spec-path verbatim lock
)
@click.argument("correction_id", type=int)
@click.option(
    "--truth-value", "truth_value", required=True,
    help=(
        "JSON payload of operator-truth field values for the override. "
        "Parsed via json.loads; deeper shape + finiteness validation "
        "happens at the service layer (validator chain re-run on "
        "operator-truth BEFORE any mutation, per spec §5.7 Codex R1 "
        "Minor #1 reorder). Example: '{\"price\": 5.25}'."
    ),
)
@click.option(
    "--reason", "reason", required=True,
    help=(
        "Operator-supplied free-text rationale (REQUIRED per spec §6.4 "
        "mandatory). Persisted on the new reconciliation_corrections row "
        "as `correction_reason`."
    ),
)
@click.option(
    "--force", "force", is_flag=True, default=False,
    help=(
        "Bypass the interactive confirmation prompt (non-interactive "
        "mode; per plan §E.4 acceptance criterion #4)."
    ),
)
@click.pass_context
def discrepancy_override_correction_cmd(
    ctx, correction_id, truth_value, reason, force,
):
    """Operator-override a prior tier-1 / tier-2 correction (spec §5.7).

    Inserts a NEW ``reconciliation_corrections`` row with action
    ``operator_overridden`` + ``operator_truth_value_json`` populated;
    stamps the prior row's ``superseded_by_correction_id`` to chain the
    audit history; UPDATEs the journal column to the operator-truth
    value; flips the discrepancy resolution to ``operator_overridden``.

    Confirmation prompt is shown by default. Use ``--force`` for
    non-interactive automation. ``AlreadySupersededError`` is mapped to
    a friendly CLI error naming the current chain-head correction_id so
    the operator knows where to retarget.
    """
    import json as _json

    from swing.data.db import connect
    from swing.data.repos.reconciliation_corrections import (
        get_correction,
        list_corrections_by_discrepancy,
    )
    from swing.data.repos.risk_policy import NoActivePolicyError
    from swing.trades.entry import ascii_safe
    from swing.trades.reconciliation_auto_correct import (
        AlreadySupersededError,
        CallerHeldTransactionError,
        MultiRowCorrectionOverrideError,
        ReservedJournalFieldError,
        ValidatorRejectedError,
        _is_entry_price_sync_row,
        apply_tier3_override,
        discrepancy_target_heads,
    )
    from swing.trades.risk_policy import (
        NO_ACTIVE_POLICY_REFUSAL,
        read_active_policy,
    )

    # Parse --truth-value as JSON BEFORE opening the DB (cheap rejection
    # of malformed payloads; exit 2 via UsageError). Per plan §E.4
    # acceptance criterion #6 error mapping.
    try:
        parsed_truth = _json.loads(truth_value)
    except _json.JSONDecodeError as e:
        raise click.UsageError(
            f"--truth-value is not valid JSON: {e}; expected a JSON "
            "object like '{\"price\": X.XX}'"
        ) from None
    if not isinstance(parsed_truth, dict):
        raise click.UsageError(
            f"--truth-value must be a JSON object (got "
            f"{type(parsed_truth).__name__}); expected shape like "
            "'{\"price\": X.XX}'"
        )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `apply_tier3_override`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        # Surface the current correction row before prompting so the
        # operator sees what they're overriding (per plan §E.4 acceptance
        # criterion #3).
        target = get_correction(conn, correction_id)
        if target is None:
            raise click.UsageError(
                f"correction {correction_id} not found in "
                "reconciliation_corrections"
            )

        # Compute the chain head for friendly guidance — walk the
        # superseded_by_correction_id chain from the supplied id forward
        # via `list_corrections_by_discrepancy` (deterministic
        # applied_at ASC, correction_id ASC ordering).
        #
        # Codex R1 Minor #2 fix — defensive multi-chain-head detection.
        # Invariant: exactly ONE row per discrepancy carries
        # ``superseded_by_correction_id IS NULL`` (the chain head); the
        # service-layer ``apply_tier3_override`` enforces this via the
        # 2-step UPDATE-then-INSERT pattern. If the audit history is
        # corrupted (e.g., manual SQL surgery, schema-rollback artifact,
        # cycle from a future-rev override pattern), multiple chain heads
        # may exist. Pick the HIGHEST correction_id (deterministic
        # tiebreaker; matches the most-recent-row heuristic the service
        # layer would attempt on insert) and surface a clear advisory to
        # the operator so they can audit the corrupt state independently.
        #
        # D113 SF-1 (C-7): a discrepancy's rows need not all target ITS row
        # -- an entry-fill correction leaves the fill row AND the D113 sync
        # row (which targets the trade), a split leaves its anchor and N
        # insertion sentinels -- so several unsuperseded siblings are NOT a
        # corrupted chain. The head is chosen by the ONE selector the
        # idempotent replay uses, among the heads matching the discrepancy's
        # own target; only a target matching no row keeps today's
        # all-siblings computation below, unchanged (C-7 (iii)).
        target_heads = discrepancy_target_heads(conn, target.discrepancy_id)
        chain_head_id: int | None = None
        if not target_heads.fell_back:
            assert target_heads.head is not None  # matching is non-empty
            chain_head_id = target_heads.head.correction_id
            if len(target_heads.matching) > 1:
                head_ids = [r.correction_id for r in target_heads.matching]
                click.echo(
                    f"WARNING: discrepancy {target.discrepancy_id} has "
                    f"MULTIPLE chain heads on its own target "
                    f"(correction_ids={head_ids}); this indicates "
                    f"corrupted audit-chain state (expected exactly one "
                    f"unsuperseded row per target). Picking the last in "
                    f"applied order ({chain_head_id}) as the chain head; "
                    f"audit the corrupt state via `swing journal "
                    f"discrepancy show {target.discrepancy_id}` before "
                    f"proceeding with the override.",
                    err=True,
                )
        else:
            # The fallback: today's all-siblings computation, unchanged.
            sibling_rows = list_corrections_by_discrepancy(
                conn, target.discrepancy_id,
            )
            chain_heads = [
                r for r in sibling_rows
                if r.superseded_by_correction_id is None
            ]
            if len(chain_heads) > 1:
                # Sort by correction_id DESC + pick the highest.
                chain_heads.sort(
                    key=lambda r: r.correction_id, reverse=True,
                )
                chain_head_id = chain_heads[0].correction_id
                head_ids = [r.correction_id for r in chain_heads]
                click.echo(
                    f"WARNING: discrepancy {target.discrepancy_id} has "
                    f"MULTIPLE chain heads (correction_ids={head_ids}); "
                    f"this indicates corrupted audit-chain state (expected "
                    f"exactly one row with superseded_by_correction_id "
                    f"IS NULL). Picking the highest correction_id "
                    f"({chain_head_id}) as the deterministic chain head; "
                    f"audit the corrupt state via `swing journal "
                    f"discrepancy show {target.discrepancy_id}` before "
                    f"proceeding with the override.",
                    err=True,
                )
            elif len(chain_heads) == 1:
                chain_head_id = chain_heads[0].correction_id

        if not force:
            click.echo(
                f"current correction_id={target.correction_id} "
                f"action={target.correction_action} "
                f"affected_table={target.affected_table} "
                f"field={target.field_name} "
                f"applied_value={target.applied_value_json} "
                f"schwab_said={target.source_canonical_value_json}"
            )
            click.echo(f"proposed override: {parsed_truth!r}")
            if _is_entry_price_sync_row(target):
                # D113 (T6, L18): the service refuses a sync-row target
                # whatever the payload; the chain-head line would mislead.
                click.echo(
                    f"correction {target.correction_id} is a D113 "
                    "entry_price sync row: trades.entry_price is derived "
                    "and cannot be overridden; correct the entry FILL's "
                    "correction instead (the sync follows)."
                )
            elif chain_head_id == target.correction_id:
                click.echo(
                    f"this correction (id={target.correction_id}) IS "
                    "the current chain head."
                )
            else:
                click.echo(
                    f"chain head: correction_id={chain_head_id} "
                    "(supplied id is mid-chain; override will still be "
                    "rejected by the service layer with "
                    "AlreadySupersededError)."
                )
            answer = click.prompt(
                "Override this correction? [y/N]",
                default="N",
                show_default=False,
            )
            if not answer or not answer.strip().lower().startswith("y"):
                click.echo("(aborted)")
                return

        # Resolve active risk policy id (Phase 9 Sub-bundle A surface)
        # for the audit-row stamp.
        try:
            active_policy = read_active_policy(conn)
        except NoActivePolicyError as exc:  # 22-F T-D5 (S-CLICK)
            raise click.ClickException(NO_ACTIVE_POLICY_REFUSAL) from exc

        try:
            result = apply_tier3_override(
                conn,
                correction_id=correction_id,
                operator_truth_value=parsed_truth,
                operator_reason=reason,
                risk_policy_id=active_policy.policy_id,
            )
        except CallerHeldTransactionError as e:
            raise click.ClickException(
                f"transactional discipline violation: {ascii_safe(str(e))}"
            ) from None
        except AlreadySupersededError:
            # Friendly message naming the chain-head correction_id per
            # OQ-15 + plan §E.4 acceptance criterion #6 (exit 2). Use
            # the chain head we computed above (more reliable than
            # parsing the service-layer exception text). UsageError
            # exits 2 vs ClickException's 1 — operator-misuse semantics
            # match the "you targeted the wrong row" failure mode.
            head_text = (
                str(chain_head_id) if chain_head_id is not None
                else "unknown"
            )
            raise click.UsageError(
                f"correction {correction_id} is already superseded by "
                f"correction {head_text}; override the chain head "
                f"({head_text}) instead"
            ) from None
        except ValidatorRejectedError as e:
            raise click.ClickException(
                f"validator rejected the operator-truth value: {ascii_safe(str(e))}"
            ) from None
        except (ReservedJournalFieldError,
                MultiRowCorrectionOverrideError) as exc:
            # 22-F C1-05/C1-06: bare-`Exception` refusals (deliberately NOT
            # `ValueError`s -- CHARC F-F2 RJFE, no re-base); nothing was
            # written. Typed, not a traceback.
            raise click.ClickException(ascii_safe(str(exc))) from exc
        except ValueError as e:
            # Service-layer ValueError covers per-shape rejection /
            # missing fields. Map to UsageError (exit 2) per plan §E.4
            # acceptance criterion #6.
            raise click.UsageError(ascii_safe(str(e))) from None
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    click.echo(
        f"override applied: prior correction_id={correction_id}; "
        f"new correction_id={result.correction_id}"
    )


def _compose_forced_bypass_reason(
    discrepancy_id: int,
    ambiguity_kind: str | None,
    operator_reason: str | None,
) -> str:
    """Compose the ``resolution_reason`` for a ``--force`` override of the D22
    pending-ambiguity gate (Arc 20-B).

    ALWAYS non-empty: the system marker names the exact discrepancy + the
    bypassed ``ambiguity_kind`` (which ``resolve_discrepancy`` clears from the
    row on the transition, so recording it here preserves WHICH menu was
    skipped) + records that the tier-2 choice menu was consciously bypassed so
    a future reader sees the override in the audit trail (never a silent
    identical outcome). The operator rationale is appended when supplied.
    ASCII-only (the Windows cp1252 gotcha).
    """
    marker = (
        f"forced-resolve bypass of the ambiguity-choice gate: discrepancy "
        f"{discrepancy_id} was pending_ambiguity_resolution "
        f"(ambiguity_kind={ambiguity_kind}); the tier-2 choice menu was "
        f"skipped via `resolve --force`."
    )
    extra = (operator_reason or "").strip()
    return f"{marker} {extra}" if extra else marker


@discrepancy_group.command("resolve")
@click.argument("discrepancy_id", type=int)
@click.option(
    "--resolution",
    type=click.Choice([
        "journal_corrected", "source_treated_canonical",
        "manual_override", "acknowledged_immaterial",
    ]),
    required=True,
)
@click.option(
    "--reason", default=None,
    help="Required for journal_corrected / source_treated_canonical / "
         "manual_override; optional for acknowledged_immaterial.",
)
@click.option(
    "--material", type=click.IntRange(0, 1), default=None,
    help="Optional override of material_to_review (0 or 1).",
)
@click.option(
    "--mistake-tag", default=None,
    help="Optional mistake_tag from review.py vocabulary.",
)
@click.option(
    "--force", is_flag=True, default=False,
    help=(
        "Override the D22 pending-ambiguity gate: resolve a LIVE "
        "pending_ambiguity_resolution row (subject rows still exist) "
        "directly, bypassing the resolve-ambiguity choice menu. The forced "
        "bypass is RECORDED in the resolution reason (never a silent "
        "outcome). Ignored for FK-orphan + non-pending rows."
    ),
)
@click.pass_context
def discrepancy_resolve_cmd(
    ctx, discrepancy_id, resolution, reason, material, mistake_tag, force,
):
    """Resolve a discrepancy with an operator-supplied resolution + reason."""
    from swing.data.db import connect
    from swing.data.repos.reconciliation import get_discrepancy
    from swing.trades.entry import ascii_safe
    from swing.trades.reconciliation import (
        DiscrepancyResolutionStateError,
        resolve_discrepancy,
    )
    from swing.trades.schwab_reconciliation import orphaned_affected_target

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `resolve_discrepancy`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        # Arc 20-B (D22 gate). The general `discrepancy resolve` must NOT
        # silently bypass the operator choice menu for a
        # pending_ambiguity_resolution row that HAS a viable resolve-ambiguity
        # path. Two such paths exist (mirroring the resolve-ambiguity command's
        # own dispatch):
        #   * a LIVE FK subject (fill/cash_movement/trade set AND the row still
        #     EXISTS) -> the tier-2 choice menu / apply_tier2_resolution;
        #   * a SOURCE-DIRECTION row (field_name == 'missing_journal_row') --
        #     all-FK-null BY DESIGN (the journal row is what's MISSING) but
        #     resolvable via the source_without_journal menu /
        #     apply_source_direction_resolution.
        # Pending rows with NO viable menu path pass UNGATED exactly as today:
        #   * an FK-ORPHAN (subject row raw-deleted) -- the tier-2 resolver
        #     RAISES reading the gone row (detected by REUSING the 19-F
        #     orphaned_affected_target predicate; no second orphan predicate);
        #   * a genuinely no-FK, non-source-direction pending row -- nothing
        #     for _resolve_affected_target to read.
        # Non-pending rows are byte-identical to pre-20-B behavior.
        d = get_discrepancy(conn, discrepancy_id)
        if d is not None and d.resolution == "pending_ambiguity_resolution":
            has_subject_fk = (
                d.fill_id is not None
                or d.cash_movement_id is not None
                or d.trade_id is not None
            )
            is_orphan = orphaned_affected_target(conn, d) is not None
            is_source_direction = d.field_name == "missing_journal_row"
            has_menu_path = (
                (has_subject_fk and not is_orphan) or is_source_direction
            )
            if has_menu_path:
                # Row has a viable resolve-ambiguity path -> gated.
                if not force:
                    raise click.ClickException(
                        f"discrepancy {discrepancy_id} is "
                        f"pending_ambiguity_resolution (a tier-2 ambiguity "
                        f"awaiting an operator choice); `discrepancy resolve` "
                        f"would bypass the choice menu. Resolve it via `swing "
                        f"journal discrepancy resolve-ambiguity "
                        f"{discrepancy_id} --choice <code> --reason ...` (run "
                        f"`swing journal discrepancy show-ambiguity "
                        f"{discrepancy_id}` for the menu), or pass --force to "
                        f"override the gate (the forced bypass is recorded in "
                        f"the resolution reason)."
                    )
                # --force: preserve resolve_discrepancy's reason-required
                # contract. Without this, our non-empty system marker would
                # satisfy that validation and silently drop the operator
                # rationale for a journal_corrected / source_treated_canonical
                # / manual_override resolution (the audit row would record the
                # bypass but not WHY the manual resolution is correct).
                if resolution in (
                    "journal_corrected", "source_treated_canonical",
                    "manual_override",
                ) and not (reason and reason.strip()):
                    raise click.ClickException(
                        f"--reason is required for --resolution {resolution} "
                        f"(even with --force)."
                    )
                # --force: proceed AND record the conscious override on the
                # audit surface (never a silent identical outcome).
                reason = _compose_forced_bypass_reason(
                    discrepancy_id, d.ambiguity_kind, reason,
                )
        # TOCTOU / idempotency pin (mirrors the resolve-ambiguity orphan branch
        # at require_current_resolution=d.resolution): the gate read `d` OUTSIDE
        # resolve_discrepancy's BEGIN IMMEDIATE. Pin ONLY for a pending-read row
        # (the gated-state family) so a concurrent actor cannot terminally
        # resolve the row between the gate read and the lock; NON-pending rows
        # stay byte-identical to pre-20-B (no pin), per the brief.
        require_current = (
            d.resolution
            if d is not None
            and d.resolution == "pending_ambiguity_resolution"
            else None
        )
        try:
            resolve_discrepancy(
                conn,
                discrepancy_id=discrepancy_id,
                resolution=resolution,
                resolution_reason=reason,
                mistake_tag_assigned=mistake_tag,
                material_to_review=material,
                require_current_resolution=require_current,
            )
        except DiscrepancyResolutionStateError as e:
            raise click.ClickException(ascii_safe(str(e))) from None
        except ValueError as e:
            raise click.ClickException(ascii_safe(str(e))) from None
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    click.echo(
        f"Discrepancy {discrepancy_id} resolved: resolution={resolution}"
    )


@main.command("tos-import")
@click.option("--csv", "csv_path", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--dry-run", is_flag=True, help="Print report without committing anything")
@click.option("--auto-confirm", is_flag=True, help="Commit new cash movements without prompting")
@click.option("--verbose", is_flag=True, help=(
    "Surface per-section row counts + per-fill price-comparison detail. "
    "Default output is byte-identical to the non-verbose summary; --verbose "
    "appends an extra block so silent extraction failures (3e.12) are "
    "observable-with-context."
))
@click.pass_context
def tos_import_cmd(ctx, csv_path, dry_run, auto_confirm, verbose):
    """Reconcile a TOS Account Statement CSV against the journal."""
    from pathlib import Path as _Path

    from swing.data.db import connect
    from swing.data.repos.cash import insert_cash
    from swing.journal.tos_import import extract_stock_fills, parse_tos_export, reconcile_tos

    cfg = ctx.obj["config"]
    text = _Path(csv_path).read_text(encoding="utf-8")
    # Surface absent required sections in default mode — the silent-zero
    # failure mode (3e.12) was operator-actionable only via verbose, which
    # left the bare `swing tos-import` invocation diagnostic-free. A
    # warning here is non-disruptive (synthetic fixture has both sections
    # so back-compat tests pass) and turns "matched=0" with no context
    # into "matched=0 because section X is missing — likely upstream
    # format drift."
    _required_sections = ("Cash Balance", "Account Trade History")
    _parsed_for_warn = parse_tos_export(text)
    for _section in _required_sections:
        if _section not in _parsed_for_warn:
            click.echo(
                f"WARNING: '{_section}' section not found in CSV — "
                f"upstream export format may have drifted; "
                f"re-run with --verbose for per-section diagnostics."
            )
    # Single source of truth for the price-comparison tolerance — passed
    # to reconcile_tos AND echoed in verbose output so any future change
    # propagates to both surfaces (Codex R2 Minor 1).
    price_tolerance = 0.01
    report = reconcile_tos(
        db_path=cfg.paths.db_path, tos_text=text,
        price_tolerance=price_tolerance,
    )

    click.echo(f"Cash: {len(report.new_cash_movements)} new, "
               f"{len(report.duplicate_cash_movements)} duplicate")
    for c in report.new_cash_movements:
        click.echo(f"  + {c.kind} ${c.amount:.2f} on {c.date} (ref={c.ref})")
    click.echo(f"Fills: matched={len(report.matched_fills)}, "
               f"already-reconciled={len(report.already_reconciled_fills)}, "
               f"price-mismatch={len(report.price_mismatch_fills)}, "
               f"unmatched OPEN={len(report.unmatched_open_fills)}, "
               f"unmatched CLOSE={len(report.unmatched_close_fills)}")
    for f in report.price_mismatch_fills:
        click.echo(f"  ! PRICE MISMATCH: {f.ticker} {f.date} qty={f.qty} TOS=${f.price:.2f}")
    for f in report.unmatched_open_fills:
        click.echo(f"  ? unmatched OPEN: {f.ticker} {f.date} qty={f.qty} @ ${f.price:.2f}")
    for f in report.unmatched_close_fills:
        click.echo(f"  ? unmatched CLOSE: {f.ticker} {f.date} qty={f.qty} @ ${f.price:.2f}")

    if verbose:
        # Per-section diagnostic. Re-parses the text — cheap, and gives the
        # CLI direct visibility into what `parse_tos_export` saw without
        # widening the reconcile_tos return surface. Also surfaces the
        # silent-zero-result symptom (rows>0 but extracted_fills=0) directly.
        click.echo("")
        click.echo("--- VERBOSE diagnostic ---")
        bom_present = text.startswith("﻿")
        click.echo(
            f"[parse] encoding=utf-8 bom={'yes' if bom_present else 'no'} "
            f"chars={len(text)} bytes={len(text.encode('utf-8'))}"
        )
        sections = parse_tos_export(text)
        for section_label in (
            "Cash Balance", "Account Trade History", "Account Order History",
            "Futures Statements", "Forex Statements", "Crypto Statements",
            "Account Summary", "Equities", "Profits and Losses",
        ):
            rows = sections.get(section_label) or []
            present = "yes" if section_label in sections else "no"
            sample_summary = ""
            if rows:
                # First row's first 2-3 fields summarized — full dict can
                # be wide for ATH (13 cols) but the operator just needs a
                # shape sanity-check: are these the right kind of rows?
                first = rows[0]
                items = list(first.items())[:3]
                sample_summary = " sample={" + ", ".join(
                    f"{k!r}: {v!r}" for k, v in items
                ) + (", ..." if len(first) > 3 else "") + "}"
            click.echo(
                f"[section] {section_label}: detected={present} "
                f"rows={len(rows)}{sample_summary}"
            )
        ath_rows = sections.get("Account Trade History") or []
        skip_log: dict[str, int] = {}
        extracted = list(extract_stock_fills(ath_rows, _skip_log=skip_log))
        click.echo(
            f"[fills] extracted={len(extracted)} from "
            f"{len(ath_rows)} Account Trade History rows; "
            f"tolerance=${price_tolerance:.4f}"
        )
        if skip_log:
            skip_summary = " ".join(
                f"{reason}={count}" for reason, count in sorted(skip_log.items())
            )
            click.echo(f"[skipped] {skip_summary}")
        else:
            click.echo("[skipped] (none)")
        # Per-fill outcome with journal-vs-TOS price comparison.
        for d in report.fill_decisions:
            f = d.fill
            jp = (
                f"journal=${d.journal_price:.4f}"
                if d.journal_price is not None
                else "journal=N/A"
            )
            click.echo(
                f"  [{d.outcome}] {f.ticker} {f.date} {f.side} qty={f.qty} "
                f"TOS=${f.price:.4f} {jp} tol=${d.tolerance:.4f}"
            )

    if dry_run:
        click.echo("Dry run \u2014 no changes committed.")
        return

    if report.new_cash_movements and (auto_confirm or click.confirm(
            f"Commit {len(report.new_cash_movements)} new cash movements?", default=True)):
        conn = connect(cfg.paths.db_path)
        # 22-F T-G1 (F4, S-B02): `durable` is bound once the `with conn:`
        # batch of `insert_cash` has committed; no refusal is raised while
        # this connection is open.
        durable = False
        try:
            with conn:
                for c in report.new_cash_movements:
                    insert_cash(conn, c)
            durable = True
        finally:
            _close_after_writes(conn, durable=durable, pending_refusal=None)
        click.echo("Cash movements committed.")

    if report.unmatched_open_fills and not auto_confirm:
        click.echo(
            "Unmatched OPEN fills require manual entry via `swing trade entry`. "
            "Listing only \u2014 no auto-creation."
        )


@main.group("pipeline")
@click.pass_context
def pipeline_group(ctx: click.Context) -> None:
    """Nightly orchestrator: run, list, force-clear."""
    # `main` skipped the generic cli.log install for the whole pipeline subgroup
    # (so `pipeline run` never touches cli.log). Re-add it here for the NON-run
    # subcommands so `pipeline list` / `force-clear` log to cli.log per spec §5.1.
    # `pipeline run` is the sole pipeline.log installer (pipeline_run_cmd).
    if ctx.invoked_subcommand != "run":
        from swing.logging_setup import install_logging
        install_logging(ctx.obj["config"], surface="cli")


@pipeline_group.command("run")
@click.option("--manual", is_flag=True, help="Mark as a manual (vs scheduled) run")
@click.option(
    "--skip-if-running", is_flag=True,
    help="On a concurrent-run collision, exit with code 75 (EX_TEMPFAIL) "
         "instead of the default 2 -- for unattended/scheduled invocation.",
)
@click.pass_context
def pipeline_run_cmd(ctx, manual, skip_if_running):
    """Run the nightly pipeline."""
    from swing.config_overrides import apply_overrides
    from swing.pipeline import run_pipeline
    # Apply user-config overrides so sensitive cred fields (Finviz token /
    # screen_query) propagate when the web layer spawns this CLI subprocess.
    # Discriminating test for the propagation contract lives in Task 7.
    cfg = apply_overrides(ctx.obj["config"])
    # 19-C Task 2b: unattended fail-closed guard. In --skip-if-running (the
    # scheduled/unattended mode ONLY -- interactive behaviour unchanged), refuse
    # BEFORE acquiring a lease if the actually-imported code tree diverges from
    # the config-derived project root (worktree drift / wrong --config). The
    # editable install resolves the MAIN tree, so a scheduled task that somehow
    # launches a worktree checkout, or is handed a foreign --config, is stopped
    # deterministically (exit 78 = EX_CONFIG) rather than silently preparing the
    # wrong data root (the #5 launch-context vector).
    if skip_if_running:
        import swing.config as _swing_config
        running_root = Path(_swing_config.__file__).resolve().parent.parent
        config_root = getattr(cfg, "project_root", None)
        if config_root is not None and running_root != Path(config_root).resolve():
            click.echo(
                f"Refusing: running code tree {running_root} != config root "
                f"{Path(config_root).resolve()} (worktree drift / wrong --config).",
                err=True,
            )
            ctx.exit(78)
    # Pipeline observability (Arc-1/Arc-2): route through the install_logging
    # composition root (Belt A + Belt B + bounded rotation by construction).
    from swing.logging_setup import install_logging
    install_logging(cfg, surface="pipeline")
    result = run_pipeline(cfg=cfg, trigger="manual" if manual else "scheduled")
    click.echo(f"Run id {result.run_id}: state={result.state}")
    if result.error_message:
        click.echo(f"Error: {result.error_message}", err=True)
    if result.state == "blocked":
        # 19-C Task 2: unattended callers pass --skip-if-running so the wrapper
        # can distinguish a benign collision (another run in progress) from a
        # real failure via a dedicated exit code, without stdout string-matching.
        if skip_if_running:
            click.echo(
                "Pipeline run skipped: another run is already in progress.")
            ctx.exit(75)
        ctx.exit(2)
    if result.state == "failed":
        ctx.exit(1)


@pipeline_group.command("list")
@click.option("--limit", type=int, default=10)
@click.pass_context
def pipeline_list_cmd(ctx, limit):
    """List recent pipeline runs."""
    from swing.data.repos.pipeline import list_recent_runs
    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        runs = list_recent_runs(conn, limit=limit)
    finally:
        conn.close()
    if not runs:
        click.echo("(no runs)")
        return
    click.echo(f"{'ID':>4} {'State':<14} {'Started':<19} {'Session':<10} {'Step':<14}")
    for r in runs:
        click.echo(
            f"{r.id:>4} {r.state:<14} {r.started_ts:<19} "
            f"{r.action_session_date:<10} {(r.current_step or ''):<14}"
        )


@pipeline_group.command("force-clear")
@click.argument("run_id", type=int)
@click.option("--reason", default="admin force clear")
@click.option("--bypass-staleness-check", is_flag=True,
              help="Skip the two-signal staleness check (use with care)")
@click.pass_context
def pipeline_force_clear_cmd(ctx, run_id, reason, bypass_staleness_check):
    """Force-clear a stuck pipeline run (revokes its lease).

    Spec §5.6 requires TWO signals for staleness: heartbeat age AND step-progress
    age must BOTH exceed their thresholds. Only then is force-clear allowed.
    Use --bypass-staleness-check to override (e.g. to clear a crashed run whose
    heartbeat thread outlived the main loop).
    """
    from datetime import datetime as _dt

    from swing.data.repos.pipeline import find_run, force_clear
    from swing.pipeline.staleness import is_stale_eligible

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound once `force_clear`'s
    # `with conn:` has committed; `pending_refusal` is whichever typed
    # refusal is in flight (a declined confirm is `click.Abort`, which is
    # not a refusal and writes nothing -- the bare close).
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        run = find_run(conn, run_id)
        if run is None:
            raise click.ClickException(f"run {run_id} not found")
        if run.state != "running":
            raise click.ClickException(
                f"run {run_id} not in 'running' state (currently {run.state})"
            )

        now = _dt.now()
        heartbeat_age: float | None = None
        step_age: float | None = None
        if run.lease_heartbeat_ts:
            heartbeat_age = (now - _dt.fromisoformat(run.lease_heartbeat_ts)).total_seconds()
        if run.last_step_progress_ts:
            step_age = (now - _dt.fromisoformat(run.last_step_progress_ts)).total_seconds()
        is_stale = is_stale_eligible(run, cfg)

        def _fmt_age(age: float | None) -> str:
            return f"{age:.0f}s" if age is not None else "missing"

        if not is_stale and not bypass_staleness_check:
            raise click.ClickException(
                f"Run {run_id} does not meet staleness threshold "
                f"(heartbeat age {_fmt_age(heartbeat_age)} vs "
                f"{cfg.pipeline.stale_lease_threshold_seconds}s; "
                f"step-progress age {_fmt_age(step_age)} vs "
                f"{cfg.pipeline.stale_step_threshold_seconds}s). "
                "Spec §5.6 requires BOTH signals present and stale. "
                "Use --bypass-staleness-check to override."
            )

        click.confirm(
            f"Force-clear run {run_id} (state={run.state}, "
            f"heartbeat_age={_fmt_age(heartbeat_age)}, step_age={_fmt_age(step_age)})? "
            "Any still-live worker loses its lease and cannot commit further writes.",
            abort=True,
        )
        with conn:
            force_clear(conn, run_id=run_id,
                        error_message=f"{reason} at {now.isoformat(timespec='seconds')}")
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    click.echo(f"Run {run_id} force-cleared.")


@main.group("rs-universe")
def rs_universe_group() -> None:
    """RS reference universe management."""


@rs_universe_group.command("refresh")
@click.option("--source", default="spx_ndx",
              help="Source identifier (default: spx_ndx = SPX + NASDAQ-100)")
@click.pass_context
def rs_universe_refresh_cmd(ctx, source):
    """Regenerate the RS reference universe from source. Snapshots the prior file."""
    from swing.evaluation.rs_refresh import refresh_rs_universe
    cfg = ctx.obj["config"]
    new_version = refresh_rs_universe(dest=cfg.paths.rs_universe_path, source=source)
    click.echo(f"RS universe refreshed: version {new_version}")
    click.echo(f"  Path: {cfg.paths.rs_universe_path}")
    click.echo("  Prior snapshot saved alongside")


@main.command("web")
@click.option("--host", default=None, help="Override [web].host from config")
@click.option("--port", type=int, default=None)
@click.option("--reload", is_flag=True, default=None, help="Enable auto-reload")
@click.pass_context
def web_cmd(ctx, host, port, reload):
    """Run the dashboard on localhost."""
    # Lazy import: do NOT hoist to module top — keeps base install working
    # without [web] extra (invariant 12).
    from swing.config_overrides import apply_overrides
    from swing.web.cli_cmd import run_server
    # F-1 (Phase 14 close-out follow-on): apply user-config overrides so the
    # web process surfaces Schwab credentials (integrations.schwab.client_id /
    # client_secret) + environment the same way the CLI + pipeline entry points
    # do (cli.py:1877 / cli.py:3199). (marketdata_ladder_enabled is tracked-only
    # and already reaches _is_ladder_active; apply_overrides does NOT touch it.)
    # Without this, _construct_web_schwab_client cannot resolve creds at the cfg
    # tier -> returns None -> no checker -> the A-7 badge reads UNKNOWN under
    # healthy tokens. apply_overrides also surfaces account.risk_equity_floor,
    # which create_app's risk-policy divergence hook then reconciles against the
    # DB -- this is CONSISTENT with the established "ratify/reconcile against the
    # EFFECTIVE cfg" discipline (cli.py:268-279). ZERO new schwabdev
    # client-construction sites (config plumbing only; L2 LOCK).
    cfg = apply_overrides(ctx.obj["config"])
    run_server(
        cfg=cfg,
        cfg_path=ctx.obj.get("config_path"),
        host=host, port=port, reload=reload,
    )


@main.group("hypothesis")
def hypothesis_group() -> None:
    """Inspect + mutate the hypothesis investigation registry.

    Backend brief §4.6: only `--status` is mutable via CLI; frozen
    fields (target_sample_size, tripwire thresholds, decision criteria)
    can ONLY be changed via a NEW migration with explicit version bump.
    """


@hypothesis_group.command("list")
@click.pass_context
def hypothesis_list_cmd(ctx: click.Context) -> None:
    """List all registered hypotheses with status + sample progress."""
    from swing.data.db import connect
    from swing.data.repos.hypothesis import list_hypotheses
    from swing.metrics.cohort_intent import intent_exclusion_lines
    from swing.recommendations.hypothesis import compute_tripwire_status
    from swing.trades.entry import ascii_safe
    from swing.trades.frozen_value_evidence import tier2_cohort_lines

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        rows = list_hypotheses(conn)
        # Arc 22-B R1-3: every row's governed read completes BEFORE anything
        # prints, so a raced read on a later hypothesis refuses the whole
        # table (typed, at the CLI boundary) -- never a partial table, never
        # the contradictory row. The reads run in the same order as before.
        from swing.metrics.cohort import CohortReadRacedError
        try:
            statuses = [
                (h, compute_tripwire_status(
                    conn, hypothesis_id=h.id,
                    starting_equity=cfg.account.starting_equity,
                ))
                for h in rows
            ]
        except CohortReadRacedError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        click.echo("ID  STATUS              N/TARGET  TRIPWIRE  NAME")
        for h, tw in statuses:
            tw_label = "FIRED" if tw.any_tripwire_fired else "ok"
            click.echo(
                f"{h.id:<3} {h.status:<19} "
                f"{tw.current_sample}/{h.target_sample_size:<7} "
                f"{tw_label:<9} {h.name}"
            )
            # 22-A2 Task 10 (CHARC G-T10-1 (3)): the cohort's tier-2 names,
            # ONCE, under ITS row -- an exclusion is a fact about that N.
            for named in tier2_cohort_lines(tw.tier2_excluded, tw.tier2_observed):
                click.echo(f"    {named}")
            # Arc 22-B (N3 (a)): the clause-(4) names, under ITS row too.
            for named in intent_exclusion_lines(tw.intent_excluded):
                click.echo(f"    {named}")
    finally:
        conn.close()


@hypothesis_group.command("status")
@click.argument("hypothesis_id", type=int)
@click.pass_context
def hypothesis_status_cmd(ctx: click.Context, hypothesis_id: int) -> None:
    """Print detailed status for one hypothesis."""
    from swing.data.db import connect
    from swing.data.repos.hypothesis import get_hypothesis
    from swing.metrics.cohort_intent import intent_exclusion_lines
    from swing.recommendations.hypothesis import compute_tripwire_status
    from swing.trades.entry import ascii_safe
    from swing.trades.frozen_value_evidence import tier2_cohort_lines

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        h = get_hypothesis(conn, hypothesis_id)
        if h is None:
            raise click.ClickException(f"hypothesis {hypothesis_id} not found")
        # Arc 22-B R1-3: a raced governed read refuses (typed, at the CLI
        # boundary) -- never a traceback, never the contradictory row.
        from swing.metrics.cohort import CohortReadRacedError
        try:
            tw = compute_tripwire_status(
                conn, hypothesis_id=h.id,
                starting_equity=cfg.account.starting_equity,
            )
        except CohortReadRacedError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
    finally:
        conn.close()

    click.echo(f"Hypothesis #{h.id}: {h.name}")
    click.echo(f"  Status:           {h.status}")
    click.echo(f"  Statement:        {h.statement}")
    click.echo(f"  Target sample:    {h.target_sample_size}")
    # 22-A2: a per-cohort DETAIL surface (CHARC G-T10-1 (4)) -- the cohort's
    # full named lines print below the shown N and NO compact marker rides on
    # it (RD G-T10-F4: a pointer to another surface is wrong here).
    click.echo(f"  Current sample:   {tw.current_sample}")
    for named in tier2_cohort_lines(tw.tier2_excluded, tw.tier2_observed):
        click.echo(f"    {named}")
    for named in intent_exclusion_lines(tw.intent_excluded):
        click.echo(f"    {named}")
    click.echo(f"  Decision criteria:{h.decision_criteria}")
    # D29 rider (codex-auto-review): this is the FOURTH criterion-rendering
    # surface and the only CLI one. The preserved pre-registered original is
    # PROVENANCE DETAIL -- a separate labelled line BELOW the live criterion,
    # never spliced into it. Absent entirely on a never-amended row (the
    # migration-0034 NULL semantic: never-amended, not unknown).
    if h.preregistered_decision_criteria is not None:
        click.echo(
            f"  Pre-registered criteria (superseded): "
            f"{h.preregistered_decision_criteria}"
        )
    click.echo(
        f"  Consecutive -1R tripwire: streak {tw.consecutive_max_loss_streak} "
        f"of {h.consecutive_loss_tripwire}"
        + ("  [FIRED]" if tw.consecutive_tripwire_fired else "")
    )
    click.echo(
        f"  Absolute-loss tripwire:   cumulative ${tw.cumulative_loss:+.2f} "
        f"vs {h.absolute_loss_tripwire_pct:.1f}%-of-equity threshold"
        + ("  [FIRED]" if tw.absolute_tripwire_fired else "")
    )
    click.echo(f"  Created at:       {h.created_at}")
    if h.status_changed_at:
        click.echo(f"  Status changed:   {h.status_changed_at}")
        click.echo(f"  Status reason:    {h.status_change_reason or '(none)'}")


@hypothesis_group.command("update")
@click.argument("hypothesis_id", type=int)
@click.option(
    "--status", "new_status", required=True,
    type=click.Choice(["active", "paused", "closed-escaped", "closed-target-met"]),
    help="New status. Frozen fields (target, tripwire thresholds, "
         "decision_criteria) are NOT mutable via CLI.",
)
@click.option(
    "--reason", required=True,
    help="Required free-text reason; recorded to audit trail.",
)
@click.pass_context
def hypothesis_update_cmd(ctx: click.Context, hypothesis_id: int,
                          new_status: str, reason: str) -> None:
    """Update a hypothesis's status. Records change with timestamp + reason.

    Allowed transitions per brief §4.6 + plan §A.1 + spec §3.4.1:
      active   -> paused | closed-escaped | closed-target-met
      paused   -> active | closed-escaped
      closed-escaped -> active
      closed-target-met -> (terminal — no reopen via CLI)

    Phase 9 Sub-bundle C T-C.4: this handler routes through the new
    service helper ``swing/trades/hypothesis.py:update_hypothesis_status_with_audit``
    which (a) appends a hypothesis_status_history audit row in the same
    transaction as the registry UPDATE, (b) treats identity transitions
    (current == new) as NoOpIdentityTransition (INFO, not ERROR) per spec
    §3.4.1 R3 Minor #1.
    """
    from swing.data.db import connect
    from swing.trades.entry import ascii_safe
    from swing.trades.hypothesis import (
        HypothesisStatusTransitionError,
        update_hypothesis_status_with_audit,
    )

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `update_hypothesis_status_with_audit`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        try:
            result = update_hypothesis_status_with_audit(
                conn,
                hypothesis_id=hypothesis_id,
                new_status=new_status,
                change_reason=reason,
            )
        except HypothesisStatusTransitionError as exc:
            raise click.ClickException(f"transition not allowed: {ascii_safe(str(exc))}") from exc
        except ValueError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        # An identity transition writes nothing (the INFO no-op below).
        durable = result != "noop_identity"
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)
    if result == "noop_identity":
        click.echo(
            f"info: hypothesis #{hypothesis_id} already {new_status}; "
            "no change made"
        )
    else:
        click.echo(
            f"hypothesis #{hypothesis_id} -> {new_status} "
            f"(reason: {reason})"
        )


@main.group("finviz")
def finviz_group() -> None:
    """Finviz Elite API integration: fetch + status."""


@finviz_group.command("fetch")
@click.pass_context
def finviz_fetch_cmd(ctx: click.Context) -> None:
    """Fetch the saved-screen via Finviz Elite API + emit canonical CSV.

    Same file-collision behavior as the pipeline step: if today's CSV is
    already present in the inbox, fetch is skipped (manual override).
    """
    from swing.config_overrides import apply_overrides
    from swing.data.db import connect
    from swing.data.repos.finviz_api_calls import list_recent_calls
    from swing.integrations.finviz_api import FinvizPipelineActiveError
    from swing.pipeline.runner import _perform_finviz_fetch_no_lease
    from swing.trades.entry import ascii_safe

    cfg = apply_overrides(ctx.obj["config"])
    conn = connect(cfg.paths.db_path)
    try:
        try:
            # Codex R2 Major-1: missing-credential failures route through the
            # shared helper so the audit trail (finviz_api_calls) records them
            # — same cross-surface observability as the pipeline step. The CLI
            # then translates a status='error' result into a friendly Click
            # exception (preserves the operator-facing token-missing message).
            _perform_finviz_fetch_no_lease(cfg=cfg, conn=conn)
        except FinvizPipelineActiveError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        # code-review I1 (2026-05-06): commit the audit row from the CLI body.
        # insert_call no longer commits internally (broke lease.fenced_write
        # transaction-control contract on the pipeline path); CLI raw-conn
        # callers commit explicitly here. Without this, the implicit
        # transaction would roll back at conn.close() below + the audit row
        # would be lost.
        conn.commit()
        recent = list_recent_calls(conn, limit=1)
        if recent:
            r = recent[0]
            click.echo(
                f"status={r.status}  rows={r.row_count}  "
                f"elapsed={r.response_time_ms}ms  "
                f"signature={(r.signature_hash or '')[:12]}"
            )
            if r.status == "error":
                # Surface the just-written audit row as a friendly CLI failure
                # so exit_code != 0 + the error_message is visible to the
                # operator. The audit row remains in the DB for `swing finviz
                # status` to display later.
                raise click.ClickException(
                    r.error_message or "Finviz fetch failed; see swing finviz status."
                )
    finally:
        conn.close()


@finviz_group.command("status")
@click.option(
    "--limit", type=int, default=10,
    help="Number of recent calls to show (default: 10).",
)
@click.pass_context
def finviz_status_cmd(ctx: click.Context, limit: int) -> None:
    """Show recent Finviz API call history (last N rows)."""
    from swing.data.db import connect
    from swing.data.repos.finviz_api_calls import list_recent_calls

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        rows = list_recent_calls(conn, limit=limit)
    finally:
        conn.close()
    if not rows:
        click.echo("No Finviz API calls recorded yet.")
        return
    click.echo(
        f"{'ts':<22} {'status':<26} {'rows':>5} {'elapsed':>9} "
        f"{'rl_left':>7} {'sig':<12}"
    )
    for r in rows:
        sig = (r.signature_hash or "")[:12].ljust(12)
        rc = r.row_count if r.row_count is not None else "-"
        rt = (
            f"{r.response_time_ms}ms"
            if r.response_time_ms is not None
            else "-"
        )
        rl = (
            r.rate_limit_remaining
            if r.rate_limit_remaining is not None
            else "-"
        )
        click.echo(
            f"{r.ts:<22} {r.status:<26} "
            f"{rc!s:>5} {rt:>9} {rl!s:>7} {sig}"
        )


@main.group("account")
def account_group() -> None:
    """Account-level operator surfaces (V1: equity snapshots only).

    Phase 9 Sub-bundle C T-C.2. Spec §3.5 + §4.4 V1 cadence: operator
    records account net-liquidation snapshots manually (CLI). V2 surfaces
    Schwab API + TOS-CSV co-emission of snapshots with `source` enum
    values reserved at the schema.
    """


@account_group.command("snapshot")
@click.option(
    "--equity", "equity_dollars", type=float, required=True,
    help="Account net-liquidation value (REAL, > 0).",
)
@click.option(
    "--date", "snapshot_date_str", default=None,
    help="Snapshot date YYYY-MM-DD; defaults to last completed NYSE "
         "session per spec §4.4 + §A.9.",
)
@click.option(
    "--notes", default=None,
    help="Optional operator free-text note.",
)
@click.pass_context
def account_snapshot_cmd(
    ctx: click.Context,
    equity_dollars: float,
    snapshot_date_str: str | None,
    notes: str | None,
) -> None:
    """Record an account equity snapshot (source=manual).

    UPSERT semantics keyed on (snapshot_date, source=manual): re-recording
    for the same date updates the row in place (PK preserved). For
    snapshot_dates >7 days in the past relative to today, the CLI prints
    an advisory note + sets the back-recorded flag at read-time (per
    spec §3.5 GAP-FLAGGED policy).
    """
    from datetime import date as _date

    from swing.data.db import connect
    from swing.trades.account_equity_snapshots import (
        is_back_recorded,
        record_snapshot,
    )
    from swing.trades.entry import ascii_safe

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02): `durable` is bound at `record_snapshot`'s OWN
    # return; `pending_refusal` is whichever typed refusal is in flight.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        try:
            snap = record_snapshot(
                conn,
                equity_dollars=equity_dollars,
                snapshot_date=snapshot_date_str,
                notes=notes,
                basis="net_liq",  # operator account-value reading (migration 0029).
            )
        except ValueError as exc:
            raise click.ClickException(ascii_safe(str(exc))) from exc
        durable = True
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    click.echo(
        f"snapshot #{snap.snapshot_id}: {snap.snapshot_date}  "
        f"${snap.equity_dollars:.2f}  source={snap.source}"
    )
    back = is_back_recorded(
        snapshot_date=snap.snapshot_date,
        recorded_at=snap.recorded_at,
    )
    today = _date.today().isoformat()
    if back:
        click.echo(
            f"  (back-recorded: snapshot_date {snap.snapshot_date} is "
            f">7 days before today {today})"
        )


# ============================================================================
# Phase 13 T2.SB1 — `swing patterns` group (T-A.1.5)
#
# `swing patterns label-exemplars` dispatches the pattern-labeler subagent
# for one (window, pattern_class) seed tuple per spec §5.9 step 1. V1 is
# operator-paired per OQ-6: WITHOUT --silver-response-file the CLI emits
# the dispatch payload + guidance; WITH --silver-response-file the CLI
# persists the parsed response as a silver-tier exemplar.
#
# Pattern-class choice constrained to DETECTOR_PATTERN_CLASSES via
# explicit validation (per plan §G.1 T-A.1.5 Step 2). ASCII-only output
# per §A.8 + CLAUDE.md Windows cp1252 stdout gotcha.
# ============================================================================


@main.group("patterns")
def patterns_group() -> None:
    """Phase 13 Theme 2 — pattern labeling + closed-loop review surfaces."""


_LABELING_BAR_REQUIRED_KEYS = frozenset(
    ("date", "open", "high", "low", "close", "volume")
)


def _load_bars_for_labeling_emit(
    *,
    window_bars_file: str | None,
    ticker: str,
    start_date: str,
    end_date: str,
    timeframe: str,
) -> list[dict[str, object]]:
    """Resolve the emit-payload bars list.

    Codex R1 M#1 + M#2 + M#6 closure:
      - operator override via --window-bars-file takes precedence + is
        shape-validated (list of dicts with the canonical OHLCV keys);
      - otherwise yfinance windowed auto-fetch via labeling_bars helper;
      - empty yfinance response raises a ClickException with operator
        guidance pointing at --window-bars-file (V1: silently emitting
        bars=[] would hand an unusable dispatch payload to the subagent).
    """
    import json as _json
    from pathlib import Path as _Path

    from swing.patterns.labeling_bars import (
        autofetch_bars_for_labeling as _autofetch,
    )
    from swing.trades.entry import ascii_safe

    if window_bars_file is not None:
        # Codex R2 Minor #2 closure: catch malformed JSON at the file
        # boundary so the operator sees a clean ClickException instead of
        # a raw json.JSONDecodeError traceback.
        try:
            raw = _json.loads(
                _Path(window_bars_file).read_text(encoding="utf-8")
            )
        except _json.JSONDecodeError as exc:
            raise click.ClickException(
                f"--window-bars-file content is not valid JSON: {ascii_safe(str(exc))}."
            ) from exc
        if not isinstance(raw, list):
            raise click.ClickException(
                "--window-bars-file content must be a JSON array of bar "
                f"objects; got top-level {type(raw).__name__}."
            )
        for idx, bar in enumerate(raw):
            if not isinstance(bar, dict):
                raise click.ClickException(
                    f"--window-bars-file bar #{idx} is "
                    f"{type(bar).__name__}; expected a JSON object with "
                    "keys date/open/high/low/close/volume."
                )
            missing = _LABELING_BAR_REQUIRED_KEYS - set(bar.keys())
            if missing:
                raise click.ClickException(
                    f"--window-bars-file bar #{idx} missing required "
                    f"OHLCV keys: {sorted(missing)}."
                )
        return raw

    bars = _autofetch(
        ticker=ticker,
        start_date=start_date,
        end_date=end_date,
        timeframe=timeframe,
    )
    if not bars:
        raise click.ClickException(
            "yfinance auto-fetch returned no bars for "
            f"{ticker} {start_date}..{end_date} (timeframe={timeframe}). "
            "Possible causes: delisted ticker, transient empty upstream, "
            "rate-limit, or invalid window. Re-run with "
            "--window-bars-file <path> to supply pre-built bars."
        )
    return bars


@patterns_group.command("label-exemplars")
@click.option("--ticker", required=True, type=str)
@click.option(
    "--start", "start_date", required=True, type=str,
    help="ISO date YYYY-MM-DD; window left edge.",
)
@click.option(
    "--end", "end_date", required=True, type=str,
    help="ISO date YYYY-MM-DD; window right edge.",
)
@click.option(
    "--pattern-class", "pattern_class", required=True, type=str,
    help="Detector class (one of: vcp, flat_base, cup_with_handle, "
         "high_tight_flag, double_bottom_w).",
)
@click.option(
    "--timeframe", "timeframe", default="daily",
    type=click.Choice(("daily", "weekly")),
    show_default=True,
)
@click.option(
    "--ai-labeler-version", "ai_labeler_version",
    default="claude-code-pattern-labeler-v1", type=str,
    show_default=True,
)
@click.option(
    "--silver-response-file", "silver_response_file",
    type=click.Path(exists=True, dir_okay=False), default=None,
    help="Path to JSON file with the pattern-labeler subagent's response. "
         "When provided, the CLI persists the parsed response to "
         "pattern_exemplars. When omitted, the CLI emits the dispatch "
         "payload to stdout (operator-paired workflow per OQ-6).",
)
@click.option(
    "--window-bars-file", "window_bars_file",
    type=click.Path(exists=True, dir_okay=False), default=None,
    help="Optional path to JSON file with the window's OHLCV bars "
         "(list of dicts with keys date / open / high / low / close / "
         "volume). Consumed ONLY on the emit-payload path (i.e. when "
         "--silver-response-file is NOT set). When supplied on that "
         "path, the override pins the bars (fixture-pinned "
         "reproducibility) and yfinance is NOT called; when omitted on "
         "that path, the CLI auto-fetches daily bars via yfinance for "
         "the requested (ticker, start, end). The persist path "
         "(--silver-response-file) does not consume bars; if you pass "
         "--window-bars-file together with --silver-response-file, the "
         "file is only checked for existence by click and otherwise "
         "ignored.",
)
@click.pass_context
def label_exemplars_cmd(
    ctx: click.Context,
    *,
    ticker: str,
    start_date: str,
    end_date: str,
    pattern_class: str,
    timeframe: str,
    ai_labeler_version: str,
    silver_response_file: str | None,
    window_bars_file: str | None,
) -> None:
    """Dispatch the pattern-labeler subagent for one (window, pattern_class).

    V1 operator-paired workflow (per OQ-6 + spec section 5.9 step 1):

    \b
    Step A (emit payload):
      swing patterns label-exemplars --ticker ABC --start 2024-01-01 \\
          --end 2024-02-01 --pattern-class vcp
      => writes dispatch payload JSON to stdout for operator handoff.

    \b
    Step B (operator dispatches in Claude Code session, captures response):
      Inside a paired Claude Code session, the operator invokes the
      pattern-labeler subagent with the payload + saves the response to a
      JSON file (e.g. silver.json).

    \b
    Step C (persist):
      swing patterns label-exemplars --ticker ABC --start 2024-01-01 \\
          --end 2024-02-01 --pattern-class vcp \\
          --silver-response-file silver.json
      => parses silver.json + persists one row to pattern_exemplars with
         label_source=claude_silver.
    """
    import json as _json
    from datetime import UTC as _UTC
    from datetime import datetime as _datetime

    from swing.data.db import connect as _connect
    from swing.data.models import DETECTOR_PATTERN_CLASSES as _DPC
    from swing.patterns.labeling import (
        SilverLabelResponse as _SilverLabelResponse,
    )
    from swing.patterns.labeling import (
        fire_claude_silver_label as _fire_claude_silver_label,
    )
    from swing.patterns.spec_static import (
        get_rule_criteria as _get_rule_criteria,
    )
    from swing.patterns.spec_static import (
        get_structural_evidence_schema as _get_evidence_schema,
    )
    from swing.trades.entry import ascii_safe

    if pattern_class not in _DPC:
        raise click.BadParameter(
            f"pattern-class must be one of {list(_DPC)}, got "
            f"{pattern_class!r}",
            param_hint="--pattern-class",
        )

    # T-A.1.5b Defect 2: inline spec section 5.2 through 5.6 rule_criteria
    # + structural_evidence_schema for the requested pattern_class. Static
    # source-of-truth at swing/patterns/spec_static.py (V1 PATCH scope
    # only; T2.SB3+/SB4 detectors MAY rebase onto compute-derived defaults
    # when they land).
    rule_criteria: dict = _get_rule_criteria(pattern_class)
    structural_evidence_schema: dict = _get_evidence_schema(pattern_class)

    # T-A.1.5b Defect 3 (Option B) + Codex R1 M#1 fix: bars auto-fetched
    # ONLY in emit-payload mode. The persist-mode (--silver-response-file)
    # branch does not need bars - the subagent has already labeled - and
    # auto-fetching there would leak an unmocked yfinance call into the
    # persist path (which can fail offline and pollute the test surface).
    if silver_response_file is None:
        bars = _load_bars_for_labeling_emit(
            window_bars_file=window_bars_file,
            ticker=ticker,
            start_date=start_date,
            end_date=end_date,
            timeframe=timeframe,
        )
        window_payload = {
            "ticker": ticker,
            "timeframe": timeframe,
            "start_date": start_date,
            "end_date": end_date,
            "bars": bars,
        }
        payload = {
            "window_payload": window_payload,
            "pattern_class": pattern_class,
            "rule_criteria": rule_criteria,
            "structural_evidence_schema": structural_evidence_schema,
            "ai_labeler_version": ai_labeler_version,
        }
        click.echo(_json.dumps(payload, sort_keys=True, indent=2))
        return

    # With --silver-response-file: parse + persist. No bars needed - the
    # subagent has already labeled the window; the persist path stores
    # ONLY the label rows in pattern_exemplars.
    window_payload = {
        "ticker": ticker,
        "timeframe": timeframe,
        "start_date": start_date,
        "end_date": end_date,
        "bars": [],
    }

    # Codex R3 Minor #1 closure: malformed JSON in --silver-response-file
    # now surfaces as a clean ClickException (matches the --window-bars-file
    # treatment under Codex R2 Minor #2).
    try:
        response_raw = _json.loads(
            Path(silver_response_file).read_text(encoding="utf-8")
        )
    except _json.JSONDecodeError as exc:
        raise click.ClickException(
            f"--silver-response-file content is not valid JSON: {ascii_safe(str(exc))}."
        ) from exc
    # Codex R4 Minor #1 closure: top-level JSON must be an object (dict).
    # A top-level JSON string / array / scalar would otherwise raise raw
    # TypeError on the response_raw["structural_evidence_json"] indexing
    # below, escaping the clean shape-invalid path.
    if not isinstance(response_raw, dict):
        raise click.ClickException(
            "silver-response-file shape invalid: top-level JSON must be "
            f"an object (dict); got {type(response_raw).__name__}."
        )
    # T-A.1.5b Defect 1 + Codex R1 M#3 fix — dict-or-str coercion at
    # structural_evidence_json with JSON-object validation when the input
    # is already a string.
    #
    # The pattern-labeler subagent's documented output contract emits this
    # field as a JSON OBJECT (dict); _SilverLabelResponse stores it as a
    # serialized JSON string for direct sqlite3 binding. Accept both shapes
    # (dict from real subagent + pre-serialized JSON dict string from
    # existing test fixtures); reject anything else with a clear error.
    # Codex R2 M#1 closure: explicit key-presence check so a missing
    # structural_evidence_json key surfaces as a clean shape-invalid error
    # rather than escaping through _SilverLabelResponse.__post_init__'s
    # ValueError (which the except clause widening below ALSO catches as
    # defense-in-depth).
    if "structural_evidence_json" not in response_raw:
        raise click.ClickException(
            "silver-response-file shape invalid: missing required key "
            "'structural_evidence_json' per .claude/agents/"
            "pattern-labeler.md output contract."
        )
    raw_evidence = response_raw["structural_evidence_json"]
    if isinstance(raw_evidence, dict):
        raw_evidence = _json.dumps(raw_evidence, sort_keys=True)
    elif isinstance(raw_evidence, str):
        # Verify the string parses as a JSON OBJECT (not a top-level
        # array / scalar / malformed JSON). Codex R1 M#3 closure: bad
        # strings must NOT silently persist as garbage that fails
        # downstream as a vague DB error.
        try:
            decoded = _json.loads(raw_evidence)
        except _json.JSONDecodeError as exc:
            raise click.ClickException(
                "silver-response-file shape invalid: "
                "structural_evidence_json string is not valid JSON: "
                f"{ascii_safe(str(exc))}."
            ) from exc
        if not isinstance(decoded, dict):
            raise click.ClickException(
                "silver-response-file shape invalid: "
                "structural_evidence_json string must decode to a JSON "
                "object (dict); got "
                f"{type(decoded).__name__}."
            )
        # Re-serialize canonically (sort_keys) for byte-stable persistence.
        raw_evidence = _json.dumps(decoded, sort_keys=True)
    elif raw_evidence is not None:
        raise click.ClickException(
            "silver-response-file shape invalid: "
            "structural_evidence_json must be a JSON object (per the "
            ".claude/agents/pattern-labeler.md contract) OR a pre-serialized "
            f"JSON object string; got {type(raw_evidence).__name__}."
        )
    try:
        response = _SilverLabelResponse(
            evaluation=response_raw["evaluation"],
            confidence=response_raw["confidence"],
            structural_evidence_json=raw_evidence,
            geometric_evidence_narrative=(
                response_raw["geometric_evidence_narrative"]
            ),
        )
    except (KeyError, TypeError, ValueError) as exc:
        # Codex R2 M#1 closure: ValueError added so __post_init__
        # validation failures surface as ClickException (vs raw traceback).
        raise click.ClickException(
            f"silver-response-file shape invalid: {ascii_safe(str(exc))}; expected keys "
            "'evaluation', 'confidence', 'structural_evidence_json', "
            "'geometric_evidence_narrative' per .claude/agents/"
            "pattern-labeler.md output contract."
        ) from exc

    cfg = ctx.obj["config"]
    conn = _connect(cfg.paths.db_path)

    def _dispatch_from_file(**_kwargs: object) -> _SilverLabelResponse:
        return response

    # 22-F T-G1 (F4, S-B02; CHARC STOP-5): `durable` is bound at
    # `fire_claude_silver_label`'s OWN return (it commits its INSERT inside
    # its own `with conn:`); `pending_refusal` is whichever typed refusal is
    # in flight (the shape-invalid refusal is raised before the INSERT).
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        try:
            exemplar_id = _fire_claude_silver_label(
                conn,
                ticker=ticker,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date,
                pattern_class=pattern_class,
                window_payload=window_payload,
                rule_criteria=rule_criteria,
                structural_evidence_schema=structural_evidence_schema,
                ai_labeler_version=ai_labeler_version,
                dispatch_subagent=_dispatch_from_file,
                now_fn=lambda: _datetime.now(_UTC).isoformat(),
            )
            durable = True
        except ValueError as exc:
            # Codex R4 M#1 closure: service-layer ValueErrors (most notably
            # _map_silver_evaluation_to_decision rejecting
            # `relabel:<same_class_as_proposed>` per spec section 3.1
            # invariant #1) surface as a clean shape-invalid ClickException
            # rather than a raw traceback. The dataclass __post_init__
            # cannot detect the same-class collision because it doesn't
            # know the proposed pattern_class context; the service layer
            # owns that check.
            raise click.ClickException(
                "silver-response-file shape invalid: "
                f"{ascii_safe(str(exc))}"
            ) from exc
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)

    click.echo(
        f"silver exemplar persisted: id={exemplar_id} ticker={ticker} "
        f"pattern_class={pattern_class} final_decision="
        f"{response.evaluation}"
    )


# ============================================================================
# Phase 13 T-T4.SB.4 Sub-task 4E (OQ-2.2 LOCK) — `swing patterns
# label-corpus-all` operator-paired bulk relabel emit-mode CLI.
#
# OQ-2.2 disposition: ship the corpus-all path as operator-paired V1.
# Production labeling is operator-paired by design (no in-process Agent
# tool callable from Python; LabelingDispatchError gates the
# subagent-callable kwarg). The CLI therefore EMITS one dispatch payload
# per claude_silver row to stdout as JSONL (one line per row) so the
# operator can iterate in a paired session + persist each response via
# the existing `label-exemplars --silver-response-file` path.
#
# Scope per spec section 5.9 step 5 + V1 simplification:
#   - Includes ONLY `label_source IN ('claude_silver', 'codex_silver')`
#     rows: gold rows are operator-validated + MUST NOT be relabeled;
#     other tiers (synthetic / perturbation / closed_loop / organic)
#     are out of the silver-tier review scope.
#   - Bars are NOT auto-fetched (would blast yfinance with N requests
#     + breach the OhlcvCache sliding-window breaker for any sizable
#     corpus). The emit payload includes `bars: []`; the operator's
#     paired session re-runs `label-exemplars --window-bars-file`
#     per row OR consults the original corpus dump bars.
#   - CTRL-C safe (no DB writes from the emit path).
#
# V1 simplification (banked in return report): no per-row persist
# subcommand. The operator iterates `label-exemplars --silver-response-file`
# per response file. V2 candidates: `--silver-response-dir <dir>` bulk
# persist; `--bars-cache-dir <dir>` reuse cached bars per row.
#
# ASCII-only output per CLAUDE.md Windows cp1252 stdout gotcha.
# ============================================================================


@patterns_group.command("label-corpus-all")
@click.option(
    "--ai-labeler-version", "ai_labeler_version",
    default="claude-code-pattern-labeler-v1", type=str,
    show_default=True,
    help="Stamped on subsequent persist invocations (operator passes "
         "via --ai-labeler-version on label-exemplars per row).",
)
@click.option(
    "--limit", "limit", type=int, default=None,
    help="Optional cap on the number of corpus rows to emit "
         "(operator-paired iteration convenience).",
)
@click.pass_context
def label_corpus_all_cmd(
    ctx: click.Context,
    *,
    ai_labeler_version: str,
    limit: int | None,
) -> None:
    """Emit per-exemplar dispatch payloads for operator-paired bulk relabel.

    \b
    OQ-2.2 LOCK — operator-paired bulk relabel for the silver corpus.

    \b
    Iterates `pattern_exemplars` rows where
    `label_source IN ('claude_silver', 'codex_silver')`, emits one
    JSON dispatch payload per row to stdout (JSONL), and exits 0.
    Bars are NOT auto-fetched; the operator's paired Claude Code
    session re-runs `label-exemplars --silver-response-file <path>`
    per-row to persist each response.

    \b
    V1 simplification (return-report-banked): emit-only — no
    per-row persist subcommand. CTRL-C is safe (no DB writes).
    """
    import json as _json

    from swing.data.db import connect as _connect
    from swing.data.repos import pattern_exemplars as _ex_repo
    from swing.patterns.spec_static import (
        get_rule_criteria as _get_rule_criteria,
    )
    from swing.patterns.spec_static import (
        get_structural_evidence_schema as _get_evidence_schema,
    )
    from swing.trades.entry import ascii_safe

    cfg = ctx.obj["config"]
    conn = _connect(cfg.paths.db_path)
    try:
        # Iterate claude_silver + codex_silver rows in deterministic id
        # order; gold + other tiers are out of scope (gold is
        # operator-validated + relabeling it would clobber the audit
        # trail; other tiers carry non-silver semantics).
        try:
            silver_rows = _ex_repo.list_exemplars(
                conn, label_source="claude_silver",
            )
        except Exception as exc:  # noqa: BLE001
            raise click.ClickException(
                f"failed to enumerate claude_silver corpus rows: {ascii_safe(str(exc))}"
            ) from exc
        codex_rows = _ex_repo.list_exemplars(
            conn, label_source="codex_silver",
        )
        all_rows = sorted(
            list(silver_rows) + list(codex_rows),
            key=lambda r: (r.id if r.id is not None else 0),
        )
        if limit is not None and limit >= 0:
            all_rows = all_rows[:limit]

        if not all_rows:
            click.echo(
                "no silver-tier exemplars found in corpus "
                "(label_source IN claude_silver | codex_silver). "
                "Run `swing patterns label-exemplars` first to "
                "bootstrap the silver corpus."
            )
            return

        emitted = 0
        for row in all_rows:
            try:
                rule_criteria = _get_rule_criteria(
                    row.proposed_pattern_class,
                )
                structural_evidence_schema = _get_evidence_schema(
                    row.proposed_pattern_class,
                )
            except (KeyError, ValueError) as exc:
                # Service-layer ValueError wrap at CLI boundary
                # (CLAUDE.md gotcha): surface as a clean per-row
                # warning + continue (CTRL-C-safe; no partial writes).
                click.echo(
                    f"# skip row id={row.id} ticker={row.ticker} "
                    f"pattern_class={row.proposed_pattern_class}: "
                    f"spec_static lookup failed: {exc}",
                    err=True,
                )
                continue

            window_payload = {
                "ticker": row.ticker,
                "timeframe": row.timeframe,
                "start_date": row.start_date,
                "end_date": row.end_date,
                # bars=[] per emit-mode contract; operator runs the
                # label-exemplars per-row persist path with
                # --window-bars-file OR auto-fetched bars.
                "bars": [],
            }
            payload = {
                "exemplar_id": row.id,
                "ticker": row.ticker,
                "pattern_class": row.proposed_pattern_class,
                "window_payload": window_payload,
                "rule_criteria": rule_criteria,
                "structural_evidence_schema": structural_evidence_schema,
                "ai_labeler_version": ai_labeler_version,
            }
            # JSONL: one compact JSON object per line (operator-friendly
            # `head -n 1 | jq` workflow).
            click.echo(_json.dumps(payload, sort_keys=True))
            emitted += 1

        click.echo(
            f"# emitted {emitted} dispatch payload(s) for "
            f"operator-paired relabel. Iterate via the paired Claude "
            "Code session + persist each response with "
            "`swing patterns label-exemplars --silver-response-file "
            "<response.json> --ticker <ticker> --start <start> "
            "--end <end> --pattern-class <class>`.",
            err=True,
        )
    finally:
        conn.close()


# ============================================================================
# T-A.1.8 — `swing patterns review-silver-with-codex` CLI subcommand
#
# Per closer dispatch brief T-1.8.1 + spec section 5.9 step 4 + OQ-5 phased
# rollout: random-15% Codex 2nd-reviewer dispatch wiring for the V1 phase
# (HARD-CODED phase='t2_sb1' per L9 LOCK — NO high-stakes disagreement
# clause activation; T2.SB3+/SB4 retroactively enables that path).
#
# Operator-paired V1 workflow (mirrors `label-exemplars` shape per OQ-6):
#   Step A (emit/sample):
#     swing patterns review-silver-with-codex --exemplar-id 5 --seed 42
#       => emits dispatch payload JSON if random-15% sample fires;
#          emits skip-note + exit 0 if sample does NOT fire.
#   Step B (operator dispatches Codex via paired session; saves response).
#   Step C (persist):
#     swing patterns review-silver-with-codex --exemplar-id 5 \
#         --codex-response-file codex.json
#       => bypasses policy gate (operator's response collection IS the
#          dispatch decision) via forced-fire rng so the existing
#          service-layer fire_codex_review_for_silver_row is exercised
#          end-to-end (per T-1.8.1 acceptance criterion #1).
#
# ASCII-only output per CLAUDE.md Windows cp1252 stdout gotcha.
# ============================================================================


@patterns_group.command("review-silver-with-codex")
@click.option(
    "--exemplar-id", "exemplar_id", required=True, type=int,
    help="pattern_exemplars.id of the claude_silver parent row to review.",
)
@click.option(
    "--seed", "seed", type=int, default=None,
    help="Optional integer seed for the random-15% sampling RNG. When "
         "omitted in emit mode, the sampling uses an unseeded random.Random "
         "(production); when supplied, the decision is deterministic "
         "(operator-paired pairing of emit + persist invocations). The "
         "persist path (--codex-response-file) IGNORES --seed because the "
         "operator's response collection IS the dispatch decision.",
)
@click.option(
    "--codex-response-file", "codex_response_file",
    type=click.Path(exists=True, dir_okay=False), default=None,
    help="Path to JSON file with the Codex 2nd-reviewer response per the "
         "CodexReviewResponse contract (keys: agreed, alternative_evaluation, "
         "alternative_confidence, alternative_structural_evidence_json, "
         "alternative_labeler_evidence_json). When provided, the CLI parses "
         "the response + invokes fire_codex_review_for_silver_row with a "
         "forced-fire RNG (bypassing the random-15% sampling gate because "
         "the operator's response collection IS the dispatch decision). When "
         "omitted, the CLI emits the dispatch payload to stdout (emit mode).",
)
@click.option(
    "--ai-labeler-version", "ai_labeler_version",
    default="gpt-5-codex-dispatch", type=str, show_default=True,
)
@click.pass_context
def review_silver_with_codex_cmd(
    ctx: click.Context,
    *,
    exemplar_id: int,
    seed: int | None,
    codex_response_file: str | None,
    ai_labeler_version: str,
) -> None:
    """Dispatch + persist Codex 2nd-reviewer for one claude_silver exemplar.

    \b
    V1 phase HARD-CODES phase='t2_sb1' per L9 LOCK (random-15% sampling
    ONLY; high-stakes disagreement clause activates at T2.SB3+/SB4
    retroactively per spec section A.6 + OQ-5).

    \b
    Step A (emit/sample): no --codex-response-file => sample + maybe emit
    payload. Exit 0 either way (skip is not an error).

    \b
    Step C (persist): with --codex-response-file => parse + invoke
    fire_codex_review_for_silver_row; persist codex_silver row on
    disagreement; flip parent codex_reviewed + codex_agreement either way.
    """
    import json as _json
    import random as _random
    from pathlib import Path as _Path

    from swing.data.db import connect as _connect
    from swing.data.repos import pattern_exemplars as _exemplars_repo
    from swing.patterns.labeling import (
        CODEX_RANDOM_SAMPLE_PROBABILITY as _CODEX_PROB,
    )
    from swing.patterns.labeling import (
        CodexReviewResponse as _CodexReviewResponse,
    )
    from swing.patterns.labeling import (
        fire_codex_review_for_silver_row as _fire_codex,
    )
    from swing.patterns.labeling import (
        should_fire_codex as _should_fire,
    )
    from swing.patterns.spec_static import (
        get_rule_criteria as _get_rule_criteria,
    )
    from swing.patterns.spec_static import (
        get_structural_evidence_schema as _get_evidence_schema,
    )
    from swing.trades.entry import ascii_safe

    cfg = ctx.obj["config"]
    conn = _connect(cfg.paths.db_path)
    # 22-F T-G1 (F4, S-B02; CHARC STOP-5): `durable` is bound at
    # `fire_codex_review_for_silver_row`'s OWN return (it commits the parent
    # UPDATE and any codex_silver INSERT inside its own `with conn:`; the
    # forced RNG below makes the review fire, so its return is always after
    # a commit); `pending_refusal` is whichever typed refusal is in flight
    # (every refusal here is raised before that commit). Emit mode writes
    # nothing and keeps the bare close.
    durable = False
    pending_refusal: click.ClickException | None = None
    try:
        parent = _exemplars_repo.get_exemplar_by_id(conn, exemplar_id)
        if parent is None:
            raise click.ClickException(
                f"exemplar {exemplar_id} not found in pattern_exemplars."
            )
        # L9 LOCK + service-layer invariant: codex review fires ONLY on
        # claude_silver rows. The fire_codex_review_for_silver_row helper
        # itself rejects non-claude_silver inputs; we duplicate the check
        # here so the emit-mode path also short-circuits with a clean
        # ClickException + routing hint.
        if parent.label_source != "claude_silver":
            raise click.ClickException(
                f"exemplar {exemplar_id} has label_source="
                f"{parent.label_source!r}; Codex 2nd-review fires ONLY on "
                f"claude_silver rows. (curated_gold rows are operator-"
                f"validated terminal; codex_silver rows are themselves "
                f"disagreement-chain children and are not re-reviewed.)"
            )

        if codex_response_file is None:
            _emit_or_skip_payload(
                parent=parent,
                exemplar_id=exemplar_id,
                seed=seed,
                random_sample_probability=_CODEX_PROB,
                should_fire=_should_fire,
                get_rule_criteria=_get_rule_criteria,
                get_evidence_schema=_get_evidence_schema,
            )
            return

        # Persist mode: parse response + invoke fire_codex_review_for_silver_row.
        try:
            response_raw = _json.loads(
                _Path(codex_response_file).read_text(encoding="utf-8")
            )
        except _json.JSONDecodeError as exc:
            raise click.ClickException(
                f"--codex-response-file content is not valid JSON: {ascii_safe(str(exc))}."
            ) from exc
        if not isinstance(response_raw, dict):
            raise click.ClickException(
                "codex-response-file shape invalid: top-level JSON must be "
                f"an object (dict); got {type(response_raw).__name__}."
            )
        if "agreed" not in response_raw:
            raise click.ClickException(
                "codex-response-file shape invalid: missing required key "
                "'agreed' per CodexReviewResponse contract."
            )
        # Codex R1 Major #1 closure: strict bool validation at CLI
        # boundary. Loose `bool(response_raw["agreed"])` would silently
        # treat JSON like `{"agreed": "false"}` as True (because the
        # non-empty string "false" is truthy), recording a disagreement
        # as agreement + skipping the codex_silver row insertion. JSON
        # has a real bool type — reject anything else explicitly with a
        # routing-hint error. Defense-in-depth: __post_init__ in
        # CodexReviewResponse also runtime-validates per the same lesson
        # family (T-A.1.5b R3 M#1 Literal[...] not runtime-enforced).
        if not isinstance(response_raw["agreed"], bool):
            raise click.ClickException(
                "codex-response-file shape invalid: 'agreed' must be a "
                "JSON boolean (true/false); got "
                f"{type(response_raw['agreed']).__name__} "
                f"value={response_raw['agreed']!r}. Common mistake: "
                'quoting the value (e.g. {"agreed": "false"}) — drop '
                "the quotes."
            )
        try:
            codex_response = _CodexReviewResponse(
                agreed=response_raw["agreed"],
                alternative_evaluation=response_raw.get(
                    "alternative_evaluation",
                ),
                alternative_confidence=response_raw.get(
                    "alternative_confidence",
                ),
                alternative_structural_evidence_json=response_raw.get(
                    "alternative_structural_evidence_json",
                ),
                alternative_labeler_evidence_json=response_raw.get(
                    "alternative_labeler_evidence_json",
                ),
            )
        except (TypeError, ValueError) as exc:
            raise click.ClickException(
                f"codex-response-file shape invalid: {ascii_safe(str(exc))}"
            ) from exc

        def _dispatch_from_file(
            **_kwargs: object,
        ) -> _CodexReviewResponse:
            return codex_response

        # Forced-fire RNG: the operator's response collection IS the
        # dispatch decision; bypass the random-15% sampling gate at the
        # service layer by feeding a deterministic Random whose first
        # .random() draw is well below the threshold. This still exercises
        # should_fire_codex inside fire_codex_review_for_silver_row end-to-
        # end (T-1.8.1 acceptance criterion #1).
        #
        # Pre-computed: random.Random(1).random() == 0.13436424411240122,
        # comfortably below CODEX_RANDOM_SAMPLE_PROBABILITY (0.15) for the
        # T2.SB1 phase. The defensive invariant assertion guards against a
        # future CPython-stdlib Mersenne Twister regression that would
        # silently break the gate (Python promises stable PRNG output for
        # a given seed, but the assertion makes the regression LOUD).
        forced_rng = _random.Random(1)
        _probe_rng = _random.Random(1)
        _probe = _probe_rng.random()
        if _probe >= _CODEX_PROB:
            raise click.ClickException(
                "internal invariant violated: random.Random(1).random() = "
                f"{_probe:.6f} >= CODEX_RANDOM_SAMPLE_PROBABILITY = "
                f"{_CODEX_PROB:.6f}; PRNG-output regression in CPython "
                "stdlib. Persist path cannot guarantee should_fire_codex "
                "fire decision; halting."
            )

        try:
            codex_id = _fire_codex(
                conn,
                exemplar_id=exemplar_id,
                phase="t2_sb1",
                silver_confidence=None,
                geometric_score=None,
                ai_labeler_version=ai_labeler_version,
                codex_dispatch=_dispatch_from_file,
                rng=forced_rng,
            )
            durable = True
        except ValueError as exc:
            # Service-layer ValueError (e.g., CodexReviewResponse.agreed=
            # False but missing alternative_evaluation) -> clean
            # ClickException per T-A.1.5b R4 M#1 forward-binding lesson.
            raise click.ClickException(
                f"codex-response-file shape invalid: {ascii_safe(str(exc))}"
            ) from exc

        if codex_response.agreed:
            click.echo(
                f"codex agreement recorded: exemplar_id={exemplar_id} "
                f"codex_agreement=1 (no new row inserted)"
            )
        else:
            click.echo(
                f"codex_silver row persisted: id={codex_id} "
                f"parent_exemplar_id={exemplar_id} final_decision="
                f"{codex_response.alternative_evaluation}"
            )
    except click.ClickException as exc:
        pending_refusal = exc
        raise
    finally:
        _close_after_writes(conn, durable=durable,
                            pending_refusal=pending_refusal)


def _emit_or_skip_payload(
    *,
    parent: object,
    exemplar_id: int,
    seed: int | None,
    random_sample_probability: float,
    should_fire: object,
    get_rule_criteria: object,
    get_evidence_schema: object,
) -> None:
    """Emit dispatch payload OR skip-note per random-15% sampling decision.

    Pure stdout side-effect; no DB writes. Helper extracted so the persist
    path can stay tight + the emit-vs-skip branch is independently testable.
    """
    import json as _json
    import random as _random

    rng = _random.Random(seed) if seed is not None else _random.Random()
    fire = should_fire(phase="t2_sb1", rng=rng)
    if not fire:
        click.echo(
            f"[skip] exemplar {exemplar_id} not selected by random-"
            f"{int(random_sample_probability * 100)}% sample"
            + (f" (seed={seed})" if seed is not None else "")
            + ". No Codex dispatch fired."
        )
        return

    # Fire: emit dispatch payload JSON to stdout for operator-paired Codex
    # dispatch handoff (mirrors label-exemplars emit-payload contract).
    rule_criteria = get_rule_criteria(parent.proposed_pattern_class)
    structural_evidence_schema = get_evidence_schema(
        parent.proposed_pattern_class,
    )
    payload = {
        "parent_exemplar_id": exemplar_id,
        "parent_label_source": parent.label_source,
        "proposed_pattern_class": parent.proposed_pattern_class,
        "ticker": parent.ticker,
        "timeframe": parent.timeframe,
        "start_date": parent.start_date,
        "end_date": parent.end_date,
        "claude_silver_evaluation": parent.final_decision,
        "claude_silver_final_pattern_class": parent.final_pattern_class,
        "claude_silver_structural_evidence_json": (
            parent.structural_evidence_json
        ),
        "claude_silver_labeler_evidence_json": (
            parent.labeler_evidence_json
        ),
        "rule_criteria": rule_criteria,
        "structural_evidence_schema": structural_evidence_schema,
        "operator_guidance": (
            "Dispatch the copowers Codex MCP server with the claude silver "
            "label above + the rule_criteria + structural_evidence_schema. "
            "Capture the Codex response JSON per the CodexReviewResponse "
            "contract (agreed: bool; alternative_evaluation; "
            "alternative_confidence; alternative_structural_evidence_json) "
            "+ rerun this CLI with --codex-response-file <path> to persist."
        ),
    }
    click.echo(_json.dumps(payload, sort_keys=True, indent=2))


# ===========================================================================
# Phase 13 T2.SB6c T-A.6c.3 — §1.5.2 amendment: one-shot Path C backfill of
# pattern_exemplars.labeler_evidence_json (synthesize rule_criteria from
# pattern_exemplars.geometric_score_json COLUMN; copy narrative from
# geometric_evidence_narrative payload key; preserve original keys;
# idempotent; fail-soft per row).
# ===========================================================================

_pe_backfill_logger = _pe_backfill_logging.getLogger(__name__)


def _synthesize_rule_criteria_from_geometric_score(
    geometric_score_json: str | None,
) -> list[dict]:
    """Synthesize rule_criteria array from geometric_score_json column.

    Input: the geometric_score_json TEXT column value (NOT a key inside
           labeler_evidence_json).
    Output: list of {"name": str, "status": "pass"|"fail",
                     "evidence_value": str, "threshold": str,
                     "tolerance": str | None} entries.

    Returns empty list when geometric_score_json is NULL/empty OR when
    its JSON shape does not match the expected {"rules": {...}}
    convention (e.g. older shapes with "criteria": [...] array — V2
    candidate to widen).
    """
    if not geometric_score_json:
        return []
    import json as _json
    try:
        parsed = _json.loads(geometric_score_json)
    except _json.JSONDecodeError:
        return []
    if not isinstance(parsed, dict):
        return []
    criteria: list[dict] = []
    rules = parsed.get("rules") or {}
    if isinstance(rules, dict):
        # Sort by rule name for deterministic ordering (idempotency-safe).
        for rule_name in sorted(rules.keys()):
            rule_result = rules[rule_name]
            if not isinstance(rule_result, dict):
                continue
            passed = rule_result.get("pass")
            criteria.append({
                "name": rule_name,
                "status": "pass" if passed else "fail",
                "evidence_value": str(rule_result.get("value", "")),
                "threshold": str(rule_result.get("threshold", "")),
                "tolerance": (
                    str(rule_result.get("tolerance"))
                    if rule_result.get("tolerance") is not None else None
                ),
            })
    return criteria


def patterns_exemplars_backfill_labeler_evidence_run(conn) -> tuple[int, int]:
    """One-shot Path C backfill runner; returns (augmented, skipped).

    Idempotent: re-runs are no-ops on already-augmented payloads (detected
    by ``rule_criteria`` + ``narrative`` keys present pre-run).

    Skips rows where ``labeler_evidence_json IS NULL`` (Invariant #5
    NULL-required source class).

    Per Codex R2 MAJOR #5 closure: if ``rule_criteria`` missing AND
    ``geometric_score_json`` is NULL/empty, the row is SKIPPED (do NOT
    write an empty rule_criteria array; the operator can re-run after
    populating geometric_score_json).

    Fail-soft per row: any exception is WARN-logged + the row is skipped.
    """
    import json as _json

    from swing.data.repos.pattern_exemplars import (
        list_exemplars,
        update_exemplar_labeler_evidence_json,
    )

    augmented, skipped = 0, 0
    for row in list_exemplars(conn):
        if row.labeler_evidence_json is None:
            # Invariant #5 NULL-required source class; not eligible.
            continue
        try:
            payload = _json.loads(row.labeler_evidence_json)
            if not isinstance(payload, dict):
                _pe_backfill_logger.warning(
                    "backfill skipped exemplar %s: labeler_evidence_json "
                    "is not a JSON object", row.id,
                )
                skipped += 1
                continue
            if "rule_criteria" in payload and "narrative" in payload:
                # Already augmented; idempotent skip.
                skipped += 1
                continue
            # Per Codex R2 MAJOR #5: when rule_criteria is missing AND
            # geometric_score_json is unavailable, skip the row.
            if "rule_criteria" not in payload and not row.geometric_score_json:
                _pe_backfill_logger.warning(
                    "backfill skipped exemplar %s: geometric_score_json is "
                    "NULL/empty; rule_criteria cannot be synthesized",
                    row.id,
                )
                skipped += 1
                continue
            if "narrative" not in payload:
                payload["narrative"] = payload.get(
                    "geometric_evidence_narrative", "",
                )
            if "rule_criteria" not in payload:
                payload["rule_criteria"] = (
                    _synthesize_rule_criteria_from_geometric_score(
                        row.geometric_score_json,
                    )
                )
            new_json = _json.dumps(payload, sort_keys=True)
            with conn:
                update_exemplar_labeler_evidence_json(
                    conn, row.id, new_json,
                )
            augmented += 1
        except Exception as exc:  # fail-soft per row
            _pe_backfill_logger.warning(
                "backfill skipped exemplar %s: %s", row.id, exc,
            )
            skipped += 1
    return augmented, skipped


@main.command("patterns-exemplars-backfill-labeler-evidence")
@click.pass_context
def patterns_exemplars_backfill_labeler_evidence(ctx: click.Context) -> None:
    """Phase 13 T2.SB6c T-A.6c.3 — Path C one-shot backfill.

    Synthesizes ``rule_criteria`` + ``narrative`` keys on existing
    ``pattern_exemplars.labeler_evidence_json`` payloads.

    Idempotent + fail-soft per row. ASCII-only output per Windows cp1252
    stdout safety.
    """
    from swing.data.db import connect

    cfg = ctx.obj["config"]
    conn = connect(cfg.paths.db_path)
    try:
        augmented, skipped = patterns_exemplars_backfill_labeler_evidence_run(
            conn,
        )
    finally:
        conn.close()
    click.echo(f"Augmented: {augmented}; Skipped: {skipped}")


# ---------------------------------------------------------------------------
# Phase 13 T4.SB T-T4.SB.1 -- ``swing diagnose`` subcommand group.
#
# Read-only diagnostics: A+ sensitivity sweep harness + metrics-wiring audit.
# Each subcommand emits a deterministic markdown report (+ CSV sidecar where
# applicable) to ``exports/diagnostics/`` and writes ZERO domain rows.
# Per cumulative gotchas: ValueError-wrapping at CLI boundary;
# ASCII-only output for cp1252 Windows-stdout safety.
# ---------------------------------------------------------------------------


@main.group("diagnose")
def diagnose_group() -> None:
    """Diagnostic CLIs: aplus sensitivity sweep + metrics-wiring audit."""


def _validate_diagnose_db_path(db_path: Path) -> None:
    """Pre-validate the ``--db`` argument for diagnose subcommands.

    Codex R1 m#2 — raw ``sqlite3.connect(path)`` would CREATE an empty
    SQLite file at a typoed path before any query runs (sqlite3 default
    behavior); the operator gets an ugly ``OperationalError`` traceback
    on first SELECT + a stray empty DB file lingers on disk. Pre-
    validate existence + raise a friendly ``click.ClickException``
    BEFORE opening the connection.
    """
    if not db_path.exists():
        raise click.ClickException(
            f"DB not found: {db_path}. Run 'swing db-migrate' to "
            f"initialize, or check the --db path."
        )


def _ensure_research_importable() -> None:
    """Prepend the source-tree root to sys.path so deferred `research.harness.*` imports resolve
    from the `swing` entry point (research/ is not an installed package). Idempotent; verifies
    the located root actually contains research/harness before inserting (R2-#2), so it is a safe
    no-op when the source tree is absent rather than silently shadowing site-packages."""
    import sys
    from pathlib import Path
    here = Path(__file__).resolve()
    for root in here.parents:
        if (root / "research" / "harness").is_dir():
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            return
    # No source tree on disk (true non-editable install): nothing to add; the deferred import
    # will raise its normal ModuleNotFoundError, which is the honest outcome.


@diagnose_group.command("aplus-sensitivity")
@click.option(
    "--db", "db_path", required=True, type=click.Path(path_type=Path),
)
@click.option(
    "--eval-runs", type=click.IntRange(1, 100), default=20, show_default=True,
)
@click.option(
    "--output-dir", type=click.Path(path_type=Path),
    default=Path("exports/diagnostics"), show_default=True,
)
def diagnose_aplus_sensitivity(
    db_path: Path, eval_runs: int, output_dir: Path,
) -> None:
    """1D sensitivity sweep over A+ criteria thresholds.

    Reads persisted candidate_criteria from ``--db`` (last ``--eval-runs``
    runs); substitutes each variable across a sweep range; writes
    ``aplus-sensitivity-<ISO>.csv`` + ``.md`` to ``--output-dir``.
    """
    # Codex R1 m#2: pre-validate --db existence so a typo surfaces as a
    # friendly error before the harness opens any sqlite3 connection.
    from swing.trades.entry import ascii_safe
    _validate_diagnose_db_path(db_path)
    try:
        _ensure_research_importable()
        from research.harness.aplus_sensitivity.run import run_harness

        md_path, csv_path = run_harness(
            db_path=db_path, eval_runs=eval_runs, output_dir=output_dir,
        )
    except ValueError as exc:
        # Wrap service-layer ValueErrors at the CLI boundary per cumulative
        # gotcha (Phase 13 T-A.1.5b Codex R4 M#1).
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except sqlite3.OperationalError as exc:
        # Codex R1 m#2: wrap raw OperationalError so the operator sees a
        # friendly message instead of a traceback.
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}"
        ) from exc
    click.echo(f"Markdown: {md_path}")
    click.echo(f"CSV:      {csv_path}")


@diagnose_group.command("aplus-sensitivity-v2")
@click.option(
    "--db", "db_path", required=True, type=click.Path(path_type=Path),
)
@click.option(
    "--eval-runs", type=click.IntRange(1, 100), default=20, show_default=True,
)
@click.option(
    "--output-dir", type=click.Path(path_type=Path),
    default=Path("exports/diagnostics"), show_default=True,
)
@click.option(
    "--variables-filter", "variables_filter", type=str, default=None,
    help="Comma-separated variable-name filter for incremental runs / debugging.",
)
@click.option(
    "--min-universe-size", "min_universe_size", type=int, default=100,
    show_default=True,
    help="Minimum valid RS universe size after cleanup; fail-fast below.",
)
@click.option(
    "--max-runtime-seconds", "max_runtime_seconds", type=float, default=None,
    help="Optional runtime cap; emits partial-result with PARTIAL RUN header.",
)
def diagnose_aplus_sensitivity_v2(
    db_path: Path,
    eval_runs: int,
    output_dir: Path,
    variables_filter: str | None,
    min_universe_size: int,
    max_runtime_seconds: float | None,
) -> None:
    """V2 OHLCV criterion-evaluator sensitivity sweep.

    Lifts the V1 LIMITATION (15 threshold variables inert in V1) by
    substituting cfg values one-at-a-time + invoking production
    evaluate_one(ctx) end-to-end against historical OHLCV. See
    research/method-records/aplus-criteria-calibration.md (v0.2.0+).
    """
    # Codex R1 m#2 precedent: pre-validate --db existence so a typo surfaces
    # as a friendly error before the harness opens any sqlite3 connection.
    from swing.trades.entry import ascii_safe
    _validate_diagnose_db_path(db_path)
    _ensure_research_importable()
    from research.harness.aplus_v2_ohlcv_evaluator.run import run_harness

    filter_tuple: tuple[str, ...] | None = None
    if variables_filter:
        filter_tuple = tuple(
            s.strip() for s in variables_filter.split(",") if s.strip()
        )

    try:
        md_path, csv_path = run_harness(
            db_path=db_path,
            eval_runs=eval_runs,
            output_dir=output_dir,
            variables_filter=filter_tuple,
            min_universe_size=min_universe_size,
            max_runtime_seconds=max_runtime_seconds,
        )
    except ValueError as exc:
        # Wrap service-layer ValueErrors at the CLI boundary per cumulative
        # gotcha (Phase 13 T-A.1.5b Codex R4 M#1).
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except sqlite3.OperationalError as exc:
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}"
        ) from exc
    click.echo(f"Markdown: {md_path}")
    click.echo(f"CSV:      {csv_path}")


@diagnose_group.command("minervini-recall")
@click.option("--exemplars-csv", "exemplars_csv", type=click.Path(path_type=Path),
              default=Path("research/data/minervini-exemplars.csv"), show_default=True)
@click.option("--tiingo-dir", "tiingo_dir", type=click.Path(path_type=Path),
              default=Path("research/data/tiingo"), show_default=True)
@click.option("--output-dir", "output_dir", type=click.Path(path_type=Path),
              default=Path("exports/research"), show_default=True)
@click.option("--window-back", type=int, default=60, show_default=True)
@click.option("--window-fwd", type=int, default=5, show_default=True)
@click.option("--control-k", type=int, default=5, show_default=True)
@click.option("--bootstrap-b", type=int, default=2000, show_default=True)
@click.option("--h2-all-windows", is_flag=True, default=False,
              help="Off by default. Writes a separate non-production diagnostic CSV.")
@click.option("--only", type=str, default=None, help="Comma-separated exemplar_id filter.")
def diagnose_minervini_recall(exemplars_csv, tiingo_dir, output_dir, window_back, window_fwd,
                              control_k, bootstrap_b, h2_all_windows, only):
    """Minervini correct-entry exemplar-recall harness (H1 screen + H2 detector recall).

    No --db: H1 is pure, equity is the $7500 floor surrogate, stage is synthetic."""
    from swing.trades.entry import ascii_safe
    _ensure_research_importable()
    from research.harness.minervini_exemplar_recall.run import run_harness  # deferred import

    only_tuple = tuple(s.strip() for s in only.split(",") if s.strip()) if only else None
    try:
        results, per_session, summary, manifest = run_harness(
            exemplars_csv=exemplars_csv, tiingo_dir=tiingo_dir, output_dir=output_dir,
            window_back=window_back, window_fwd=window_fwd, control_k=control_k,
            bootstrap_b=bootstrap_b, h2_all_windows=h2_all_windows, only=only_tuple,
        )
    except ValueError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    click.echo(f"results.csv:     {results}")
    click.echo(f"summary.md:      {summary}")
    click.echo(f"manifest.json:   {manifest}")


@diagnose_group.command("primary-base-recall")
@click.option("--exemplars-csv", "exemplars_csv", type=click.Path(path_type=Path),
              default=Path("research/data/minervini-exemplars.csv"), show_default=True)
@click.option("--tiingo-dir", "tiingo_dir", type=click.Path(path_type=Path),
              default=Path("research/data/tiingo"), show_default=True)
@click.option("--output-dir", "output_dir", type=click.Path(path_type=Path),
              default=Path("exports/research"), show_default=True)
@click.option("--window-back", type=int, default=60, show_default=True)
@click.option("--window-fwd", type=int, default=5, show_default=True)
@click.option("--control-k", type=int, default=5, show_default=True)
@click.option("--bootstrap-b", type=int, default=2000, show_default=True)
@click.option("--only", type=str, default=None, help="Comma-separated exemplar_id filter.")
def diagnose_primary_base_recall(exemplars_csv, tiingo_dir, output_dir, window_back, window_fwd,
                                 control_k, bootstrap_b, only):
    """Minervini Ch.11 primary-base (young-name) screen recall/precision harness.

    No DB flag: the screen is pure on bars (no equity, no stage)."""
    from swing.trades.entry import ascii_safe
    _ensure_research_importable()
    from research.harness.minervini_primary_base_recall.run import run_harness  # deferred import

    only_tuple = tuple(s.strip() for s in only.split(",") if s.strip()) if only else None
    try:
        results, per_session, summary, manifest = run_harness(
            exemplars_csv=exemplars_csv, tiingo_dir=tiingo_dir, output_dir=output_dir,
            window_back=window_back, window_fwd=window_fwd, control_k=control_k,
            bootstrap_b=bootstrap_b, only=only_tuple,
        )
    except ValueError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    click.echo(f"results.csv:     {results}")
    click.echo(f"per_session.csv: {per_session}")
    click.echo(f"summary.md:      {summary}")
    click.echo(f"manifest.json:   {manifest}")


@diagnose_group.command("pattern-cohort-detect")
@click.option(
    "--cohort-csv", "cohort_csv", type=click.Path(path_type=Path), default=None,
    help="Path to cohort CSV (Mode (b)); mutually exclusive with --cohort-inline.",
)
@click.option(
    "--cohort-inline", "cohort_inline", type=str, default=None,
    help="Inline 'TICKER:YYYY-MM-DD,...' spec (Mode (a)); mutually exclusive with --cohort-csv.",
)
@click.option(
    "--db", "db_path", required=True, type=click.Path(path_type=Path),
)
@click.option(
    "--output-dir", type=click.Path(path_type=Path),
    default=Path("exports/research"), show_default=True,
)
@click.option(
    "--window-mode", type=click.Choice(("last-only", "per-window")),
    default="per-window", show_default=True,
)
@click.option(
    "--template-match", "template_match_mode",
    type=click.Choice(("on", "off")), default="on", show_default=True,
)
@click.option(
    "--pattern-class-filter", "pattern_class_filter", type=str, default=None,
    help="Comma-separated pattern_class filter (subset of {vcp, flat_base, "
         "cup_with_handle, high_tight_flag, double_bottom_w}).",
)
def diagnose_pattern_cohort_detect(
    cohort_csv: Path | None,
    cohort_inline: str | None,
    db_path: Path,
    output_dir: Path,
    window_mode: str,
    template_match_mode: str,
    pattern_class_filter: str | None,
) -> None:
    """Pattern cohort detector evaluator harness (research-branch only).

    Invokes the 5 Phase 13 chart-shape detectors against an operator-supplied
    cohort of (ticker, asof_date) tuples + emits per-(entry, pattern_class,
    window) verdicts CSV + analyst-readable markdown summary + manifest JSON.
    Designed to answer gotcha #27's silent-skip research question for
    loosened-A+ cohorts. See research/method-records/pattern-cohort-detection.md.
    """
    from swing.trades.entry import ascii_safe
    _validate_diagnose_db_path(db_path)
    _ensure_research_importable()
    from research.harness.pattern_cohort_evaluator.exceptions import (
        BothCohortModesSuppliedError,
        NeitherCohortModeSuppliedError,
    )
    from research.harness.pattern_cohort_evaluator.run import run_harness

    filter_tuple: tuple[str, ...] | None = None
    if pattern_class_filter:
        filter_tuple = tuple(
            s.strip() for s in pattern_class_filter.split(",") if s.strip()
        )

    try:
        results_csv, summary_md, manifest_json = run_harness(
            cohort_csv=cohort_csv,
            cohort_inline=cohort_inline,
            db_path=db_path,
            output_dir=output_dir,
            window_mode=window_mode,
            template_match_mode=template_match_mode,
            cli_pattern_class_filter=filter_tuple,
        )
    except (
        ValueError,
        BothCohortModesSuppliedError,
        NeitherCohortModeSuppliedError,
    ) as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except sqlite3.OperationalError as exc:
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}",
        ) from exc
    click.echo(f"Results CSV: {results_csv}")
    click.echo(f"Summary MD:  {summary_md}")
    click.echo(f"Manifest:    {manifest_json}")


@diagnose_group.command("shadow-expectancy")
@click.option("--db", "db_path", required=True, type=click.Path(path_type=Path))
@click.option("--output-dir", "output_dir", type=click.Path(path_type=Path),
              default=Path("exports/research"), show_default=True)
@click.option("--source", type=str, default="pipeline", show_default=True,
              help="temporal-log detection source filter")
@click.option("--partial-session-n", type=int, default=3, show_default=True)
@click.option("--breakeven-r", type=float, default=1.0, show_default=True)
@click.option("--horizon-sessions", type=int, default=126, show_default=True)
@click.option("--only", type=str, default=None, help="Comma-separated ticker filter.")
def diagnose_shadow_expectancy(db_path, output_dir, source, partial_session_n,
                               breakeven_r, horizon_sessions, only):
    """Mechanical shadow-expectancy engine over the frozen v22 temporal log.

    Read-only: forward-walks every emitted signal through one fixed ruleset to a
    realized R-multiple, accumulating per-hypothesis expectancy evidence. Writes a
    per-run artifact (funnel + four-scenario scorecard + ledger + manifest). NOT an
    operator trading surface; never co-mingled with live hand-traded counts."""
    from swing.trades.entry import ascii_safe
    _validate_diagnose_db_path(db_path)
    _ensure_research_importable()
    from research.harness.shadow_expectancy.run import run_harness  # deferred import

    only_tuple = tuple(s.strip() for s in only.split(",") if s.strip()) if only else None
    try:
        results, per_session, summary, manifest = run_harness(
            db_path=db_path, output_dir=output_dir, source=source,
            partial_session_n=partial_session_n, breakeven_r=breakeven_r,
            horizon_sessions=horizon_sessions, only=only_tuple)
    except ValueError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except sqlite3.OperationalError as exc:
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}") from exc
    click.echo(f"results.csv:     {results}")
    click.echo(f"per_session.csv: {per_session}")
    click.echo(f"summary.md:      {summary}")
    click.echo(f"manifest.json:   {manifest}")


@diagnose_group.command("double-bottom-w-backtest")
@click.option(
    "--results-csv", "results_csv", type=click.Path(path_type=Path), default=None,
    help="Path to pattern_cohort_evaluator results.csv (stream-parsed + deduped).",
)
@click.option(
    "--cohort-fixture", "cohort_fixture", type=click.Path(path_type=Path), default=None,
    help="Path to pre-extracted cohort.json (skips results.csv parsing).",
)
@click.option(
    "--cache-dir", "cache_dir", required=True, type=click.Path(path_type=Path),
    help="OHLCV Shape A cache directory (typically ~/swing-data/prices-cache).",
)
@click.option(
    "--output-dir", "output_dir", type=click.Path(path_type=Path),
    default=Path("exports/research"), show_default=True,
)
@click.option(
    "--composite-threshold", "composite_threshold", type=float, default=0.7,
    show_default=True,
)
@click.option(
    "--recency-max-calendar-days", "recency_max_calendar_days", type=int, default=60,
    show_default=True,
)
@click.option(
    "--no-recency-filter", "no_recency_filter", is_flag=True, default=False,
    help="Skip recency filter; backtest ALL unique W primary verdicts.",
)
@click.option(
    "--source-artifact-dir", "source_artifact_dir", type=click.Path(path_type=Path),
    default=None,
    help="Upstream pattern_cohort_evaluator run dir for manifest provenance.",
)
def diagnose_double_bottom_w_backtest(
    results_csv: Path | None,
    cohort_fixture: Path | None,
    cache_dir: Path,
    output_dir: Path,
    composite_threshold: float,
    recency_max_calendar_days: int,
    no_recency_filter: bool,
    source_artifact_dir: Path | None,
) -> None:
    """D1 double_bottom_w walk-forward backtest (research-branch only).

    Filters pattern_cohort_evaluator verdicts to double_bottom_w +
    composite>=threshold; deduplicates by (ticker, trough_1_date); restricts
    to RECENT W's (trough_2 within N calendar days of asof); walks forward
    from each pattern's data_asof_date applying 3 exit rulesets
    (Minervini trail-MA / fixed R-multiple / close-below-50d). Tests the
    Turn F study writeup R1 reframing hypothesis. See
    docs/pattern-cohort-double-bottom-w-backtest-dispatch-brief.md.
    """
    if (results_csv is None) == (cohort_fixture is None):
        raise click.ClickException(
            "Exactly one of --results-csv or --cohort-fixture must be supplied"
        )
    _ensure_research_importable()
    from research.harness.double_bottom_w_backtest.run import main as backtest_main

    argv: list[str] = []
    if results_csv is not None:
        argv += ["--results-csv", str(results_csv)]
    else:
        argv += ["--cohort-fixture", str(cohort_fixture)]
    argv += [
        "--cache-dir", str(cache_dir),
        "--output-dir", str(output_dir),
        "--composite-threshold", str(composite_threshold),
        "--recency-max-calendar-days", str(recency_max_calendar_days),
    ]
    if no_recency_filter:
        argv += ["--no-recency-filter"]
    if source_artifact_dir is not None:
        argv += ["--source-artifact-dir", str(source_artifact_dir)]
    exit_code = backtest_main(argv)
    if exit_code != 0:
        raise click.ClickException(f"Backtest harness exit code {exit_code}")


@diagnose_group.command("w-bottom-ruleset-comparison")
@click.option(
    "--results-csv", "results_csv", type=click.Path(path_type=Path), default=None,
    help="Path to pattern_cohort_evaluator results.csv (stream-parsed + deduped).",
)
@click.option(
    "--cohort-fixture", "cohort_fixture", type=click.Path(path_type=Path), default=None,
    help="Path to pre-extracted cohort.json (skips results.csv parsing).",
)
@click.option(
    "--cache-dir", "cache_dir", required=True, type=click.Path(path_type=Path),
    help="OHLCV Shape A cache directory (typically ~/swing-data/prices-cache).",
)
@click.option(
    "--output-dir", "output_dir", type=click.Path(path_type=Path),
    default=Path("exports/research"), show_default=True,
)
@click.option(
    "--composite-threshold", "composite_threshold", type=float, default=0.7,
    show_default=True,
)
@click.option(
    "--recency-max-calendar-days", "recency_max_calendar_days", type=int, default=60,
    show_default=True,
)
@click.option(
    "--no-recency-filter", "no_recency_filter", is_flag=True, default=False,
    help="Skip recency filter; backtest ALL unique W primary verdicts.",
)
@click.option(
    "--source-artifact-dir", "source_artifact_dir", type=click.Path(path_type=Path),
    default=None,
    help="Upstream pattern_cohort_evaluator run dir for manifest provenance.",
)
def diagnose_w_bottom_ruleset_comparison(
    results_csv: Path | None,
    cohort_fixture: Path | None,
    cache_dir: Path,
    output_dir: Path,
    composite_threshold: float,
    recency_max_calendar_days: int,
    no_recency_filter: bool,
    source_artifact_dir: Path | None,
) -> None:
    """D2 W-bottom ruleset comparison backtest (research-branch only).

    Extends D1 with 3 NEW literature-canonical rulesets (Minervini Stage-2 /
    O'Neil cup-with-handle + Bulkowski measured-move / Qullamaggie momentum-
    burst) tested against an S&P-500-wide W cohort (N=50-200 patterns).
    Six rulesets in total (A/B/C reused from D1; D/E/F NEW). See
    docs/pattern-cohort-w-bottom-ruleset-comparison-dispatch-brief.md.
    """
    if (results_csv is None) == (cohort_fixture is None):
        raise click.ClickException(
            "Exactly one of --results-csv or --cohort-fixture must be supplied"
        )
    _ensure_research_importable()
    from research.harness.w_bottom_ruleset_comparison.run import main as backtest_main

    argv: list[str] = []
    if results_csv is not None:
        argv += ["--results-csv", str(results_csv)]
    else:
        argv += ["--cohort-fixture", str(cohort_fixture)]
    argv += [
        "--cache-dir", str(cache_dir),
        "--output-dir", str(output_dir),
        "--composite-threshold", str(composite_threshold),
        "--recency-max-calendar-days", str(recency_max_calendar_days),
    ]
    if no_recency_filter:
        argv += ["--no-recency-filter"]
    if source_artifact_dir is not None:
        argv += ["--source-artifact-dir", str(source_artifact_dir)]
    exit_code = backtest_main(argv)
    if exit_code != 0:
        raise click.ClickException(f"Backtest harness exit code {exit_code}")


@diagnose_group.command("metrics-wiring")
@click.option(
    "--db", "db_path", required=True, type=click.Path(path_type=Path),
)
@click.option(
    "--output", "output_path", required=True, type=click.Path(path_type=Path),
)
def diagnose_metrics_wiring(db_path: Path, output_path: Path) -> None:
    """Enumerate metric surfaces + audit match strategy / state filter /
    join keys / operator-DB count / disposition. Writes markdown table.
    """
    import sqlite3 as _sqlite3

    from swing.diagnostics.metrics_wiring_audit import (
        write_metrics_wiring_audit_markdown,
    )
    from swing.trades.entry import ascii_safe

    # Codex R1 m#2: pre-validate --db existence so a typo surfaces as a
    # friendly error before sqlite3.connect auto-creates an empty file.
    _validate_diagnose_db_path(db_path)
    try:
        conn = open_connection(str(db_path))
        try:
            write_metrics_wiring_audit_markdown(conn, output_path)
        finally:
            conn.close()
    except ValueError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except _sqlite3.OperationalError as exc:
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}"
        ) from exc
    click.echo(f"Audit:    {output_path}")


@diagnose_group.command("prune-chart-cache")
@click.option(
    "--db", "db_path", required=True, type=click.Path(path_type=Path),
)
@click.option(
    "--older-than", "older_than_days", required=True,
    type=click.IntRange(0, 36500),
    help="Delete chart_renders rows whose rendered_at is older than N days.",
)
def diagnose_prune_chart_cache(db_path: Path, older_than_days: int) -> None:
    """Phase 13 T-T4.SB.3 (Item 5; OQ-5.1 R4 LOCK) — manual prune of the
    chart_renders cache.

    Deletes ``chart_renders`` rows whose ``rendered_at`` is older than
    ``--older-than`` calendar days (UTC). Operator-invoked under monitored
    growth. V2 candidate banked for automated time-based eviction.
    """
    import sqlite3 as _sqlite3

    from swing.diagnostics.prune_chart_cache import (
        prune_chart_renders_older_than,
    )
    from swing.trades.entry import ascii_safe

    # Codex R1 m#2: pre-validate --db existence so a typo surfaces as a
    # friendly error before sqlite3.connect auto-creates an empty file.
    _validate_diagnose_db_path(db_path)
    try:
        conn = open_connection(str(db_path))
        try:
            with conn:
                deleted = prune_chart_renders_older_than(
                    conn, older_than_days=older_than_days,
                )
        finally:
            conn.close()
    except ValueError as exc:
        # Wrap service-layer ValueErrors at the CLI boundary per cumulative
        # gotcha (Phase 13 T-A.1.5b Codex R4 M#1).
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except _sqlite3.OperationalError as exc:
        # Codex R1 m#2: wrap raw OperationalError so the operator sees a
        # friendly message instead of a traceback (e.g., DB missing
        # chart_renders table on a legacy schema).
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}"
        ) from exc
    click.echo(f"Deleted {deleted} chart_renders rows older than "
               f"{older_than_days} days.")


@diagnose_group.command("backfill-trades-sector-industry")
@click.option(
    "--db", "db_path", required=True, type=click.Path(path_type=Path),
)
@click.option(
    "--apply", is_flag=True, default=False,
    help="Commit UPDATEs (atomic). Default: dry-run only.",
)
@click.option(
    "--output-dir", type=click.Path(path_type=Path),
    default=Path("exports/diagnostics"), show_default=True,
    help="Directory for the restore-SQL artifact + dry-run table.",
)
@click.option(
    "--allowlist", type=str, default="",
    help="Comma-separated tickers to opt-in (overrides default open-set).",
)
@click.option(
    "--include-closed", is_flag=True, default=False,
    help=(
        "Widen to all trade states (default: entered/managing/partial_exited)."
    ),
)
def diagnose_backfill_trades_sector_industry(
    db_path: Path, apply: bool, output_dir: Path, allowlist: str,
    include_closed: bool,
) -> None:
    """One-time backfill of trades.sector + trades.industry for V2.G3.

    Strict all-or-nothing semantic: only rows with BOTH sector and
    industry TRIM-empty get UPDATEd, AND only when the candidates-table
    helper returns BOTH non-empty replacements. Partial-empty rows are
    enumerated separately as SKIP_PARTIAL_EMPTY (V1 STRICT per spec
    section 4.3 R2.M3 LOCK; V2 candidate banked for per-column lookup).

    Dry-run (default) prints the affected count + emits a restore-SQL
    artifact at <output-dir>/backfill-trades-sector-industry-restore-<ISO>.sql
    so the apply step is reversible.

    Apply path commits the UPDATEs under ``with conn:`` atomically and
    re-emits the restore-SQL artifact BEFORE issuing UPDATEs (defense-
    in-depth against crash post-UPDATE; per spec section 4.3 R1.M3 LOCK).
    """
    from swing.trades.entry import ascii_safe
    _validate_diagnose_db_path(db_path)
    try:
        from swing.diagnostics.backfill_trades_sector_industry import (
            run_backfill,
        )
        summary = run_backfill(
            db_path=db_path,
            apply=apply,
            output_dir=output_dir,
            allowlist=_parse_allowlist(allowlist),
            include_closed=include_closed,
        )
    except ValueError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc
    except sqlite3.OperationalError as exc:
        raise click.ClickException(
            f"Database error reading {db_path}: {ascii_safe(str(exc))}"
        ) from exc
    except OSError as exc:
        # C-3: an artifact-write failure (restore-SQL emit / output-dir mkdir)
        # surfaces as a clean ClickException, not a raw traceback. Wrapped at
        # the CLI boundary (preserve the service/CLI boundary discipline).
        raise click.ClickException(
            f"failed to write backfill restore artifact: {ascii_safe(str(exc))}"
        ) from exc
    for line in summary.report_lines:
        click.echo(line)
    click.echo(f"Restore-SQL artifact: {summary.restore_sql_path}")


def _parse_allowlist(raw: str) -> tuple[str, ...] | None:
    """Parse the --allowlist comma-separated option into a ticker tuple."""
    if not raw.strip():
        return None
    return tuple(t.strip().upper() for t in raw.split(",") if t.strip())


@main.group("logs")
def logs_group() -> None:
    """Operator log maintenance (one-time, gated)."""


def _refuse_if_pipeline_running(cfg) -> None:
    """Refuse while a pipeline run is active; FAIL-CLOSED if the DB cannot be
    opened/queried (R4-minor-1). Mirrors the existing CLI concurrency-exclusion
    discipline (SchwabPipelineActiveError / FinvizPipelineActiveError family)."""
    import sqlite3

    from swing.trades.entry import ascii_safe
    db_path = cfg.paths.db_path
    if not db_path.exists() or db_path.is_dir():
        raise click.ClickException(
            f"Cannot open the DB at {db_path} to check pipeline state; refusing."
        )
    try:
        # Route through the sanctioned opener (uniform busy_timeout; live-open
        # guard test). mode=ro never creates a DB, preserving fail-closed.
        conn = open_connection(
            f"file:{db_path}?mode=ro", uri=True,
            busy_timeout_ms=cfg.web.db_busy_timeout_ms,
        )
        try:
            row = conn.execute(
                "SELECT 1 FROM pipeline_runs WHERE state = 'running' LIMIT 1"
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise click.ClickException(
            f"Cannot query pipeline state ({ascii_safe(str(exc))}); refusing."
        ) from exc
    if row:
        raise click.ClickException(
            "A pipeline run is active (state='running'); refusing. "
            "Try again after it finishes."
        )


@logs_group.command("cleanup")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt (scripted use).")
@click.option(
    "--include-current", is_flag=True,
    help="Also reclaim oversized CURRENT/rotated managed files (app-stopped scope).",
)
@click.option(
    "--web-stopped", is_flag=True,
    help="Attest the web server is stopped (REQUIRED with --include-current).",
)
@click.pass_context
def logs_cleanup_cmd(ctx, yes, include_current, web_stopped) -> None:
    """Compress legacy dated log files content-preservingly (one-time, gated).

    Default scope: legacy dated artifacts ({surface}.log.<DATE>) only. With
    --include-current (+ --web-stopped) it also reclaims oversized current/rotated
    managed files. Verified gzip; verify-before-unlink; never auto-runs.
    """
    from swing.logs_maintenance import (
        LogsCleanupLockHeldError,
        acquire_single_instance_lock,
        compress_log_file,
        select_legacy_dated_logs,
        select_oversized_current_logs,
    )
    from swing.trades.entry import ascii_safe

    cfg = ctx.obj["config"]
    logs_dir = cfg.paths.logs_dir
    if not logs_dir.exists():
        click.echo("No logs directory; nothing to do.")
        return

    _refuse_if_pipeline_running(cfg)

    try:
        lock = acquire_single_instance_lock(logs_dir)
    except LogsCleanupLockHeldError as exc:
        raise click.ClickException(ascii_safe(str(exc))) from exc

    try:
        candidates = select_legacy_dated_logs(logs_dir)
        if include_current:
            if not web_stopped:
                raise click.ClickException(
                    "--include-current requires --web-stopped "
                    "(attest the web server is stopped)."
                )
            candidates = candidates + select_oversized_current_logs(logs_dir)

        if not candidates:
            click.echo("No legacy log files to compress.")
            return

        total = sum(p.stat().st_size for p in candidates)
        click.echo("Files to compress (content-preserving gzip):")
        for p in candidates:
            click.echo(f"  {p.name} ({p.stat().st_size} bytes)")
        click.echo(f"Total to reclaim: {total} bytes")

        if not yes:
            click.confirm("Proceed?", abort=True)

        for p in candidates:
            target = compress_log_file(p, logs_dir)
            click.echo(f"Compressed {p.name} -> {target.name}")
        click.echo("Done.")
    finally:
        lock.release()


if __name__ == "__main__":  # pragma: no cover
    main()
