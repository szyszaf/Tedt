# Icarus campaign — review + empirical re-test (what can be done better)

This is the written review of the Icarus mean-reversion campaign, now backed by a
**real-data** test harness (`Tools/icarus/`) rather than assertion. Every point I raised
in the initial review was turned into an experiment and run on real prices. Crucially,
**the data refuted one of my headline hypotheses and decisively confirmed two others** —
which is exactly why the campaign needed independent re-testing.

Numbers below come from `results/icarus_review_results.md` (regenerate with
`PYTHONPATH=. python3 Tools/run_campaign.py`).

## Data + honest scope
- **Crypto:** real **daily OHLC** (Binance/CryptoDataDownload mirror, `kochlisGit/VIT2`),
  17 coins, **2017-08 → 2024-01** — spans the 2021 bull, the **2022 bear**, and 2023.
  True highs/lows ⇒ the **faithful wick-rejection entry**.
- **FX majors:** real **daily close** (`datasets/exchange-rates`), 6 pairs.
- Exchange/Yahoo APIs are blocked by the environment; these GitHub-hosted files are the
  reachable real data. **Limitation:** daily bars (not the live intraday M10–M30) and FX
  is close-only. So this validates **structure and methodology**, not the live intraday %s.

---

## The two findings that DECIDE the campaign (and the campaign never measured)

### 1. The selected edge does not survive multiple-testing — it is noise-indistinguishable (E9)
Deflated Sharpe Ratio + Probability of Backtest Overfitting on the real config×time matrix:

| asset | best Sharpe | expected-max from 36 noise trials | DSR | PBO |
|---|---|---|---|---|
| BTC | 0.50 | **0.71** | **0.24** | **0.92** |
| ETH | 0.52 | 0.71 | 0.27 | 0.29 |
| EURUSD | 0.53 | 0.85 | 0.22 | 0.65 |

The expected maximum Sharpe from **pure noise** across the grid (0.71–0.85) **exceeds** the
best observed Sharpe (~0.50). DSR ≈ 0.22–0.27 (needs > 0.95). BTC PBO = 0.92 ⇒ the
in-sample-best config underperforms the OOS median **92%** of the time. **This is the
rigorous version of the campaign's own gut-feel** ("every single-coin spike evaporated") —
and the campaign ran *thousands* of configs without ever computing it. **Verdict: the
per-config daily-reoptimization is statistically overfit. The campaign's instinct to reject
spikes was right; the magnitude is worse than "be careful" — it's "this selection is noise."**

### 2. Forward-OOS leakage inflated everything (E5)
Pick the best fixed config on a design window, evaluate in-sample vs a disjoint forward window:

| asset | in-sample ret / Sharpe | forward ret / Sharpe |
|---|---|---|
| BTC | +138% / +0.71 | −16% / −0.18 |
| ETH | +132% / +0.68 | +14% / +0.26 |
| SOL | +454% / +1.24 | −28% / −0.33 |
| EURUSD | +6% / +0.52 | −8% / −0.75 |

In-sample Sharpe +0.7–1.2 collapses to ≈0 / negative forward. The campaign used its
**range-favorable recent year for BOTH cadence/overlay selection AND as the "forward-OOS"
proxy** — this table is how much that overlaps-and-inflates. **Any forward number in the
campaign that reused the tuning window should be discounted to roughly the right column.**

---

## Where the data REFUTED my initial review (intellectual honesty)

### My #1 critique — "test it on FX, the asset class it was built for" — did NOT hold on matched windows (E1)
On the **same 2017-2024 window**, fixed-config mean Sharpe is **crypto −0.19 vs FX −0.24** —
a tie, both negative. FX majors **trended** in 2017-2024 (USD cycles) and Icarus bled there
too. The earlier eye-catching "EURUSD +41%, ret/DD 1.77" came from the **full 1999-2026** FX
history, which is far more range-rich. **So the real lesson is regime, not asset class:**
Icarus is a range harvester; it does better wherever/whenever ranges dominate (FX in the
2000s-2010s, crypto in its quiet stretches), and bleeds in trends regardless of asset.
Asset-class selection alone does **not** rescue it — my proposed experiment, once run,
**refined my claim rather than confirming it.** That is a better answer than the assumption.

