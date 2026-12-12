"""Monthly read #6 (quarterly + T10). Read-only: live DB mode=ro + the newest shadow artifact.

Run from the repo root: python research/studies/2026-12-11-monthly-read-6/read6.py
"""
import collections
import csv
import glob
import json
import math
import os
import sqlite3

import exchange_calendars as xc

cal = xc.get_calendar("XNYS")
DB = os.path.expanduser("~/swing-data/swing.db").replace(os.sep, "/")
c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
ASOF = "2026-12-11"
SINCE = "2026-11-11"  # read #5's data date was 11-10
sess = [d.strftime("%Y-%m-%d") for d in cal.sessions_in_range("2026-06-01", ASOF)]
idx = {d: i for i, d in enumerate(sess)}


def age(d):
    return idx[ASOF] - idx[d] if d in idx else None


def stats(v):
    n = len(v)
    if n == 0:
        return "n=0"
    mu = sum(v) / n
    sd = (sum((x - mu) ** 2 for x in v) / (n - 1)) ** 0.5 if n > 1 else 0
    h = 1.96 * sd / math.sqrt(n) if n > 1 else float("nan")
    return f"n={n} mean={mu:+.4f} [{mu - h:+.3f},{mu + h:+.3f}] hw={h:.3f}"


def wilson(k, n, z=1.96):
    if n == 0:
        return 0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


print("SCHEMA", c.execute("select max(version) from schema_version").fetchone())

# 1 drumbeat
exp = [d for d in sess if SINCE <= d <= ASOF]
runs = {r[0] for r in c.execute("select distinct data_asof_date from evaluation_runs where data_asof_date>=?", (SINCE,))}
pr = c.execute(
    "select id,state,started_ts,data_asof_date from pipeline_runs where data_asof_date>=? order by id", (SINCE,)
).fetchall()
print("DRUMBEAT expected", len(exp), "covered", len(set(exp) & runs), "missing", sorted(set(exp) - runs))
print(" pipeline runs", len(pr), "ids", pr[0][0], "..", pr[-1][0], "not complete:", [(r[0], r[1]) for r in pr if r[1] != "complete"])
dup = collections.Counter(r[3] for r in pr)
print(" sessions with >1 run:", {k: v for k, v in dup.items() if v > 1})
arts = sorted(glob.glob("exports/research/shadow-expectancy-2026*"))
adates = collections.Counter()
for a in arts:
    ts = os.path.basename(a).split("-")[-1]
    if ts >= "20261112":
        adates[ts[:8]] += 1
print(" artifacts since 11-12Z:", sum(adates.values()), "distinct days", len(adates))
N = arts[-1]
print("NEWEST", N, "oldest kept", arts[0])
m = json.load(open(N + "/manifest.json"))
print("FUNNEL", m["funnel"]["detection_level"], m["funnel"].get("unattributed"))
for h, v in m["funnel"]["per_hypothesis"].items():
    print("  HYP", h, {k: v[k] for k in v if k != "excluded"}, "excluded", v.get("excluded"))

ser = []
for a in arts:
    try:
        mm = json.load(open(a + "/manifest.json"))
        ex = mm["funnel"]["per_hypothesis"].get("Broad-watch baseline", {}).get("excluded", {})
        ser.append(
            (
                os.path.basename(a)[-16:-8],
                mm["funnel"]["detection_level"]["unique_signals"],
                ex.get("invalid_ohlc"),
                ex.get("degenerate_risk"),
                ex.get("insufficient_forward_depth"),
                ex.get("missing_observations"),
            )
        )
    except Exception:
        pass
print("SERIES date,signals,invalid_ohlc,degenerate_risk,ifd,missing (every 3rd + last):")
for i, s in enumerate(ser[-24:]):
    if i % 3 == 0 or i == len(ser[-24:]) - 1:
        print("  ", s)

