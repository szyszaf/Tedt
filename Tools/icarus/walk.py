"""
Continuous walk-forward engine (the bug-fixed design from the campaign doc):

  * ONE continuous position-carrying run.
  * Every ``reopt_days`` the config is re-selected over a trailing window, and SWAPPED
    ONLY WHEN FLAT -- carrying the open position AND the progressive size_mult across
    swaps (no boundary trade-abandon, no size_mult reset = the two bugs the doc fixed).

Selection modes (the new bit):
  * "best"      -- single config with the highest trailing-window total return (the
                   campaign's method; mild overfit).
  * "ensemble"  -- trade the AVERAGE of the top-k configs (anti-overfit; the proposed
                   improvement). Implemented by averaging per-config equity increments.
  * "ercond"    -- per-asset ON/OFF switch: only trade when trailing ER < thr (range),
                   else flat. Distinct from the global gate.

precompute_curves() builds every config's full equity curve ONCE (the cache idea), so
walk selection is a fast lookup and PBO/DSR get the full config x time return matrix.

Leakage guard: selection at the start of window w uses ONLY data up to the bar BEFORE
the window starts (no peeking at the window being traded).
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .engine import icarus, Cfg, efficiency_ratio
from . import stats


def default_grid(big: bool = False) -> list[Cfg]:
    periods = [10, 20, 30, 40] if not big else [8, 12, 16, 20, 26, 32, 40, 50]
    mults = [1.5, 2.0, 2.5] if not big else [1.0, 1.5, 2.0, 2.5, 3.0, 3.5]
    sls = [0.015, 0.02, 0.03] if not big else [0.01, 0.015, 0.02, 0.025, 0.03, 0.04]
    base = dict(progressive=True, cut_reverse=True, scaling=True)
    return [Cfg(period=p, mult=m, sl_pct=s, **base) for p in periods for m in mults for s in sls]


def _apply_flags(cfg: Cfg, **flags) -> Cfg:
    d = cfg.__dict__.copy()
    d.update(flags)
    return Cfg(**d)


def precompute_curves(df: pd.DataFrame, grid: list[Cfg], **flags):
    """Return (curves[N x T], rets[T-1 x N], trades_list). Each config run continuously
    on the WHOLE series (used for selection lookup + the PBO/DSR return matrix)."""
    T = len(df)
    curves = np.empty((len(grid), T))
    for j, cfg in enumerate(grid):
        res = icarus(df, _apply_flags(cfg, **flags))
        curves[j] = res["equity"]
    rets = np.diff(curves, axis=1) / curves[:, :-1]
    rets = np.nan_to_num(rets, nan=0.0, posinf=0.0, neginf=0.0).T  # [T-1 x N]
    return curves, rets


def walk(df: pd.DataFrame, grid: list[Cfg], reopt_days: int = 1,
         lookback: int = 90, mode: str = "best", topk: int = 5,
         er_thr: float = 0.30, warmup: int = 120, **flags) -> dict:
    """Continuous walk-forward. flags (e.g. eq_overlay=...) applied to every config.
    Returns dict(equity, summary)."""
    T = len(df)
    if T < warmup + reopt_days + 5:
        return dict(equity=np.ones(T), summary={})
    close = df["close"].values.astype(float)
    er = efficiency_ratio(close, 20)

    # Precompute per-config continuous curves for fast trailing-window scoring.
    curves, _ = precompute_curves(df, grid, **flags)

    equity = 1.0
    carry = None
    active = None                # currently-deployed config index (swap only when flat)
    eq_out = np.ones(T)
    boundaries = list(range(warmup, T, reopt_days))

    def trailing_score(j, end):
        seg = curves[j, max(0, end - lookback):end]
        if len(seg) < 5:
            return -1e9
        return seg[-1] / seg[0] - 1.0

    for bi, b in enumerate(boundaries):
        nxt = boundaries[bi + 1] if bi + 1 < len(boundaries) else T
        # --- select config using data STRICTLY before b (no leakage) ---
        if mode == "ercond":
            ranging = (not np.isnan(er[b - 1])) and er[b - 1] < er_thr
            chosen = [int(np.argmax([trailing_score(j, b) for j in range(len(grid))]))] if ranging else []
        elif mode == "ensemble":
            scored = sorted(range(len(grid)), key=lambda j: trailing_score(j, b), reverse=True)
            chosen = scored[:topk]
        else:  # best
            chosen = [int(np.argmax([trailing_score(j, b) for j in range(len(grid))]))]

        # faithful rule: swap the deployed config ONLY when flat (no open legs);
        # otherwise keep running the active config until the position closes.
        flat = (carry is None) or (len(carry.get("legs", [])) == 0)
        if mode != "ensemble":
            if not flat and active is not None:
                chosen = [active]
            elif chosen:
                active = chosen[0]

        # --- run the chosen config(s) continuously over [b:nxt] ---
        lo = max(0, b - warmup)                 # warmup context for bands (not traded)
        sub = df.iloc[lo:nxt].copy()
        sub.attrs["ohlc"] = df.attrs.get("ohlc", True)
        start_idx = b - lo
        if not chosen:                          # ercond -> flat this window
            eq_out[b:nxt] = equity
            continue
        # ensemble = average the per-config equity increment over the window
        inc = np.zeros(nxt - b)
        for j in chosen:
            cfg = _apply_flags(grid[j], **flags)
            res = icarus(sub, cfg, carry=(carry if len(chosen) == 1 else None), start=start_idx)
            seg_eq = res["equity"][start_idx:]
            base = seg_eq[0] if seg_eq[0] > 0 else 1.0
            seg_ret = np.diff(seg_eq, prepend=base) / np.maximum(np.concatenate([[base], seg_eq[:-1]]), 1e-9)
            inc += seg_ret / len(chosen)
            if len(chosen) == 1:
                carry = res["carry"]
        path = equity * np.cumprod(1.0 + inc)
        eq_out[b:nxt] = path
        equity = float(path[-1])

    eq_out[:warmup] = 1.0
    return dict(equity=eq_out, summary=stats.summary(eq_out))
