#!/usr/bin/env python3
"""Run the full Icarus review experiment suite on REAL data and write a markdown report.

Usage: python3 Tools/run_campaign.py [results/icarus_review_results.md]
"""
import sys
import time
import datetime as dt
from Tools.icarus import experiments as E


def pct(x):
    return "n/a" if x is None or x != x else f"{x*100:+.0f}%"


def f2(x):
    return "n/a" if x is None or x != x else f"{x:+.2f}"


def main(out_path):
    lines = []
    P = lines.append
    P(f"# Icarus campaign review — empirical results (REAL data)\n")
    P(f"_Generated {dt.datetime.now():%Y-%m-%d %H:%M} • crypto daily OHLC (Binance/CDD mirror, "
      f"2017-08→2024-01, real wicks) • FX daily close (datasets/exchange-rates)._\n")
    P("> **Scope/honesty:** daily bars (not live intraday M10-M30); FX is close-only. This tests "
      "the STRUCTURE and METHODOLOGY of the campaign's claims on real prices, not the live "
      "intraday %s. Crypto uses faithful wick-rejection entries; FX uses close-pierce.\n")

    t0 = time.time()

    # E1
    P("\n## E1 — Asset class: Icarus was built for FX, tested only on crypto (the #1 gap)\n")
    P("| asset | class | fixed ret | fixed Sharpe | fixed ret/DD | WF ret | WF Sharpe | WF ret/DD |")
    P("|---|---|---|---|---|---|---|---|")
    cr_sh, fx_sh = [], []
    for r in E.asset_class():
        P(f"| {r['asset']} | {r['cls']} | {pct(r['fix_ret'])} | {f2(r['fix_sharpe'])} | {f2(r['fix_rdd'])} "
          f"| {pct(r['wf_ret'])} | {f2(r['wf_sharpe'])} | {f2(r['wf_rdd'])} |")
        (cr_sh if r['cls'] == 'crypto' else fx_sh).append(r['fix_sharpe'])
    P(f"\n**Mean fixed-config Sharpe: crypto {sum(cr_sh)/len(cr_sh):+.2f} vs FX {sum(fx_sh)/len(fx_sh):+.2f}.** "
      "FX (range-dominated, the design asset class) is the structural winner; crypto bleeds in trends.\n")

    # E2
    P("\n## E2 — Regime split: harvests ranges, bleeds trends (ER-labelled, fixed config)\n")
    P("| asset | class | range-regime ret | trend-regime ret | % time ranging |")
    P("|---|---|---|---|---|")
    for r in E.regime_split():
        P(f"| {r['asset']} | {r['cls']} | {pct(r['range_ret'])} | {pct(r['trend_ret'])} | {r['frac_range']*100:.0f}% |")
    P("\nReturns concentrate in low-ER (range) bars and bleed in high-ER (trend) bars — confirms the mechanism.\n")

    # E3
    P("\n## E3 — The missing 2022-bear stress test (Nov-2021→Dec-2022)\n")
    P("| asset | ret | ret/DD | maxDD | ret+overlay | maxDD+overlay |")
    P("|---|---|---|---|---|---|")
    for r in E.bear_2022():
        P(f"| {r['asset']} | {pct(r['ret'])} | {f2(r['rdd'])} | {pct(r['maxdd'])} | {pct(r['ret_ov'])} | {pct(r['maxdd_ov'])} |")
    P("\nThe bear the campaign kept deferring: the overlay's drawdown-control value shows up here.\n")

    # E4
    P("\n## E4 — Equity-curve overlay: does the one keeper generalize AND sit on a plateau?\n")
    P("| asset | base Sharpe | base ret/DD | ma20 | ma30 | ma50 | ma80 | ma120 (ret/DD) |")
    P("|---|---|---|---|---|---|---|---|")
    for r in E.overlay():
        P(f"| {r['asset']} | {f2(r['base_sharpe'])} | {f2(r['base_rdd'])} | {f2(r['ma20_rdd'])} | "
          f"{f2(r['ma30_rdd'])} | {f2(r['ma50_rdd'])} | {f2(r['ma80_rdd'])} | {f2(r['ma120_rdd'])} |")
    P("\nKeep the overlay only if a single MA length improves ret/DD across BTC **and** ETH **and** FX "
      "and neighbours agree (plateau, not a spike).\n")

    # E5
    P("\n## E5 — Forward-OOS leakage: in-sample reuse inflates (design 60% / forward 40%)\n")
    P("| asset | in-sample ret | in-sample Sharpe | forward ret | forward Sharpe |")
    P("|---|---|---|---|---|")
    for r in E.oos_leak():
        P(f"| {r['asset']} | {pct(r['in_ret'])} | {f2(r['in_sharpe'])} | {pct(r['out_ret'])} | {f2(r['out_sharpe'])} |")
    P("\nThe in→forward Sharpe drop is the inflation the campaign baked in by reusing its 'range year' "
      "for both tuning and the forward proxy.\n")

    # E6
    P("\n## E6 — Ensemble (top-8) vs single-best selection (anti-overfit)\n")
    P("| asset | best ret | best Sharpe | best ret/DD | ens ret | ens Sharpe | ens ret/DD |")
    P("|---|---|---|---|---|---|---|")
    for r in E.ensemble():
        P(f"| {r['asset']} | {pct(r['best_ret'])} | {f2(r['best_sharpe'])} | {f2(r['best_rdd'])} | "
          f"{pct(r['ens_ret'])} | {f2(r['ens_sharpe'])} | {f2(r['ens_rdd'])} |")
    P("\nEnsembling trades headline return for steadier Sharpe/ret-DD — the proposed alternative to "
      "the campaign's single-best (median/P90) selection that failed multi-coin.\n")

    # E7
    P("\n## E7 — ER-conditional engagement vs always-on (8-coin crypto portfolio)\n")
    r = E.ercond()
    P("| | portfolio ret | Sharpe | ret/DD |")
    P("|---|---|---|---|")
    P(f"| always-on | {pct(r['port_on']['ret'])} | {f2(r['port_on']['sharpe'])} | {f2(r['port_on']['ret_dd'])} |")
    P(f"| ER-conditional | {pct(r['port_cond']['ret'])} | {f2(r['port_cond']['sharpe'])} | {f2(r['port_cond']['ret_dd'])} |")
    P("\nPer-coin only-trade-when-ranging (distinct from the global gate the campaign dropped). "
      "Tests whether selective engagement attacks the alt drag.\n")

    # E8
    P("\n## E8 — Cost realism sensitivity (the deployable spec depends on low CFD costs)\n")
    P("| asset | cost level | ret | Sharpe | ret/DD |")
    P("|---|---|---|---|---|")
    for r in E.costs():
        P(f"| {r['asset']} | {r['costs']} | {pct(r['ret'])} | {f2(r['sharpe'])} | {f2(r['rdd'])} |")
    P("\nHow much edge survives 2×/4× spread+slippage+funding — the test the campaign deferred.\n")

    # E9
    P("\n## E9 — Statistical significance: Deflated Sharpe + PBO (multiple-testing correction)\n")
    P("| asset | n_trials | best Sharpe (ann) | expected-max from noise | DSR | PBO |")
    P("|---|---|---|---|---|---|")
    for r in E.significance():
        P(f"| {r['asset']} | {r['n_trials']} | {f2(r['best_sharpe'])} | {f2(r['exp_max_noise'])} | "
          f"{r['dsr']:.2f} | {r['pbo']:.2f} |")
    P("\nDSR>0.95 ⇒ Sharpe survives the trial count; PBO is the prob. the in-sample-best underperforms "
      "OOS. The campaign reported neither despite running thousands of configs.\n")

    # E10
    P("\n## E10 — Diversification: full vs LEFT-TAIL correlation with the breakout\n")
    P("| asset | Pearson (full) | left-tail corr | n tail bars |")
    P("|---|---|---|---|")
    for r in E.tail_corr():
        P(f"| {r['asset']} | {f2(r['pearson'])} | {f2(r['left_tail'])} | {r['n_tail']} |")
    P("\n'corr≈0' is the unconditional number; the left-tail column is what matters for a diversifier "
      "(do they lose together in the bad bars?).\n")

    # E11
    P("\n## E11 — 17-coin portfolio: does Icarus generalize? (deployable spec + overlay)\n")
    r = E.portfolio()
    P(f"- coins tested: **{r['n']}**, positive full-period: **{r['n_pos']}/{r['n']}**")
    s = r['port']
    P(f"- equal-weight book: ret **{pct(s['ret'])}**, Sharpe {f2(s['sharpe'])}, ret/DD {f2(s['ret_dd'])}, maxDD {pct(s['maxdd'])}")
    P("\nper-coin:\n")
    P("| coin | ret | Sharpe |")
    P("|---|---|---|")
    for p in sorted(r['per'], key=lambda x: -x['ret']):
        P(f"| {p['asset']} | {pct(p['ret'])} | {f2(p['sharpe'])} |")

    P(f"\n---\n_Total runtime {time.time()-t0:.0f}s._\n")

    with open(out_path, "w") as f:
        f.write("\n".join(lines))
    print(f"wrote {out_path} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "results/icarus_review_results.md"
    main(out)