etf = {r[0] for r in c.execute("select distinct ticker from candidates where industry='Exchange Traded Fund'")}
print("ETF tickers", len(etf))
rows = list(csv.DictReader(open(N + "/results.csv")))
print("results rows", len(rows), collections.Counter(r["hypothesis"] for r in rows))
for r in rows:
    r["age"] = age(r["detection_date"])
    r["R"] = float(r["realistic_r"])
    r["closed"] = r["exit_reason"] not in ("", "horizon_mtm") and r["open_at_horizon"] == "False"
    r["run"] = int(r["run_id"])
bw = [r for r in rows if r["hypothesis"] == "Broad-watch baseline"]
print("BW triggered", len(bw), "names", len({r["ticker"] for r in bw}), "closed", sum(r["closed"] for r in bw), "closed names", len({r["ticker"] for r in bw if r["closed"]}))
print("COHORT TABLE")
bym = collections.defaultdict(list)
for r in bw:
    bym[r["detection_date"][:7]].append(r)
for mo in sorted(bym):
    g = bym[mo]
    cl = [r for r in g if r["closed"]]
    print(
        f"  {mo} minage={min(r['age'] for r in g)} trig={len(g)} closure={len(cl) / len(g):.1%} names={len({r['ticker'] for r in cl})}"
        f" | closed {stats([r['R'] for r in cl])} | nonETF {stats([r['R'] for r in cl if r['ticker'] not in etf])} | mtm {stats([r['R'] for r in g])}"
    )
mat = [r for r in bw if r["age"] >= 30]
mc = [r for r in mat if r["closed"]]
print("POOLED age>=30 closed:", stats([r["R"] for r in mc]), "names", len({r["ticker"] for r in mc}))
print("POOLED age>=30 mtm:", stats([r["R"] for r in mat]))
print("  nonETF closed:", stats([r["R"] for r in mc if r["ticker"] not in etf]), "| nonETF mtm:", stats([r["R"] for r in mat if r["ticker"] not in etf]))
w = sum(1 for r in mc if r["R"] > 0)
print("  win", w, len(mc), f"{w / len(mc):.1%} wilsonLB {wilson(w, len(mc)):.1%}")
print("  exit mix mature:", collections.Counter(r["exit_reason"] for r in mc))
print("BRACKETS closed-only:", [(a, stats([r["R"] for r in bw if r["closed"] and r["age"] >= a])) for a in (0, 30, 50, 70, 90, 110)])

ERAS = (
    ("pre-D84 (run<200)", lambda r: r["run"] < 200),
    ("D84 pre-widen (200-202)", lambda r: 200 <= r["run"] <= 202),
    ("stage 1 (203-212)", lambda r: 203 <= r["run"] <= 212),
    ("stage 2 (>=213)", lambda r: r["run"] >= 213),
)
print("ERA TABLE (broad-watch; all, then age>=30 only)")
for name, f in ERAS:
    g = [r for r in bw if f(r)]
    if not g:
        print(" ", name, "none")
        continue
    cl = [r for r in g if r["closed"]]
    gm = [r for r in g if r["age"] >= 30]
    clm = [r for r in gm if r["closed"]]
    print(" ", name, "trig", len(g), "names", len({r["ticker"] for r in g}), "ages", min(r["age"] for r in g), "..", max(r["age"] for r in g), "closure", f"{len(cl) / len(g):.1%}")
    print("     closed", stats([r["R"] for r in cl]), "| mtm", stats([r["R"] for r in g]))
    print("     age>=30: closed", stats([r["R"] for r in clm]), "| mtm", stats([r["R"] for r in gm]), "| exit mix", dict(collections.Counter(r["exit_reason"] for r in cl)))
    wn = sum(1 for r in cl if r["R"] > 0)
    print("     win", wn, len(cl))
# widened eras by age band (the convergence view)
print("WIDENED (run>=203) by age band, closed-only and mtm:")
wid = [r for r in bw if r["run"] >= 203]
for lo, hi in ((0, 9), (10, 19), (20, 29), (30, 99)):
    g = [r for r in wid if lo <= r["age"] <= hi]
    print("  age", lo, hi, "trig", len(g), "closed", stats([r["R"] for r in g if r["closed"]]), "| mtm", stats([r["R"] for r in g]))
