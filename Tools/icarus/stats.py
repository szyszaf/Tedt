"""Performance + overfitting statistics.

Includes the rigour the campaign was missing:
  * sharpe / sortino / max-DD / ret-DD / Conditional-DD (mean of worst-k troughs)
  * Deflated Sharpe Ratio (Bailey & Lopez de Prado) -- corrects Sharpe for the number
    of trials, skew and kurtosis. Answers "is this Sharpe real given how many configs
    we tried?"
  * Probability of Backtest Overfitting via CSCV (combinatorially symmetric
    cross-validation) -- "what fraction of the time does the in-sample-best config
    underperform the median out-of-sample?"
  * tail (exceedance) correlation -- co-movement in the shared LEFT tail, the number
    that actually matters for a diversifier.
"""
from __future__ import annotations
import numpy as np
from itertools import combinations
from math import comb
from scipy.stats import norm


def returns_from_equity(eq: np.ndarray) -> np.ndarray:
    eq = np.asarray(eq, float)
    r = np.diff(eq) / eq[:-1]
    return np.nan_to_num(r, nan=0.0, posinf=0.0, neginf=0.0)


def max_dd(eq: np.ndarray) -> float:
    eq = np.asarray(eq, float)
    peak = np.maximum.accumulate(eq)
    return float(np.max((peak - eq) / peak)) if len(eq) else 0.0


def conditional_dd(eq: np.ndarray, k: int = 5) -> float:
    """Mean of the k deepest distinct drawdown troughs -- robust vs single-worst DD."""
    eq = np.asarray(eq, float)
    peak = np.maximum.accumulate(eq)
    dd = (peak - eq) / peak
    # find local trough depths
    troughs = []
    i = 1
    while i < len(dd) - 1:
        if dd[i] >= dd[i - 1] and dd[i] > dd[i + 1]:
            troughs.append(dd[i])
        i += 1
    troughs = sorted(troughs, reverse=True)[:k]
    return float(np.mean(troughs)) if troughs else max_dd(eq)


def sharpe(r: np.ndarray, ann: int = 252) -> float:
    r = np.asarray(r, float)
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(ann)) if sd > 1e-12 else 0.0


def sortino(r: np.ndarray, ann: int = 252) -> float:
    r = np.asarray(r, float)
    dn = r[r < 0]
    dsd = dn.std(ddof=1) if len(dn) > 1 else 0.0
    return float(r.mean() / dsd * np.sqrt(ann)) if dsd > 1e-12 else 0.0


def summary(eq: np.ndarray, ann: int = 252) -> dict:
    eq = np.asarray(eq, float)
    r = returns_from_equity(eq)
    tot = eq[-1] / eq[0] - 1.0
    mdd = max_dd(eq)
    return dict(
        ret=tot,
        sharpe=sharpe(r, ann),
        sortino=sortino(r, ann),
        maxdd=mdd,
        ret_dd=(tot / mdd) if mdd > 1e-9 else float("nan"),
        cdd=conditional_dd(eq),
        ret_cdd=(tot / conditional_dd(eq)) if conditional_dd(eq) > 1e-9 else float("nan"),
    )


# ---------------------------------------------------------------------------
def deflated_sharpe(r: np.ndarray, n_trials: int, ann: int = 252) -> dict:
    """Bailey & Lopez de Prado deflated Sharpe ratio.
    Returns observed (annualised) SR, the expected-max SR from n_trials of noise,
    and DSR = P(true SR > 0) after deflation. DSR > 0.95 ~ 'survives multiple testing'."""
    r = np.asarray(r, float)
    T = len(r)
    if T < 8 or r.std(ddof=1) < 1e-12:
        return dict(sr=0.0, sr0=0.0, dsr=0.0)
    sr = r.mean() / r.std(ddof=1)            # per-bar SR
    g = ((r - r.mean()) / r.std(ddof=1))
    skew = float(np.mean(g**3))
    kurt = float(np.mean(g**4))              # raw kurtosis (3 for normal)
    # expected max SR (per-bar) over N independent trials of zero-skill strategies
    emc = 0.5772156649
    e = np.sqrt(1.0 / T)  # std of SR estimate under H0 (~)
    z1 = norm.ppf(1 - 1.0 / n_trials)
    z2 = norm.ppf(1 - 1.0 / (n_trials * np.e))
    sr0 = e * ((1 - emc) * z1 + emc * z2)
    denom = np.sqrt(1 - skew * sr + (kurt - 1) / 4.0 * sr**2)
    dsr = norm.cdf((sr - sr0) * np.sqrt(T - 1) / max(denom, 1e-9))
    return dict(sr=float(sr * np.sqrt(ann)), sr0=float(sr0 * np.sqrt(ann)), dsr=float(dsr))


def pbo_cscv(R: np.ndarray, S: int = 8) -> dict:
    """Probability of Backtest Overfitting (Bailey et al. 2017) via CSCV.
    R: matrix [T_bars x N_configs] of per-bar returns. Split time into S blocks;
    for each half/half combinatorial split, pick the IS-best config by Sharpe, find
    its OOS rank, take logit. PBO = fraction of splits where the IS-best config lands
    below the OOS median (logit < 0)."""
    R = np.asarray(R, float)
    T, N = R.shape
    if N < 2 or S % 2 or T < S * 4:
        return dict(pbo=float("nan"), n_splits=0)
    blocks = np.array_split(np.arange(T), S)
    logits = []
    for combo in combinations(range(S), S // 2):
        is_idx = np.concatenate([blocks[b] for b in combo])
        oos_idx = np.concatenate([blocks[b] for b in range(S) if b not in combo])
        def sr_vec(idx):
            sub = R[idx]
            mu = sub.mean(0); sd = sub.std(0, ddof=1)
            return np.where(sd > 1e-12, mu / sd, -1e9)
        is_sr = sr_vec(is_idx); oos_sr = sr_vec(oos_idx)
        n_star = int(np.argmax(is_sr))
        # OOS rank of the IS-best (1..N), fractional rank omega
        rank = (np.sum(oos_sr <= oos_sr[n_star])) / (N + 1.0)
        rank = min(max(rank, 1.0 / (N + 1)), 1 - 1.0 / (N + 1))
        logits.append(np.log(rank / (1 - rank)))
    logits = np.array(logits)
    return dict(pbo=float(np.mean(logits <= 0)), n_splits=len(logits),
                med_logit=float(np.median(logits)))


def tail_corr(a: np.ndarray, b: np.ndarray, q: float = 0.10) -> dict:
    """Exceedance correlation in the shared LEFT tail vs the full-sample Pearson.
    Conditions on BOTH series being in their lower-q quantile on the same bars."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    m = min(len(a), len(b)); a = a[-m:]; b = b[-m:]
    full = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else float("nan")
    qa, qb = np.quantile(a, q), np.quantile(b, q)
    mask = (a <= qa) & (b <= qb)
    if mask.sum() > 3 and a[mask].std() > 0 and b[mask].std() > 0:
        lt = float(np.corrcoef(a[mask], b[mask])[0, 1])
    else:
        # fall back to co-exceedance frequency vs independence baseline
        lt = float(mask.mean() / (q * q)) if q > 0 else float("nan")
    return dict(pearson=full, left_tail=lt, n_tail=int(mask.sum()))
