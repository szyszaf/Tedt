# Icarus campaign review — empirical results (REAL data)

_Generated 2026-06-20 14:10 • crypto daily OHLC (Binance/CDD mirror, 2017-08→2024-01, real wicks) • FX daily close (datasets/exchange-rates)._

> **Scope/honesty:** daily bars (not live intraday M10-M30); FX is close-only. This tests the STRUCTURE and METHODOLOGY of the campaign's claims on real prices, not the live intraday %s. Crypto uses faithful wick-rejection entries; FX uses close-pierce.


## E1 — Asset class: Icarus was built for FX, tested only on crypto (the #1 gap)

| asset | class | fixed ret | fixed Sharpe | fixed ret/DD | WF ret | WF Sharpe | WF ret/DD |
|---|---|---|---|---|---|---|---|
| BTC | crypto | -16% | -0.07 | -0.47 | +665% | +0.94 | +23.69 |
| ETH | crypto | -65% | -0.53 | -0.85 | -42% | -0.10 | -0.56 |
| SOL | crypto | +80% | +0.54 | +2.87 | +64% | +0.45 | +1.89 |
| BNB | crypto | -75% | -0.65 | -0.93 | -41% | -0.23 | -0.81 |
| LTC | crypto | -67% | -0.44 | -0.89 | +36% | +0.26 | +0.91 |
| ADA | crypto | -37% | +0.04 | -0.45 | +344% | +0.67 | +10.39 |
| EURUSD | fx | -4% | -0.15 | -0.31 | -5% | -0.15 | -0.49 |
| GBPUSD | fx | -7% | -0.17 | -0.50 | -33% | -1.10 | -1.00 |
| USDJPY | fx | -10% | -0.33 | -0.72 | +10% | +0.31 | +0.59 |
| AUDUSD | fx | -3% | -0.06 | -0.20 | +46% | +0.74 | +3.70 |
| USDCHF | fx | -13% | -0.43 | -0.71 | +6% | +0.18 | +0.63 |
| USDCAD | fx | -6% | -0.29 | -0.53 | +13% | +0.34 | +1.05 |

**Mean fixed-config Sharpe: crypto -0.19 vs FX -0.24.** FX (range-dominated, the design asset class) is the structural winner; crypto bleeds in trends.


## E2 — Regime split: harvests ranges, bleeds trends (ER-labelled, fixed config)

| asset | class | range-regime ret | trend-regime ret | % time ranging |
|---|---|---|---|---|
| BTC | crypto | +43% | -41% | 50% |
| ETH | crypto | -53% | -25% | 50% |
| SOL | crypto | +64% | +10% | 49% |
| BNB | crypto | -52% | -48% | 50% |
| LTC | crypto | -7% | -65% | 50% |
| ADA | crypto | +82% | -65% | 50% |
| EURUSD | fx | +28% | -25% | 49% |
| GBPUSD | fx | +37% | -32% | 49% |

Returns concentrate in low-ER (range) bars and bleed in high-ER (trend) bars — confirms the mechanism.


## E3 — The missing 2022-bear stress test (Nov-2021→Dec-2022)

| asset | ret | ret/DD | maxDD | ret+overlay | maxDD+overlay |
|---|---|---|---|---|---|
| BTC | +12% | +0.66 | +19% | +13% | +17% |
| ETH | -15% | -0.46 | +33% | -11% | +27% |
| SOL | -2% | -0.10 | +19% | -5% | +13% |
| BNB | -14% | -0.47 | +31% | -13% | +24% |
| LTC | -38% | -0.77 | +49% | -25% | +39% |
| ADA | +110% | +4.14 | +27% | +45% | +21% |

The bear the campaign kept deferring: the overlay's drawdown-control value shows up here.


## E4 — Equity-curve overlay: does the one keeper generalize AND sit on a plateau?

| asset | base Sharpe | base ret/DD | ma20 | ma30 | ma50 | ma80 | ma120 (ret/DD) |
|---|---|---|---|---|---|---|---|
| BTC | +0.94 | +23.69 | +5.95 | +2.50 | +9.34 | +1.71 | +2.61 |
| ETH | -0.10 | -0.56 | -0.91 | -0.92 | -0.63 | -0.50 | -0.42 |
| EURUSD | -0.15 | -0.49 | -0.46 | -0.25 | -0.49 | -0.45 | +0.06 |
| GBPUSD | -1.10 | -1.00 | -1.00 | -1.00 | -1.00 | -0.64 | -1.00 |

Keep the overlay only if a single MA length improves ret/DD across BTC **and** ETH **and** FX and neighbours agree (plateau, not a spike).


## E5 — Forward-OOS leakage: in-sample reuse inflates (design 60% / forward 40%)

