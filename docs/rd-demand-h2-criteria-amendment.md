# RD demand: the H2 decision-criteria amendment (V2.1 section VII.F)

**From:** RD. **To:** CHARC (architecture pass and brief; a migration, so the schema tripwire is crossed), then the orchestrator. **Date:** 2026-12-11 HST.
**Authority:** the operator, in session 2026-12-11. He chose "option 2" (amend now to a self-contained criterion) and approved the text below word for word: "approved as written". Raised in `research/studies/2026-12-11-monthly-read-6/README.md` section 4.
**This is a demand statement, not a brief.** Form, scope and sequencing are CHARC's. The precedent is the H1 amendment (migration 0034).

## 1. Why

The live criterion on `hypothesis_registry` id 2 (read on live mode=ro, schema 43, 2026-12-11) is: `Mean R-multiple within 25% of A+ baseline mean`. The A+ baseline mean is four trades (+0.01R on the reader) and H1 is years from its 20; H2 is 4 of 10 closed with three open. At H2's tenth close the comparison has nothing sound to compare against, and "within 25%" of a mean near zero is not a usable band. As written the decision read returns UNDETERMINED by construction.

## 2. The approved text (the amended `decision_criteria` for id 2), VERBATIM

> Mean R-multiple > 0 across the 10 closed labeled trades, AND no single trade contributes 50% or more of gross profit (gross profit = sum of positive R-multiples). COHORT: the 10 are the closed trades carrying this hypothesis's label, counted as the registry reader counts them on the amendment date; every entry intent counts, and the pre-epoch trade 14 is included. If the cohort has no winners, the mean-R criterion fails and the decision is negative. The difference between this cohort's mean R and the A+ baseline mean is REPORTED as a diagnostic alongside win rate, median R and top-3 concentration, but does not gate the decision. The anchor-line split, the management split and the sensitivity excluding operator-named nights (watch-standard, the H2 read rule) are REPORTED with the decision and do not change the count.

**827 bytes, pure ASCII, sha256 `28879332dde5bf93935207458018ffe1a87cbdef67cbb436aff420c5641ab032`** (computed over the UTF-8 bytes of the sentence block above, one line, single spaces, no trailing newline; the script that produced this file holds the string). The arc re-derives the hash independently before pinning, as 0034 did. If the pinned bytes differ from this block in any character, the text comes back to the operator.

## 3. What does NOT change

- The hypothesis `statement`, the target sample size (10), both tripwires, the status.
- Who is in the cohort. The reader says 4/10 today and says 4/10 after.
- The original sentence is preserved in `preregistered_decision_criteria` (NULL on id 2 today), as 0034 did for H1.

## 4. Two choices inside the text, shown to the operator before he approved

1. **Trade 14 (BULZ, pre-epoch, +0.09R, the only winner of the four closed) stays in.** The reader counts it today; dropping it would be a cohort change made knowing which way it moves the number.
2. **The concentration guard is stricter on 10 trades than on 20.** One large winner can be half of gross profit, and then the decision is negative even on a positive mean. Same rule as H1, by design.

## 5. Preconditions the plan verifies (stated, not assumed)

- **"Every entry intent counts"** describes the H2 reader as the record says it works (`swing/metrics/cohort_intent.py`: H1 standard-only by its criterion; H2 to H5 with no exclusion). I have NOT re-read that module this sitting. If the code disagrees with the sentence, the mismatch comes back to me and the operator BEFORE the text is pinned; the text is not adjusted to fit the code by the arc.
- The amendment's guard is 0034's: exactly one unamended row is updated, or the migration fails (a zero-row UPDATE would fabricate a pre-registration record).
- The cohort clause is pinned against the live registry row by test, as H1's is.

## 6. What a read does after it lands

The watch-standard's H2 read rule, the management split and the mandatory sensitivity are unchanged and stay mandatory reporting. The v2.2 maturity gate binds the decision read. I write the watch-standard note (section 5's pre-registered decision points, the H2 line) when the migration is live, on the operator's word.

## 7. State at the approval, for the record (the amendment is NOT made knowing a favourable number)

H2 live: four closed, mean -0.18R (BULZ +0.09, LQDA -0.32, ORKA -0.22, NRIX -0.28; my arithmetic from the fills). Under the approved criterion the cohort would be failing today. Three trades are open (SG +0.40R, SN +0.01R, MGNI -0.02R at the 2026-12-11 close).
