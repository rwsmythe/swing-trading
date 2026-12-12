"""The arms read (arc 1): extra cuts over one committed arms artifact. Read-only.

Run from the repo root:
    python research/studies/2026-12-12-shadow-arms-read/arms_read.py

Inputs: artifacts/<ts>/arms_results.csv and arms_paired.csv beside this file, and the live DB
(mode=ro) for the ETF set only. Depth is the artifact's own `forward_sessions` (forward BARS in the
log after the entry bar), never a calendar age.
"""
import collections
import csv
import math
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "artifacts", "20261212T133337Z")
BW = "Broad-watch baseline"
H2 = "Near-A+ defensible: extension test"
AP = "A+ baseline"


def stats(v):
    v = list(v)
    n = len(v)
    if n == 0:
        return "n=0"
    mu = sum(v) / n
    if n == 1:
        return f"n=1 mean={mu:+.4f}"
    sd = (sum((x - mu) ** 2 for x in v) / (n - 1)) ** 0.5
    h = 1.96 * sd / math.sqrt(n)
    return f"n={n} mean={mu:+.4f} [{mu - h:+.3f},{mu + h:+.3f}]"


rows = list(csv.DictReader(open(os.path.join(ART, "arms_results.csv"), encoding="ascii")))
for r in rows:
    r["run"] = int(r["run_id"])
    r["fwd"] = int(r["forward_sessions"])
    r["mtm"] = float(r["mtm_r"])
    r["closed"] = r["open_at_horizon"] == "False"
    r["rps"] = float(r["risk_per_share"])
    r["entry"] = float(r["stop"]) + r["rps"]
    r["pct"] = 100.0 * r["mtm"] * r["rps"] / r["entry"]      # mtm result as % of the entry fill
    r["hold"] = int(r["holding_sessions"])
by = {(r["arm"], r["run"], r["ticker"], r["hypothesis"]): r for r in rows}
print("ROWS", len(rows), collections.Counter((r["arm"], r["hypothesis"]) for r in rows))

ERAS = (("pre-D84 (run<200)", lambda r: r["run"] < 200),
        ("D84 pre-widen (200-202)", lambda r: 200 <= r["run"] <= 202),
        ("stage 1 (203-212)", lambda r: 203 <= r["run"] <= 212),
        ("stage 2 (>=213)", lambda r: r["run"] >= 213))

print("\n== 1. ERA x ARM, broad-watch (rows, max fwd, then >=30 and >=60: closed_only | mtm | open share)")
for name, f in ERAS:
    for arm in "ABC":
        g = [r for r in rows if r["arm"] == arm and r["hypothesis"] == BW and f(r)]
        if not g:
            print(" ", name, arm, "none")
            continue
        line = f"  {name} {arm} rows={len(g)} names={len({r['ticker'] for r in g})} maxfwd={max(r['fwd'] for r in g)}"
        for lo in (30, 60):
            s = [r for r in g if r["fwd"] >= lo]
            if s:
                op = sum(not r["closed"] for r in s) / len(s)
                line += f"\n      >={lo}: closed {stats(r['mtm'] for r in s if r['closed'])} | mtm {stats(r['mtm'] for r in s)} | open {op:.3f}"
            else:
                line += f"\n      >={lo}: none"
        print(line)

print("\n== 2. PAIRED in PRICE terms (% of the entry fill; same entry on every arm), broad-watch")
for left, right in (("B", "A"), ("C", "B"), ("C", "A")):
    for lo in (0, 30, 60):
        d_pct, d_r = [], []
        for (arm, run, t, h), lrow in by.items():
            if arm != left or h != BW or lrow["fwd"] < lo:
                continue
            rrow = by.get((right, run, t, h))
            if rrow is None:
                continue
            d_pct.append(lrow["pct"] - rrow["pct"])
            d_r.append(lrow["mtm"] - rrow["mtm"])
        print(f"  {left}-{right} fwd>={lo}: pct {stats(d_pct)} | R (each arm's own unit) {stats(d_r)}")