# equal-age comparison: pre-D84 cohorts read from the SAME artifact cannot be age-matched; state it.

print("T10 ETF SLICE (broad-watch):")
for name, f in (("all", lambda r: True),) + ERAS:
    g = [r for r in bw if f(r) and r["ticker"] in etf]
    cl = [r for r in g if r["closed"] and r["age"] >= 30]
    wn = sum(1 for r in cl if r["R"] > 0)
    print(" ", name, "ETF trig", len(g), "names", len({r["ticker"] for r in g}), "| mature closed", stats([r["R"] for r in cl]), "names", len({r["ticker"] for r in cl}), "winners", wn, "exit", dict(collections.Counter(r["exit_reason"] for r in cl)))
cl_all = [r for r in bw if r["closed"] and r["age"] >= 30]
print("  share of mature closed:", sum(1 for r in cl_all if r["ticker"] in etf), "/", len(cl_all))
by_t = collections.defaultdict(list)
for r in cl_all:
    if r["ticker"] in etf:
        by_t[r["ticker"]].append(r["R"])
print("  per-ETF (n, mean):", sorted(((t, len(v), round(sum(v) / len(v), 2)) for t, v in by_t.items()), key=lambda x: -x[1]))
print("  ETF candidate rows by screen era (eval id): rows / tickers / watch / aplus")
for name, lo, hi in (("pre-widening evals 150..187", 150, 187), ("stage 1 evals 188..198", 188, 198), ("stage 2 evals 199..", 199, 10 ** 6)):
    q = c.execute(
        "select count(*), count(distinct ticker), sum(bucket='watch'), sum(bucket='aplus') from candidates"
        " where industry='Exchange Traded Fund' and evaluation_run_id between ? and ?",
        (lo, hi),
    ).fetchone()
    tot = c.execute(
        "select count(*), sum(bucket='watch') from candidates where evaluation_run_id between ? and ?", (lo, hi)
    ).fetchone()
    print("   ", name, "ETF", q, "| all rows, watch", tot)
print("  ETF watch tickers stage 2:", c.execute("select ticker, count(*) from candidates where industry='Exchange Traded Fund' and bucket='watch' and evaluation_run_id>=199 group by 1 order by 2 desc").fetchall())

for h in ("A+ baseline", "Near-A+ defensible: extension test"):
    g = [r for r in rows if r["hypothesis"] == h]
    cl = [r for r in g if r["closed"]]
    print("ARM", h, "trig", len(g), "closed", stats([r["R"] for r in cl]), "wins", sum(1 for r in cl if r["R"] > 0), "| mtm", stats([r["R"] for r in g]))
    print("   last:", [(r["ticker"], r["detection_date"], r["run_id"], r["realistic_r"], r["exit_reason"]) for r in g][-8:])

print("LOG:", c.execute("select min(detection_date), max(detection_date), count(*), count(distinct ticker) from pattern_detection_events").fetchone(), c.execute("select count(*), max(observation_date) from pattern_forward_observations").fetchone())
print("T9 score>0 distinct names:", c.execute("select pattern_class, count(distinct ticker) from pattern_detection_events where composite_score>0 group by pattern_class").fetchall())

# pool and walls
print("NIGHTLY SERIES since run 212: run, data, tickers, aplus, watch, skip | detections rows/tickers | evaluate, detect, observe, total (s)")
for r in c.execute(
    "select p.id, p.data_asof_date from pipeline_runs p where p.id>=212 and p.state='complete' order by p.id"
).fetchall():
    ev = c.execute("select id, tickers_evaluated, aplus_count, watch_count, skip_count from evaluation_runs where data_asof_date=? order by id desc limit 1", (r[1],)).fetchone()
    det = c.execute("select count(*), count(distinct ticker) from pattern_detection_events where pipeline_run_id=?", (r[0],)).fetchone()
    t = dict(c.execute("select step_name, duration_ms from pipeline_step_timings where run_id=?", (r[0],)).fetchall())
    tot = sum(v or 0 for v in t.values())
    print("  ", r[0], r[1], ev, det, [round((t.get(k) or 0) / 1000) for k in ("evaluate", "pattern_detect", "pattern_observe")], round(tot / 1000))