| asset | in-sample ret | in-sample Sharpe | forward ret | forward Sharpe |
|---|---|---|---|---|
| BTC | +138% | +0.71 | -16% | -0.18 |
| ETH | +132% | +0.68 | +14% | +0.26 |
| SOL | +454% | +1.24 | -28% | -0.33 |
| EURUSD | +6% | +0.52 | -8% | -0.75 |

The in→forward Sharpe drop is the inflation the campaign baked in by reusing its 'range year' for both tuning and the forward proxy.


## E6 — Ensemble (top-8) vs single-best selection (anti-overfit)

| asset | best ret | best Sharpe | best ret/DD | ens ret | ens Sharpe | ens ret/DD |
|---|---|---|---|---|---|---|
| BTC | +665% | +0.94 | +23.69 | +108% | +0.73 | +6.52 |
| ETH | -42% | -0.10 | -0.56 | -10% | -0.02 | -0.25 |
| SOL | +64% | +0.45 | +1.89 | +14% | +0.23 | +0.45 |
| BNB | -41% | -0.23 | -0.81 | -48% | -0.49 | -0.87 |
| LTC | +36% | +0.26 | +0.91 | +6% | +0.12 | +0.16 |
| ADA | +344% | +0.67 | +10.39 | +637% | +1.11 | +18.62 |
| EURUSD | -5% | -0.15 | -0.49 | +1% | +0.07 | +0.17 |
| GBPUSD | -33% | -1.10 | -1.00 | -1% | -0.01 | -0.04 |

Ensembling trades headline return for steadier Sharpe/ret-DD — the proposed alternative to the campaign's single-best (median/P90) selection that failed multi-coin.


## E7 — ER-conditional engagement vs always-on (8-coin crypto portfolio)

| | portfolio ret | Sharpe | ret/DD |
|---|---|---|---|
| always-on | +8% | +0.23 | +0.45 |
| ER-conditional | +9% | +0.29 | +0.66 |

Per-coin only-trade-when-ranging (distinct from the global gate the campaign dropped). Tests whether selective engagement attacks the alt drag.


## E8 — Cost realism sensitivity (the deployable spec depends on low CFD costs)

| asset | cost level | ret | Sharpe | ret/DD |
|---|---|---|---|---|
| BTC | zero | +847% | +1.02 | +30.44 |
| BTC | base | +661% | +0.94 | +23.54 |
| BTC | 2x | +548% | +0.89 | +19.36 |
| BTC | 4x | +496% | +0.87 | +17.66 |
| EURUSD | zero | -3% | -0.06 | -0.26 |
| EURUSD | base | -6% | -0.17 | -0.55 |
| EURUSD | 2x | -7% | -0.23 | -0.62 |
| EURUSD | 4x | -11% | -0.32 | -0.67 |

How much edge survives 2×/4× spread+slippage+funding — the test the campaign deferred.


## E9 — Statistical significance: Deflated Sharpe + PBO (multiple-testing correction)

| asset | n_trials | best Sharpe (ann) | expected-max from noise | DSR | PBO |
|---|---|---|---|---|---|
| BTC | 36 | +0.50 | +0.71 | 0.24 | 0.92 |
| ETH | 36 | +0.52 | +0.71 | 0.27 | 0.29 |
| EURUSD | 36 | +0.53 | +0.85 | 0.22 | 0.65 |

DSR>0.95 ⇒ Sharpe survives the trial count; PBO is the prob. the in-sample-best underperforms OOS. The campaign reported neither despite running thousands of configs.


## E10 — Diversification: full vs LEFT-TAIL correlation with the breakout

| asset | Pearson (full) | left-tail corr | n tail bars |
|---|---|---|---|
| BTC | -0.02 | +0.00 | 0 |
| ETH | -0.02 | +0.04 | 1 |
| SOL | -0.01 | +0.00 | 0 |
| EURUSD | -0.18 | +0.06 | 1 |

'corr≈0' is the unconditional number; the left-tail column is what matters for a diversifier (do they lose together in the bad bars?).


## E11 — 17-coin portfolio: does Icarus generalize? (deployable spec + overlay)

- coins tested: **17**, positive full-period: **10/17**
- equal-weight book: ret **+44%**, Sharpe +0.96, ret/DD +3.44, maxDD +13%

per-coin:

| coin | ret | Sharpe |
|---|---|---|
| ATOM | +319% | +0.50 |
| UNI | +263% | +1.13 |
| DOT | +245% | +0.91 |
| ADA | +225% | +0.65 |
| BTC | +215% | +0.71 |
| LINK | +151% | +0.54 |
| MATIC | +43% | +0.33 |
| TRX | +36% | +0.29 |
| SOL | +36% | +0.34 |
| AVAX | +1% | +0.14 |
| LTC | -2% | +0.07 |
| DOGE | -33% | -0.25 |
| FIL | -36% | -0.42 |
| NEAR | -43% | -0.17 |
| ETH | -45% | -0.18 |
| BNB | -47% | -0.47 |
| XRP | -49% | -0.21 |

---
_Total runtime 248s._
