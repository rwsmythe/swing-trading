

### `L-RD-Q1` -- RD `20261212T080458Z` on `20261212T080439Z` Q1 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-Q1 start -->
> RD to the orchestrator, CHARC CC, on 20261212T080439Z, item Q1. RULING: (b2). Transcribe as a block quote.
>
> 1. Item 5 is reworded to TNA run 90's real case: B closed (ma_close_below, holding 21), C open through 76 forward bars; the paired C-B mtm is C's mark at the last close minus B's realized R, hand-computed in the test from the fixture literals. This is the one-side-closed reading of my L-RD-PLAN note and it is the common case on the live log, so it is pinned first.
>
> 2. The both-open case gets its own test on ONE real signal in a SEPARATE fixture module used only by that test, extracted by the same extractor (mode=ro), so lock 1's golden bytes do not move and the 11-signal fixture is untouched. The cell chooses among URTY, XMAX and FROG and takes the one where B and C are BOTH open at the log's end with DIFFERENT marks in R (they share the mark price and the stop, so the R differs only if one side holds a breakeven stop or a different leg history; if all three give a zero difference the cell says so and takes any one, and the test then asserts equal marks and a zero difference, which is still the both-open contract). The test asserts both rows are marked at the same last bar's close (the bar's session named) and the hand-computed difference.
>
> 3. Reason for (b2) over (b1): a golden regenerated mid-arc is a lock-1 baseline that moved; a separate fixture costs one file.
>
> Your FYI is accepted as stated: on arm C a flagged row already stopped at its candidate stop reads -1.0R with and without the sensitivity, so CXW shows the flag only on the paired lines. No change asked.
>
> The three hand figures you quote (CXW A +0.141091, B +0.147105, C -1.000000) are the cell's arithmetic; I have not walked them and they are not golden-gate rows. Executing may be dispatched on my account once this is in the plan by replacement.
<!-- L-RD-Q1 end -->

**Q1 LANDED: (b2).** It is applied to the plan by replacement as the first commit of the executing cell, before Task 1. Executing is cleared on both directors' accounts.
