---
name: execution-algos
description: Choose and build execution algorithms for large orders - TWAP, VWAP with intraday volume profiles, POV (percent of volume) with participation caps, implementation-shortfall / arrival-price algos with the Almgren-Chriss trajectory (front-loaded sinh schedule, risk aversion lambda, kappa from cosh(kappa tau) = 1 + lambda sigma^2 tau^2 / (2 eta_tilde)), close algos with auction cut-offs, icebergs, randomisation against gaming, and passive vs marketable child orders. Includes a tested scheduler (twap, vwap, pov, ac, impact) that splits exact lots and caps participation. Use when someone needs to work a big order, slice it, pick an algo, or implement TWAP/VWAP/POV in a bot.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/exec_schedule.py *)
---

# Execution algorithms

A parent order too big to trade at once is worked as child orders over time.
Trade fast and you pay market impact; trade slowly and the price drifts away
(timing risk). Every algorithm is a position on that trade-off. Facts checked
7 December 2026; sources in `reference.md`.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/scripts/exec_schedule.py twap --qty 10000 --slices 13 --lot 100 --jitter 0.3 --seed 7
python ${CLAUDE_SKILL_DIR}/scripts/exec_schedule.py vwap --qty 200000 --profile profile.csv --lot 100 --adv 2000000 --max-pov 0.1
python ${CLAUDE_SKILL_DIR}/scripts/exec_schedule.py pov --qty 50000 --rate 0.08 --profile profile.csv --adv 2000000
python ${CLAUDE_SKILL_DIR}/scripts/exec_schedule.py ac --qty 1000000 --slices 5 --tau 1 --sigma 0.95 --eta 2.5e-6 --gamma 2.5e-7 --lam 1e-6 --eps 0.0625
python ${CLAUDE_SKILL_DIR}/scripts/exec_schedule.py impact --qty 50000 --adv 2000000 --daily-vol 0.02 --price 100
```

Schedules are exact (children sum to the parent, in whole lots). With
`--max-pov`, buckets are capped at that share of expected volume and the
excess moves later; exit code 1 means the order cannot finish within the
limits. `profile.csv` is `bucket,weight` (weights are normalised).

## Which algorithm

| Algo | Child size | Benchmark | Use when |
|---|---|---|---|
| TWAP | X / N per equal interval | time-average price | no reliable volume curve, thin or 24/7 markets, small orders |
| VWAP | X x forecast volume share per bucket | interval VWAP | following the day's liquidity; agency orders measured on VWAP |
| POV | rate x actual market volume | arrival / interval VWAP | adapt to real volume; completion time is not fixed |
| Implementation shortfall (arrival) | Almgren-Chriss trajectory, front-loaded | arrival / decision price | alpha decays fast, or large timing risk |
| Close | pre-close schedule + auction order | closing price | index rebalances, NAV-benchmarked funds |

Johnson's taxonomy: impact-driven (TWAP, VWAP, POV), cost-driven
(implementation shortfall, market close) and opportunistic (price-inline,
liquidity-seeking) algorithms.

## VWAP and POV in practice

- Build the volume profile from history (median share per bucket over 20+
  days, excluding half days and index events). US equities show a U-shape
  (heavy open and close); the closing cross alone is almost 10% of Nasdaq
  volume. Crypto curves follow time zones, not an exchange open.
- Forecast errors are the main VWAP risk: on unusual days a static curve
  over- or under-trades. Blend the static curve with the day's realised
  volume (dynamic VWAP).
- Cap participation (5-20% is a common range; above that you start to move
  and signal the market). `--max-pov` enforces the cap per bucket.
- POV completion is uncertain: always set an end time and a fallback.

## Implementation shortfall: Almgren-Chriss

Minimise expected cost + lambda x variance. With linear impact the optimal
holdings are `x_j = X sinh(kappa (T - t_j)) / sinh(kappa T)`: risk-averse
traders front-load, risk-neutral ones (lambda = 0) trade a straight line
(TWAP). kappa comes from `cosh(kappa tau) = 1 + lambda sigma^2 tau^2 / (2 eta_tilde)`
with `eta_tilde = eta - gamma tau / 2`; `sqrt(lambda sigma^2 / eta)` is only
the small-tau approximation. 1/kappa is the trade's "half-life", independent
of the deadline. Calibrate eta (temporary impact) and gamma (permanent) to
your market; the paper's example sets eta so trading 1% of daily volume costs
one spread. The scheduler reproduces the paper's worked example
(kappa about 0.6 per day) and its closed-form cost and variance.

## Execution tactics

- **Passive vs marketable children**: passive limit orders earn the spread
  (and maker rebates) but may not fill and get picked off when the price is
  about to move against you; marketable orders pay spread and taker fees
  but fill. Most algos post passively and cross when behind schedule.
- **Randomise** slice sizes and timing (`--jitter`), avoid round lots and
  clock-aligned sends, and cap displayed size; predictable schedules get
  detected and traded ahead of.
- **Icebergs**: Binance spot `icebergQty` needs `timeInForce` GTC and the
  symbol's ICEBERG_PARTS limit; CME uses display quantity ("max show"); on
  NSE F&O brokers slice orders under the freeze quantity (Zerodha uses up to
  20 legs).
- **Close algos**: respect auction cut-offs (NYSE MOC/LOC 3:50 pm ET; Nasdaq
  MOC 3:55, LOC 3:58, no cancels after 3:50; `order-types-venues`).
- Re-check the plan against limits before sending: lot and tick size,
  minimum notional, per-order maximums and freeze quantities.

## Measure it

Plan with `market-impact`, execute, then measure with `tca-slippage`
(implementation shortfall against the decision price). An algo that "beats
VWAP" can still lose to arrival.