print("  level, % of entry, fwd>=60:", {arm: stats(r["pct"] for r in rows if r["arm"] == arm and r["hypothesis"] == BW and r["fwd"] >= 60) for arm in "ABC"})
print("  risk per share as % of entry, fwd>=60 (median):", {
    arm: round(sorted(100 * r["rps"] / r["entry"] for r in rows if r["arm"] == arm and r["hypothesis"] == BW and r["fwd"] >= 60)[
        len([1 for r in rows if r["arm"] == arm and r["hypothesis"] == BW and r["fwd"] >= 60]) // 2], 2) for arm in "ABC"})

print("\n== 3. ARM C, broad-watch, fwd>=60: what is open, and what it would take")
c60 = [r for r in rows if r["arm"] == "C" and r["hypothesis"] == BW and r["fwd"] >= 60]
op = [r for r in c60 if not r["closed"]]
print("  rows", len(c60), "open", len(op), "open mtm", stats(r["mtm"] for r in op),
      "log_state", dict(collections.Counter(r["log_state"] for r in op)))
print("  open rows mtm > 0:", sum(r["mtm"] > 0 for r in op), "| >= +1R:", sum(r["mtm"] >= 1 for r in op),
      "| >= +2R:", sum(r["mtm"] >= 2 for r in op), "| latched:", sum(bool(r["latched_2r_session"]) for r in op))
b60 = {(r["run"], r["ticker"]): r for r in rows if r["arm"] == "B" and r["hypothesis"] == BW and r["fwd"] >= 60}
tot_gap = sum(b60[(r["run"], r["ticker"])]["mtm"] - r["mtm"] for r in c60)
print(f"  C trails B by {tot_gap:.1f}R in total over {len(c60)} rows; the {len(op)} open rows would each have to ADD {tot_gap / len(op):+.2f}R to their marks to close it")
term = [r for r in op if r["log_state"] == "LOG_TERMINATED"]
print("  LOG_TERMINATED open rows (their mark is final):", stats(r["mtm"] for r in term), "| LOG_EXTENDING:", stats(r["mtm"] for r in op if r["log_state"] != "LOG_TERMINATED"))
# closed sub-sample, exit mix and R by exit
for arm in "BC":
    g = [r for r in rows if r["arm"] == arm and r["hypothesis"] == BW and r["fwd"] >= 60]
    print(f"  arm {arm} by exit (fwd>=60):", {k: stats(r["mtm"] for r in g if r["exit_reason"] == k) for k in sorted({r["exit_reason"] for r in g})})
lat = [r for r in rows if r["arm"] == "C" and r["hypothesis"] == BW and r["latched_2r_session"]]
print("  arm C rows that ever latched +2R (all depths):", len(lat), "of", sum(1 for r in rows if r["arm"] == "C" and r["hypothesis"] == BW),
      "|", stats(r["mtm"] for r in lat), "| exits", dict(collections.Counter(r["exit_reason"] for r in lat)))
lat60 = [r for r in lat if r["fwd"] >= 60]
print("    at fwd>=60:", len(lat60), "of", len(c60), stats(r["mtm"] for r in lat60))
print("  arm C closed rows, holding sessions by exit (median, max):", {
    k: (sorted(r["hold"] for r in c60 if r["exit_reason"] == k)[len([1 for r in c60 if r["exit_reason"] == k]) // 2],
        max(r["hold"] for r in c60 if r["exit_reason"] == k)) for k in sorted({r["exit_reason"] for r in c60 if r["closed"]})})
# where does C lose to B: bucket by B's exit
print("  C minus B (R) by ARM B's exit reason, fwd>=60:")
for k in sorted({r["exit_reason"] for r in b60.values()}):
    d = [r["mtm"] - b60[(r["run"], r["ticker"])]["mtm"] for r in c60 if b60[(r["run"], r["ticker"])]["exit_reason"] == k]
    print("     B exit", k, stats(d))

print("\n== 4. names and concentration, fwd>=60, broad-watch")
for arm in "ABC":
    g = [r for r in rows if r["arm"] == arm and r["hypothesis"] == BW and r["fwd"] >= 60]
    per = collections.defaultdict(list)
    for r in g:
        per[r["ticker"]].append(r["mtm"])
    nm = [sum(v) / len(v) for v in per.values()]
    print(f"  arm {arm}: rows {len(g)} names {len(per)} | per-NAME mean of means {stats(nm)}")
DB = os.path.expanduser("~/swing-data/swing.db").replace(os.sep, "/")
conn = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
etf = {r[0] for r in conn.execute("select distinct ticker from candidates where industry='Exchange Traded Fund'")}
for arm in "ABC":
    g = [r for r in rows if r["arm"] == arm and r["hypothesis"] == BW and r["fwd"] >= 60 and r["ticker"] not in etf]
    print(f"  arm {arm} non-ETF fwd>=60 mtm: {stats(r['mtm'] for r in g)}")

print("\n== 5. the H2 and A+ arms, every row (run, ticker, det date, fwd | A | B | C : mtm_r exit)")
for hyp in (H2, AP):
    print(" ", hyp)
    keys = sorted({(r["run"], r["ticker"], r["detection_date"], r["fwd"]) for r in rows if r["hypothesis"] == hyp})
    for run, t, d, fw in keys:
        cells = []
        for arm in "ABC":
            r = by.get((arm, run, t, hyp))
            cells.append(f"{arm} {r['mtm']:+.2f} {r['exit_reason']}{'' if r['closed'] else '(open)'} rps={r['rps']:.2f}" if r else f"{arm} --")
        print(f"    {run} {t} {d} fwd={fw} | " + " | ".join(cells))

print("\n== 6. live H2 trades and their shadow twins (any hypothesis arm), N = 7, sanity only")
for tid, t in ((14, "BULZ"), (21, "LQDA"), (22, "ORKA"), (26, "NRIX"), (29, "SG"), (30, "SN"), (31, "MGNI")):
    tr = conn.execute("select entry_date, entry_price, initial_stop, current_size from trades where id=?", (tid,)).fetchone()
    print(f"  trade {tid} {t} entry {tr[0]} @ {tr[1]} stop {tr[2]} size_now {tr[3]}")
    tw = sorted({(r["run"], r["detection_date"], r["hypothesis"], r["fwd"]) for r in rows if r["ticker"] == t})
    for run, d, h, fw in tw:
        cells = []
        for arm in "ABC":
            r = by.get((arm, run, t, h))
            cells.append(f"{arm} {r['mtm']:+.2f} {r['exit_reason']}{'' if r['closed'] else '(open)'} e={r['entry']:.2f} s={float(r['stop']):.2f}" if r else f"{arm} --")
        print(f"      run {run} det {d} {h[:12]} fwd={fw} | " + " | ".join(cells))

print("\n== 7. EXPLORATORY (not pre-stated): broad-watch split by the signal's own proximity_20ma result")
# the signal's candidate row = the (run's evaluation, ticker) row; the H2 premise is "extended above the 20MA"
prox = {}
for run, ev in conn.execute("select id, evaluation_run_id from pipeline_runs where evaluation_run_id is not null"):
    for t, res, val in conn.execute(
            "select c.ticker, cc.result, cc.value from candidates c join candidate_criteria cc on cc.candidate_id=c.id"
            " where c.evaluation_run_id=? and cc.criterion_name='proximity_20ma'", (ev,)):
        prox[(run, t)] = (res, val)
print("  proximity_20ma result on broad-watch arm-B rows:", collections.Counter(prox.get((r["run"], r["ticker"]), ("missing",))[0] for r in rows if r["arm"] == "B" and r["hypothesis"] == BW))
for lo in (30, 60):
    for res in ("pass", "fail"):
        keys = [(r["run"], r["ticker"]) for r in rows if r["arm"] == "B" and r["hypothesis"] == BW and r["fwd"] >= lo
                and prox.get((r["run"], r["ticker"]), ("missing",))[0] == res]
        lv = {arm: stats(by[(arm, k[0], k[1], BW)]["mtm"] for k in keys if (arm, k[0], k[1], BW) in by) for arm in "ABC"}
        d = [by[("C", k[0], k[1], BW)]["mtm"] - by[("B", k[0], k[1], BW)]["mtm"] for k in keys]
        print(f"  fwd>={lo} proximity_20ma={res}: names={len({k[1] for k in keys})} | C-B {stats(d)}\n      levels {lv}")
