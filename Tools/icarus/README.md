# `icarus` — faithful TMA mean-reversion research harness

A clean, leak-free re-implementation of the "Icarus" mean-reversion sleeve plus the
machinery to test the campaign's claims on **real data**. Built to answer "what can be
done better" in the Icarus campaign — see `results/REVIEW.md` for the findings.

## Layout
| module | purpose |
|---|---|
| `data.py` | real data loader (crypto daily OHLC + FX daily close) with on-disk cache; synth regime generator for ground-truth checks |
| `engine.py` | `icarus()` faithful engine (TMA bands, wick-rejection entry, 2% SL, cut-and-reverse, Stoch scaling, progressive seq-leverage, ER gate, equity overlay, full cost model) + `breakout()` |
| `walk.py` | **continuous** walk-forward (carries position + size_mult across re-opts; swaps config only when flat) with `best` / `ensemble` / `ercond` selection; config-curve precompute cache |
| `stats.py` | Sharpe, Sortino, max-DD, Conditional-DD, **Deflated Sharpe Ratio**, **PBO (CSCV)**, tail correlation |
| `experiments.py` | the 11 experiments (E1–E11), one per review point |

## Run
```bash
pip install numpy pandas scipy
PYTHONPATH=. python3 Tools/run_campaign.py results/icarus_review_results.md
```
First run downloads + caches data to `data_cache/` (needs GitHub raw reachable); later
runs are offline.

## Data sources (real)
- Crypto: `kochlisGit/VIT2` CryptoDataDownload Binance daily candles, 17 coins, 2017→2024
  (real OHLC ⇒ faithful wick entries; includes the 2022 bear).
- FX: `datasets/exchange-rates` daily close, 6 majors, 1999→2026.

Exchange/Yahoo APIs are blocked in this environment; the loader uses these GitHub-hosted
files. To use intraday or other real OHLC, point `data._load_ohlc` at the new source —
the rest of the harness is unchanged.

## Honest scope
Daily bars (not the live intraday M10–M30); FX close-only. Validates the **structure and
methodology** of the campaign's claims on real prices — not the live intraday percentages.