print("APLUS rows since eval 199:", c.execute("select c.id, c.ticker, c.evaluation_run_id, e.action_session_date, c.pivot, c.initial_stop from candidates c join evaluation_runs e on e.id=c.evaluation_run_id where c.bucket='aplus' and c.evaluation_run_id>=199").fetchall())

# live record
print("TRADES entered since", SINCE, c.execute("select id,ticker,entry_date,state,entry_intent,hypothesis_label,trade_origin from trades where entry_date>=?", (SINCE,)).fetchall())
print("FILL actions:", c.execute("select action, count(*) from fills group by 1").fetchall())
print("FILLS since", SINCE, c.execute("select fill_id, trade_id, fill_datetime, action, quantity, price, reason from fills where fill_datetime>=? order by 1", (SINCE,)).fetchall())
print("OPEN/RECENT trades:")
for t in c.execute("select id,ticker,entry_date,entry_price,initial_shares,initial_stop,current_stop,current_size,candidate_id,watchlist_entry_target,watchlist_initial_stop,mistake_tags,state from trades where id>=29").fetchall():
    fire = c.execute("select pivot, initial_stop, close, evaluation_run_id from candidates where id=?", (t[8],)).fetchone() if t[8] else None
    print("  ", t, "| fire candidate pivot/stop/close/eval:", fire)
print("POST-EPOCH closed trades, R from fills (exit fills vs entry_price, initial_stop):")
tot_r = 0
n_closed = 0
by_label = collections.defaultdict(list)
for t in c.execute("select id,ticker,entry_date,entry_price,initial_shares,initial_stop,entry_intent,hypothesis_label from trades where entry_date>='2026-06-10' and current_size=0 order by id").fetchall():
    ex = c.execute("select quantity, price from fills where trade_id=? and action not in ('entry','buy','add')", (t[0],)).fetchall()
    if not ex or not t[5] or t[3] == t[5]:
        print("   skip", t[0], t[1], "no exit fills or degenerate")
        continue
    q = sum(e[0] for e in ex)
    r = sum(e[0] * (e[1] - t[3]) for e in ex) / (q * (t[3] - t[5]))
    pnl = sum(e[0] * (e[1] - t[3]) for e in ex)
    lab = (t[7] or "NULL").split(":")[0].split("(")[0].strip()
    by_label[(lab, t[6])].append((t[0], t[1], round(r, 2), round(pnl, 2)))
    tot_r += r
    n_closed += 1
for k, v in by_label.items():
    print("  ", k, "n", len(v), "sumR", round(sum(x[2] for x in v), 2), "pnl", round(sum(x[3] for x in v), 2), v)
print("   total closed", n_closed, "sum R", round(tot_r, 2))

print("EQUITY snapshots (last 3):", c.execute("select snapshot_date, equity_dollars, source, basis from account_equity_snapshots order by snapshot_date desc, snapshot_id desc limit 3").fetchall())
print("EQUITY near epoch:", c.execute("select snapshot_date, equity_dollars from account_equity_snapshots where snapshot_date<='2026-06-10' order by snapshot_date desc limit 1").fetchall())
print("CASH since epoch by kind:", c.execute("select kind, count(*), round(sum(amount),2) from cash_movements where date>='2026-06-10' group by 1").fetchall())
print("CASH since 09-09:", c.execute("select date, kind, amount, ref from cash_movements where date>='2026-09-09' order by date").fetchall())
cols = [x[1] for x in c.execute("pragma table_info(reconciliation_discrepancies)")]
print("DISCREPANCY cols:", cols)
