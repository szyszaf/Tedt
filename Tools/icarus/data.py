"""
Data layer -- REAL market data (exchange/Yahoo APIs are blocked, but GitHub raw works).

Crypto (REAL daily OHLC, with true highs/lows -> faithful wick-rejection entry):
    CryptoDataDownload Binance daily candles mirrored in kochlisGit/VIT2.
    17 coins, 2017-08 -> 2024-01 (spans the 2021 bull, 2022 bear, 2023 recovery).
    df.attrs["ohlc"] = True.

FX majors (REAL daily CLOSE; no public daily-OHLC source reachable):
    datasets/exchange-rates, 1999 -> 2026. df.attrs["ohlc"] = False (close-based bands).

Honest scope: DAILY bars (not the live intraday M10-M30), and FX is close-only. This
faithfully tests STRUCTURE/METHODOLOGY (range vs trend, crypto vs FX, the 2022 bear,
OOS leakage, ensemble-vs-overfit, costs, DSR/PBO, tail-corr). It will NOT reproduce the
live intraday %s. Crypto entries use real wick rejection; FX uses close-pierce.
"""
from __future__ import annotations
import io
import os
import urllib.request
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(ROOT, "data_cache")
os.makedirs(CACHE, exist_ok=True)

_OHLC_TMPL = "https://raw.githubusercontent.com/kochlisGit/VIT2/main/data/datasets/Binance_{C}USDT_d.csv"
_FX_URL = "https://raw.githubusercontent.com/datasets/exchange-rates/main/data/daily.csv"

_CRYPTO = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "LTC", "DOT",
           "AVAX", "LINK", "ATOM", "TRX", "NEAR", "MATIC", "UNI", "FIL"]
_FX = {"EURUSD": "Euro", "GBPUSD": "United Kingdom", "USDJPY": "Japan",
       "AUDUSD": "Australia", "USDCHF": "Switzerland", "USDCAD": "Canada"}

REGISTRY: dict[str, tuple[str, str, str]] = {}
for c in _CRYPTO:
    REGISTRY[c] = ("ohlc", c, "crypto")
for k, v in _FX.items():
    REGISTRY[k] = ("fx", v, "fx")

CRYPTO = list(_CRYPTO)
FX = list(_FX.keys())


def asset_class(name: str) -> str:
    return REGISTRY[name][2]


def _fetch(url: str, dst: str) -> bytes:
    if not os.path.exists(dst) or os.path.getsize(dst) == 0:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
        with open(dst, "wb") as f:
            f.write(data)
    with open(dst, "rb") as f:
        return f.read()


def _load_ohlc(coin: str) -> pd.DataFrame:
    raw = _fetch(_OHLC_TMPL.format(C=coin), os.path.join(CACHE, f"ohlc_{coin}.csv")).decode("utf-8", "ignore")
    lines = raw.splitlines()
    skip = 1 if lines[0].lower().startswith("http") else 0
    df = pd.read_csv(io.StringIO("\n".join(lines[skip:])))
    df.columns = [c.strip().lower() for c in df.columns]
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").drop_duplicates("date").set_index("date")
    out = df[["open", "high", "low", "close"]].astype(float)
    out = out[(out > 0).all(axis=1)]
    out.attrs["ohlc"] = True
    return out


_FX_RAW: pd.DataFrame | None = None


def _load_fx(country: str) -> pd.DataFrame:
    global _FX_RAW
    if _FX_RAW is None:
        _fetch(_FX_URL, os.path.join(CACHE, "fx_daily.csv"))
        _FX_RAW = pd.read_csv(os.path.join(CACHE, "fx_daily.csv"))
    d = _FX_RAW[_FX_RAW["Country"] == country].copy()
    s = pd.Series(d["Exchange rate"].values, index=pd.to_datetime(d["Date"]), dtype=float).dropna()
    s = s[s > 0].sort_index()
    s = s[~s.index.duplicated(keep="last")]
    out = pd.DataFrame({"close": s.values}, index=s.index)
    out["open"] = out["close"].shift(1).fillna(out["close"])
    out["high"] = out[["open", "close"]].max(axis=1)
    out["low"] = out[["open", "close"]].min(axis=1)
    out = out[["open", "high", "low", "close"]]
    out.attrs["ohlc"] = False
    return out


def load_asset(name: str, source: str = "real", start: str | None = None,
               end: str | None = None) -> pd.DataFrame:
    prov, key, _ = REGISTRY[name]
    df = _load_ohlc(key) if prov == "ohlc" else _load_fx(key)
    if start:
        df = df[df.index >= pd.Timestamp(start)]
    if end:
        df = df[df.index < pd.Timestamp(end)]
    ohlc = df.attrs.get("ohlc", False)
    df = df.copy()
    df.attrs["ohlc"] = ohlc
    return df


def available() -> list[str]:
    return list(REGISTRY.keys())