### ret/DD is as fragile as I claimed — which cuts against the campaign's headline metric (E1, E6)
BTC walk-forward shows **ret/DD 23.69 with Sharpe only 0.94**; ADA **ret/DD 10.39, Sharpe
0.67**. A huge ratio from one compounding bull-run + a shallow max-DD. The campaign ranked
configs and coins by ret/DD; **lead with Sharpe** (and the DSR/PBO above), not ret/DD.

---

## Where the data CONFIRMED the campaign / my review

- **Mechanism is real — range harvester, trend bleeder (E2).** Splitting bars by efficiency
  ratio: range-regime vs trend-regime returns are BTC +43%/−41%, ADA +82%/−65%, SOL +64%/+10%,
  EURUSD +28%/−25%, GBPUSD +37%/−32%. Returns live in the low-ER (range) bars. The faithful
  spec does what it claims.
- **The equity-overlay is drawdown-control, not a return engine (E3, E4).** In the 2022 bear
  it cut max-DD on **every** coin (ETH 33→27%, LTC 49→39%, BNB 31→24%, ADA 27→21%) and
  improved the losers' returns. But across BTC+ETH+FX it does **not** form a clean Sharpe
  *plateau* (E4) — no single MA length wins everywhere; it trades return for smoother DD.
  **Keep it for risk control (the campaign's framing), not for ret/DD.**
- **Diversification vs the breakout: unconditional corr ≈ 0 confirmed; left-tail inconclusive
  (E10).** Pearson −0.02 to −0.18, but only 0–1 joint left-tail bars at daily resolution —
  **not enough data to confirm the tail-independence that actually matters.** Needs intraday.

## The proposed improvements — modest, real, not a rescue

- **Ensemble (top-8) instead of single-best (E6):** raises the floor — ETH −42%→−10%,
  GBPUSD −33%→−1%, EURUSD −5%→+1% — at the cost of the (overfit) BTC headline
  (+665%→+108%). Steadier Sharpe/ret-DD; the right direction given E9, but not free alpha.
- **ER-conditional engagement (E7):** 8-coin book +8%→+9%, Sharpe 0.23→0.29 — a marginal,
  honest improvement over always-on; does not turn the basket into a winner.
- **Cost realism (E8):** the *winning* cases survive 4× spread+slippage+funding (BTC Sharpe
  1.02→0.87); the edge is not a pure cost mirage — but the winners are the overfit ones (E9).
- **17-coin portfolio (E11):** 10/17 positive, book +44% / Sharpe 0.96 — **looks better than
  the campaign's "3/20, negative,"** but this is the **2021-bull era + the overfit selection**
  (ATOM +319%, UNI +263%, DOT +245% are trend-rides), so per E9/E5 it should be discounted,
  not celebrated. Direction-of-travel matches the campaign: majors-plus-a-few, not a broad edge.

---

## Bottom line (what to do better)
1. **Adopt DSR + PBO as a gate** (E9) — the campaign's single biggest missing control. Its
   own daily-reopt selection fails it; treat per-config daily optimization as overfit until a
   change clears DSR > 0.95 / PBO < 0.5.
2. **Never reuse a tuning window as the forward test** (E5). Hold out a genuinely disjoint
   regime; the 2022 bear (E3) is now wired in.
3. **Report Sharpe, not ret/DD**, as the headline (E1/E6).
4. **Re-frame "FX is the fix" as "ranges are the fix"** (E1) — Icarus is regime-bet, not an
   asset-class bet; deploy it where/when ranges dominate, sized small, with the overlay for
   DD control and ensemble selection for robustness.
5. **Get intraday data before trusting the diversification/tail story** (E10) and before any
   live %s — daily is enough for structure, not for execution-sensitive claims.

_Caveat: daily-bar, real but lower-frequency proxy of the live intraday strategy. The harness
takes a one-line data swap (`Tools/icarus/data.py`) to rerun on intraday OHLC when reachable._
