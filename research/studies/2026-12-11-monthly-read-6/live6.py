"""Read #6, live-record half. Read-only (mode=ro)."""
import os
import sqlite3

DB = os.path.expanduser("~/swing-data/swing.db").replace(os.sep, "/")
c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)

print("OPEN TRADES, marked at the newest candidates close:")
for t in c.execute(
    "select id, ticker, entry_price, current_avg_cost, initial_stop, current_stop, current_size from trades where current_size > 0"
).fetchall():
    k = c.execute(
        "select c.close, e.data_asof_date, c.bucket from candidates c join evaluation_runs e on e.id=c.evaluation_run_id"
        " where c.ticker=? order by e.id desc limit 1",
        (t[1],),
    ).fetchone()
    cost = t[3] or t[2]
    r1 = cost - t[4]
    print(
        "  ", t, "| close", k, "| 1R", round(r1, 2), "| R", round((k[0] - cost) / r1, 2),
        "| $", round((k[0] - cost) * t[6], 2), "| +1R", round(cost + r1, 2), "+2R", round(cost + 2 * r1, 2),
    )
    dm_cols = [x[1] for x in c.execute("pragma table_info(daily_management_records)")]
    want = [x for x in ("record_date", "session_date", "maturity_stage", "open_MFE_R_to_date", "trail_MA_eligibility_flag") if x in dm_cols]
    if want:
        order = "record_date" if "record_date" in dm_cols else ("session_date" if "session_date" in dm_cols else "rowid")
        print("      mgmt:", c.execute("select %s from daily_management_records where trade_id=? order by %s desc limit 1" % (",".join(want), order), (t[0],)).fetchone())

print("stop_adjust events on open trades:", c.execute("select name from sqlite_master where name='trade_events'").fetchall())
te = [x[1] for x in c.execute("pragma table_info(trade_events)")]
print(" trade_events cols:", te)
if te:
    print(" events trade>=29:", c.execute("select * from trade_events where trade_id>=29 order by 1").fetchall())

print("UNRESOLVED discrepancies by type:", c.execute("select discrepancy_type, count(*), min(created_at), max(created_at) from reconciliation_discrepancies where resolution is null group by 1").fetchall())
print(" last equity_delta rows:", c.execute("select discrepancy_id, run_id, delta_text, resolution, created_at from reconciliation_discrepancies where discrepancy_type like '%equity%' order by 1 desc limit 4").fetchall())

print("RISK non-pass rows by bucket, evals 199..:", end=" ")
cc = [x[1] for x in c.execute("pragma table_info(candidate_criteria)")]
print(cc)
