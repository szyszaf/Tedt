"""
Strategy engines.

icarus(df, cfg)   -- faithful TMA mean-reversion sleeve (daily/close-based variant):
    * TMA envelope +/- mult * vol_proxy   (vol_proxy = rolling mean abs return, a
      close-based ATR analog, since the real source is close-only)
    * entry: close pierces a band then reverts back inside  -> enter next-bar open,
      fading the band (mean reversion)
    * stop: fixed sl_pct from entry, NO trailing
    * exit: opposite band, cut-and-reverse on opposite signal, or stop
    * scaling: Stoch(14,3,3)-confirmed legs into the move (pyramiding)
    * progressive seq-leverage: after a losing trade size_mult *= 0.1 (floor 0.01);
      restore to 1.0 on a win   ("flat equity in bad periods")
    * optional ER gate (Kaufman efficiency ratio < thr -> ranging only)
    * optional equity-curve overlay: half size when equity < its eq_ma-day MA
    * full cost model: spread+slippage per fill, funding/swap per bar held

breakout(df, cfg) -- Donchian breakout + ATR-chandelier trailing stop (for the
    dual / correlation tests).

Both return a dict with per-bar equity curve (np.array, starts at 1.0) and trade log.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
@dataclass
class Cfg:
    wick_entry: bool = True     # use true high/low wick rejection (real OHLC) vs close-pierce
    period: int = 20            # TMA period
    mult: float = 2.0           # band width in vol_proxy units
    sl_pct: float = 0.02        # fixed stop, fraction of entry
    vol_period: int = 14        # vol-proxy / ATR-analog lookback
    risk_per_leg: float = 0.01  # base fraction of equity risked at the stop, per leg
    max_legs: int = 3           # base + up to (max_legs-1) Stoch scale-ins
    # mechanics toggles
    progressive: bool = True    # seq-leverage 0.1x after loss, restore on win
    cut_reverse: bool = True
    scaling: bool = True
    er_gate: float = 0.0        # 0 disables; else only enter when ER < er_gate
    er_period: int = 20
    eq_overlay: int = 0         # 0 disables; else MA length (bars) for equity overlay
    eq_overlay_frac: float = 0.5
    # costs (fraction of notional)
    spread: float = 0.0002      # per side (entry + exit each pay this)
    slippage: float = 0.0001    # per side
    funding: float = 0.0        # per bar held, fraction of notional


def _sma(x: np.ndarray, n: int) -> np.ndarray:
    if n <= 1:
        return np.asarray(x, float).copy()
    # min_periods=1 -> partial averages during warmup, no NaN propagation
    return pd.Series(x, dtype=float).rolling(n, min_periods=1).mean().values


def tma(close: np.ndarray, period: int) -> np.ndarray:
    """Triangular MA = SMA of SMA."""
    h = max(1, period // 2)
    return _sma(_sma(close, period), h + 1)


def vol_proxy(close: np.ndarray, n: int) -> np.ndarray:
    r = np.abs(np.diff(close, prepend=close[0]))
    return _sma(r, n) + 1e-12


def efficiency_ratio(close: np.ndarray, n: int) -> np.ndarray:
    out = np.full_like(close, np.nan)
    dirn = np.abs(close[n:] - close[:-n])
    vol = np.array([np.sum(np.abs(np.diff(close[i - n:i + 1]))) for i in range(n, len(close))])
    out[n:] = dirn / (vol + 1e-12)
    return out


def stochastic(high, low, close, k=14, d=3, smooth=3):
    n = len(close)
    lo = pd.Series(low).rolling(k, min_periods=1).min().values
    hi = pd.Series(high).rolling(k, min_periods=1).max().values
    raw = 100 * (close - lo) / (hi - lo + 1e-12)
    fast = pd.Series(raw).rolling(smooth, min_periods=1).mean().values
    return fast  # %K (smoothed)


def bands(close, high, low, cfg: Cfg):
    mid = tma(close, cfg.period)
    vp = vol_proxy(close, cfg.vol_period)
    up = mid + cfg.mult * vp
    dn = mid - cfg.mult * vp
    return mid, up, dn


@dataclass
class Leg:
    dir: int
    entry: float
    notional: float   # fraction of equity-at-entry


def icarus(df: pd.DataFrame, cfg: Cfg, carry: dict | None = None, start: int = 1) -> dict:
    """start: bars before `start` are used ONLY for indicator warmup (no trading/PnL).
    Lets the continuous walk-forward pass warmup context without double-counting."""
    close = df["close"].values.astype(float)
    high = df["high"].values.astype(float)
    low = df["low"].values.astype(float)
    n = len(close)
    use_wick = cfg.wick_entry and bool(df.attrs.get("ohlc", True))
    mid, up, dn = bands(close, high, low, cfg)
    er = efficiency_ratio(close, cfg.er_period) if cfg.er_gate > 0 else None
    stoch = stochastic(high, low, close) if cfg.scaling else None

    equity = 1.0 if carry is None else carry.get("equity", 1.0)
    size_mult = 1.0 if carry is None else carry.get("size_mult", 1.0)
    legs: list[Leg] = [] if carry is None else carry.get("legs", [])
    pos_dir = 0 if not legs else legs[0].dir
    stop_px = None if carry is None else carry.get("stop_px", None)
    bars_held = 0

    eq_curve = np.full(n, equity)
    eq_hist = list(carry.get("eq_hist", [])) if carry else []
    trades = []
    realized_at_entry = equity  # equity when current campaign opened (for win/loss)

    def overlay_factor():
        if cfg.eq_overlay <= 0 or len(eq_hist) < cfg.eq_overlay:
            return 1.0
        ma = np.mean(eq_hist[-cfg.eq_overlay:])
        return cfg.eq_overlay_frac if equity < ma else 1.0

    def close_all(px, reason):
        nonlocal equity, pos_dir, legs, size_mult, stop_px, realized_at_entry
        if not legs:
            return
        for lg in legs:
            ret = lg.dir * (px / lg.entry - 1.0)
            equity += lg.notional * equity * ret
            equity -= lg.notional * equity * (cfg.spread + cfg.slippage)  # exit cost
        won = equity > realized_at_entry
        if cfg.progressive:
            size_mult = 1.0 if won else max(0.01, size_mult * 0.1)
        trades.append(dict(reason=reason, won=won, exit=px, dir=pos_dir, n_legs=len(legs)))
        legs = []
        pos_dir = 0
        stop_px = None

    def open_pos(direction, px):
        nonlocal pos_dir, legs, stop_px, realized_at_entry
        notional = cfg.risk_per_leg / cfg.sl_pct * size_mult * overlay_factor()
        equity_local = equity
        cost = notional * equity_local * (cfg.spread + cfg.slippage)
        _spend(cost)
        legs = [Leg(direction, px, notional)]
        pos_dir = direction
        stop_px = px * (1 - cfg.sl_pct) if direction > 0 else px * (1 + cfg.sl_pct)
        realized_at_entry = equity

    def add_leg(direction, px):
        nonlocal legs
        if len(legs) >= cfg.max_legs:
            return
        notional = cfg.risk_per_leg / cfg.sl_pct * size_mult * overlay_factor()
        _spend(notional * equity * (cfg.spread + cfg.slippage))
        legs.append(Leg(direction, px, notional))

    def _spend(cost):
        nonlocal equity
        equity -= cost

    for i in range(max(1, start), n):
        # ---- mark-to-market on this bar's close move ----
        if legs:
            ret = close[i] / close[i - 1] - 1.0
            for lg in legs:
                equity += lg.notional * equity * lg.dir * ret
            if cfg.funding:
                equity -= sum(lg.notional for lg in legs) * equity * cfg.funding
            bars_held += 1

        # ---- stop check (intrabar via high/low; close-only => uses close) ----
        if legs and stop_px is not None:
            hit = (low[i] <= stop_px) if pos_dir > 0 else (high[i] >= stop_px)
            if hit:
                close_all(stop_px, "stop")
                bars_held = 0

        # ---- signal generation (band pierce then revert) ----
        if i >= 2 and not np.isnan(up[i - 1]) and not np.isnan(dn[i - 1]):
            gated = (cfg.er_gate <= 0) or (er[i - 1] is not None and not np.isnan(er[i - 1]) and er[i - 1] < cfg.er_gate)
            if use_wick:
                # faithful: wick pierces the band, close back inside (rejection)
                short_sig = high[i - 1] > up[i - 1] and close[i - 1] <= up[i - 1]
                long_sig = low[i - 1] < dn[i - 1] and close[i - 1] >= dn[i - 1]
            else:
                # close-only fallback: close pierces then reverts over two bars
                short_sig = close[i - 2] > up[i - 2] and close[i - 1] <= up[i - 1]
                long_sig = close[i - 2] < dn[i - 2] and close[i - 1] >= dn[i - 1]
            px = df["open"].values[i]
            if gated:
                if short_sig:
                    if pos_dir > 0 and cfg.cut_reverse:
                        close_all(px, "reverse"); open_pos(-1, px); bars_held = 0
                    elif pos_dir == 0:
                        open_pos(-1, px); bars_held = 0
                elif long_sig:
                    if pos_dir < 0 and cfg.cut_reverse:
                        close_all(px, "reverse"); open_pos(1, px); bars_held = 0
                    elif pos_dir == 0:
                        open_pos(1, px); bars_held = 0

        # ---- opposite-band take-profit ----
        if legs and not np.isnan(up[i]) and not np.isnan(dn[i]):
            if pos_dir > 0 and close[i] >= up[i]:
                close_all(close[i], "tp"); bars_held = 0
            elif pos_dir < 0 and close[i] <= dn[i]:
                close_all(close[i], "tp"); bars_held = 0

        # ---- Stoch-confirmed scale-in (pyramiding into the move) ----
        if legs and cfg.scaling and len(legs) < cfg.max_legs:
            favorable = pos_dir * (close[i] / legs[0].entry - 1.0)
            if favorable > 0.005:
                if pos_dir < 0 and stoch[i] < 30 and stoch[i] < stoch[i - 1]:
                    add_leg(-1, df["open"].values[i] if i + 1 < n else close[i])
                elif pos_dir > 0 and stoch[i] > 70 and stoch[i] > stoch[i - 1]:
                    add_leg(1, close[i])

        equity = max(equity, 1e-9)
        eq_curve[i] = equity
        eq_hist.append(equity)
    eq_curve[0] = eq_curve[1] if n > 1 else equity

    carry_out = dict(equity=equity, size_mult=size_mult, legs=legs,
                     stop_px=stop_px, eq_hist=eq_hist[-max(cfg.eq_overlay, 1) * 3:])
    return dict(equity=eq_curve, trades=trades, final=equity, carry=carry_out)


# ---------------------------------------------------------------------------
def breakout(df: pd.DataFrame, period=20, atr_n=20, chand=3.0,
             risk=0.01, spread=0.0002) -> dict:
    """Donchian breakout + ATR-chandelier trailing stop."""
    close = df["close"].values.astype(float)
    high = df["high"].values.astype(float)
    low = df["low"].values.astype(float)
    n = len(close)
    hh = pd.Series(high).rolling(period, min_periods=1).max().shift(1).values
    ll = pd.Series(low).rolling(period, min_periods=1).min().shift(1).values
    atr = vol_proxy(close, atr_n)
    equity = 1.0
    pos = 0; entry = 0.0; trail = 0.0; notional = 0.0
    eq = np.empty(n); eq[0] = 1.0
    for i in range(1, n):
        if pos != 0:
            equity += notional * equity * pos * (close[i] / close[i - 1] - 1.0)
        if pos > 0:
            trail = max(trail, close[i] - chand * atr[i])
            if close[i] < trail:
                equity -= notional * equity * spread; pos = 0
        elif pos < 0:
            trail = min(trail, close[i] + chand * atr[i])
            if close[i] > trail:
                equity -= notional * equity * spread; pos = 0
        if pos == 0 and not np.isnan(hh[i]):
            if close[i] > hh[i]:
                pos = 1; entry = close[i]; trail = close[i] - chand * atr[i]
                notional = risk / (chand * atr[i] / close[i]); equity -= notional * equity * spread
            elif close[i] < ll[i]:
                pos = -1; entry = close[i]; trail = close[i] + chand * atr[i]
                notional = risk / (chand * atr[i] / close[i]); equity -= notional * equity * spread
        equity = max(equity, 1e-9)
        eq[i] = equity
    return dict(equity=eq, final=equity)
