"""
The experiment suite -- each function addresses one point from the campaign review.
All run on REAL data (crypto daily OHLC 2017-2024 with wicks; FX daily close).

E1  asset_class     crypto-vs-FX structure (the #1 critique: wrong asset class)
E2  regime_split    range vs trend (ER-labelled) -> harvests ranges, bleeds trends
E3  bear_2022       the missing 2022-bear stress test
E4  overlay         equity-curve overlay: does the one keeper generalize + plateau?
E5  oos_leak        forward-OOS leakage demonstration (in-sample reuse inflates)
E6  ensemble        ensemble-of-top-k vs single-best selection (anti-overfit)
E7  ercond          ER-conditional ON/OFF coin selection vs always-on (portfolio)
E8  costs           cost-realism sensitivity (spread/slippage/funding)
E9  significance    Deflated Sharpe + PBO given the real trial count
E10 tail_corr       breakout-vs-Icarus full vs LEFT-TAIL correlation
E11 portfolio       17-coin equal-weight book: does Icarus generalize? (it doesn't)
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import data, stats
from .engine import icarus, breakout, Cfg, efficiency_ratio
from .walk import walk, default_grid, precompute_curves

CRYPTO_WIN = dict(start="2017-08-01", end="2024-01-15")
FX_WIN = dict(start="2017-08-01", end="2024-01-15")   # overlap crypto era for fair comparison
HEAD = ["BTC", "ETH", "SOL", "BNB", "LTC", "ADA"]
FXSET = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "USDCAD"]


def _load(name):
    win = FX_WIN if data.asset_class(name) == "fx" else CRYPTO_WIN
    return data.load_asset(name, **win)


def _row(d):  # compact formatting helper
    return d


# --- E1 ---------------------------------------------------------------------
def asset_class():
    grid = default_grid()
    rows = []
    for nm in HEAD + FXSET:
        df = _load(nm)
        fixed = stats.summary(icarus(df, Cfg(period=20, mult=2.0, sl_pct=0.02))["equity"])
        wf = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150)["summary"]
        rows.append(dict(asset=nm, cls=data.asset_class(nm), bars=len(df),
                         fix_ret=fixed["ret"], fix_sharpe=fixed["sharpe"], fix_rdd=fixed["ret_dd"],
                         wf_ret=wf["ret"], wf_sharpe=wf["sharpe"], wf_rdd=wf["ret_dd"]))
    return rows


# --- E2 ---------------------------------------------------------------------
def regime_split():
    """Split each asset's bars into trend vs range by Kaufman ER (high ER=trend),
    sum Icarus per-bar returns within each regime. Demonstrates harvest/bleed."""
    rows = []
    for nm in HEAD + ["EURUSD", "GBPUSD"]:
        df = _load(nm)
        res = icarus(df, Cfg(period=20, mult=2.0, sl_pct=0.02))
        eq = res["equity"]; r = stats.returns_from_equity(eq)
        er = efficiency_ratio(df["close"].values.astype(float), 20)[1:]
        er = np.nan_to_num(er, nan=np.nanmedian(er))
        thr = np.nanmedian(er)
        trend = er >= thr; rng = er < thr
        rows.append(dict(asset=nm, cls=data.asset_class(nm),
                         range_ret=float(np.expm1(np.sum(np.log1p(r[rng])))),
                         trend_ret=float(np.expm1(np.sum(np.log1p(r[trend])))),
                         frac_range=float(rng.mean())))
    return rows


# --- E3 ---------------------------------------------------------------------
def bear_2022():
    rows = []
    grid = default_grid()
    for nm in HEAD:
        df = data.load_asset(nm, start="2021-11-01", end="2022-12-31")
        if len(df) < 200:
            continue
        fixed = stats.summary(icarus(df, Cfg(period=20, mult=2.0, sl_pct=0.02))["equity"])
        ov = stats.summary(icarus(df, Cfg(period=20, mult=2.0, sl_pct=0.02, eq_overlay=50))["equity"])
        rows.append(dict(asset=nm, ret=fixed["ret"], rdd=fixed["ret_dd"], maxdd=fixed["maxdd"],
                         ret_ov=ov["ret"], maxdd_ov=ov["maxdd"]))
    return rows


# --- E4 ---------------------------------------------------------------------
def overlay():
    grid = default_grid()
    rows = []
    for nm in ["BTC", "ETH", "EURUSD", "GBPUSD"]:
        df = _load(nm)
        base = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150)["summary"]
        r = dict(asset=nm, base_ret=base["ret"], base_sharpe=base["sharpe"], base_rdd=base["ret_dd"])
        for ma in [20, 30, 50, 80, 120]:
            s = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150,
                     eq_overlay=ma)["summary"]
            r[f"ma{ma}_sharpe"] = s["sharpe"]
            r[f"ma{ma}_rdd"] = s["ret_dd"]
        rows.append(r)
    return rows


# --- E5 ---------------------------------------------------------------------
def oos_leak():
    """Pick the single best fixed config on a design window, then report its return
    (a) RE-EVALUATED on that same window (the leak the campaign committed by reusing
    the 'range year') vs (b) on the disjoint forward window. Gap = inflation."""
    grid = default_grid()
    rows = []
    for nm in ["BTC", "ETH", "SOL", "EURUSD"]:
        df = _load(nm)
        n = len(df); cut = int(n * 0.6)
        des, fwd = df.iloc[:cut], df.iloc[cut:]
        des.attrs["ohlc"] = df.attrs.get("ohlc", True); fwd.attrs["ohlc"] = df.attrs.get("ohlc", True)
        # best config IN-SAMPLE on the design window
        scores = [stats.summary(icarus(des, c)["equity"])["ret"] for c in grid]
        best = grid[int(np.argmax(scores))]
        in_s = stats.summary(icarus(des, best)["equity"])
        out_s = stats.summary(icarus(fwd, best)["equity"])
        rows.append(dict(asset=nm, in_ret=in_s["ret"], in_sharpe=in_s["sharpe"],
                         out_ret=out_s["ret"], out_sharpe=out_s["sharpe"]))
    return rows


# --- E6 ---------------------------------------------------------------------
def ensemble():
    grid = default_grid()
    rows = []
    for nm in HEAD + ["EURUSD", "GBPUSD"]:
        df = _load(nm)
        b = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150)["summary"]
        e = walk(df, grid, reopt_days=21, lookback=120, mode="ensemble", topk=8, warmup=150)["summary"]
        rows.append(dict(asset=nm, best_ret=b["ret"], best_sharpe=b["sharpe"], best_rdd=b["ret_dd"],
                         ens_ret=e["ret"], ens_sharpe=e["sharpe"], ens_rdd=e["ret_dd"]))
    return rows


# --- E7 ---------------------------------------------------------------------
def ercond():
    """Portfolio of crypto: always-on vs ER-conditional (trade a coin only when its
    trailing ER<thr = ranging). Does selective-engagement rescue the alt drag?"""
    grid = default_grid()
    coins = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "LTC"]
    eqs_on, eqs_cond = [], []
    per = []
    for nm in coins:
        df = _load(nm)
        on = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150, eq_overlay=50)
        cond = walk(df, grid, reopt_days=21, lookback=120, mode="ercond", er_thr=0.30,
                    warmup=150, eq_overlay=50)
        eqs_on.append(on["equity"]); eqs_cond.append(cond["equity"])
        per.append(dict(asset=nm, on=on["summary"]["ret"], cond=cond["summary"]["ret"]))
    m = min(len(e) for e in eqs_on)
    port_on = np.mean([e[-m:] / e[-m] for e in eqs_on], axis=0)
    port_cond = np.mean([e[-m:] / e[-m] for e in eqs_cond], axis=0)
    return dict(per=per, port_on=stats.summary(port_on), port_cond=stats.summary(port_cond))


# --- E8 ---------------------------------------------------------------------
def costs():
    grid = default_grid()
    rows = []
    for nm in ["BTC", "EURUSD"]:
        df = _load(nm)
        for mult, tag in [(0.0, "zero"), (1.0, "base"), (2.0, "2x"), (4.0, "4x")]:
            s = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150,
                     spread=0.0002 * mult, slippage=0.0001 * mult, funding=0.00002 * mult)["summary"]
            rows.append(dict(asset=nm, costs=tag, ret=s["ret"], sharpe=s["sharpe"], rdd=s["ret_dd"]))
    return rows


# --- E9 ---------------------------------------------------------------------
def significance():
    """Deflated Sharpe + PBO on the real config x time return matrix. n_trials =
    grid size used by daily selection (the campaign never corrected for this)."""
    grid = default_grid()
    rows = []
    for nm in ["BTC", "ETH", "EURUSD"]:
        df = _load(nm)
        curves, rets = precompute_curves(df, grid)          # rets: [T-1 x N]
        # best config by in-sample Sharpe, then deflate by n_trials = N
        srs = rets.mean(0) / (rets.std(0, ddof=1) + 1e-12)
        jb = int(np.argmax(srs))
        dsr = stats.deflated_sharpe(rets[:, jb], n_trials=len(grid))
        pbo = stats.pbo_cscv(rets, S=10)
        rows.append(dict(asset=nm, n_trials=len(grid), best_sharpe=dsr["sr"],
                         exp_max_noise=dsr["sr0"], dsr=dsr["dsr"], pbo=pbo["pbo"]))
    return rows


# --- E10 --------------------------------------------------------------------
def tail_corr():
    rows = []
    for nm in ["BTC", "ETH", "SOL", "EURUSD"]:
        df = _load(nm)
        ic = icarus(df, Cfg(period=20, mult=2.0, sl_pct=0.02))["equity"]
        bo = breakout(df, period=20)["equity"]
        ri = stats.returns_from_equity(ic); rb = stats.returns_from_equity(bo)
        tc = stats.tail_corr(ri, rb, q=0.10)
        rows.append(dict(asset=nm, pearson=tc["pearson"], left_tail=tc["left_tail"], n_tail=tc["n_tail"]))
    return rows


# --- E11 --------------------------------------------------------------------
def portfolio():
    grid = default_grid()
    coins = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "LTC", "DOT",
             "AVAX", "LINK", "ATOM", "TRX", "NEAR", "MATIC", "UNI", "FIL"]
    eqs = []; per = []
    for nm in coins:
        df = _load(nm)
        if len(df) < 400:
            continue
        w = walk(df, grid, reopt_days=21, lookback=120, mode="best", warmup=150, eq_overlay=50)
        s = w["summary"]
        per.append(dict(asset=nm, ret=s["ret"], sharpe=s["sharpe"]))
        eqs.append(w["equity"])
    m = min(len(e) for e in eqs)
    book = np.mean([e[-m:] / e[-m] for e in eqs], axis=0)
    pos = sum(1 for p in per if p["ret"] > 0)
    return dict(per=per, n=len(per), n_pos=pos, port=stats.summary(book))
