---
name: market-impact
description: Estimate and reason about market impact before trading - the square-root / power law (cost ~ Y x daily volatility x (Q/ADV)^delta, Y "of order unity", delta 0.4-0.7, Almgren et al. 2005 measured 0.6 and rejected exactly 0.5), temporary vs permanent impact, the Almgren-Chriss linear model and its efficient frontier, spread and fee components, why impact barely depends on how fast you trade in the square-root picture, and how to calibrate Y on your own fills. Use when someone sizes an order, asks how much a trade will cost, compares splitting over days, or builds a pre-trade cost model.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/../execution-algos/scripts/exec_schedule.py *)
---

# Market impact

Big orders move prices against themselves. Impact is the largest cost of
trading size, and it does not grow linearly: doubling an order raises the
cost per share by roughly 40%, not 100%. Facts checked 7 December 2026
against the original papers; sources in `reference.md`.

## Quick estimate

```bash
python ${CLAUDE_SKILL_DIR}/../execution-algos/scripts/exec_schedule.py impact --qty 50000 --adv 2000000 --daily-vol 0.02 --price 100
python ${CLAUDE_SKILL_DIR}/../execution-algos/scripts/exec_schedule.py impact --qty 50000 --adv 2000000 --daily-vol 0.02 --exponent 0.6
```

```text
cost (fraction of price) ~= Y x sigma_daily x (Q / ADV) ^ delta
total pre-trade cost     ~= half spread + fees + impact
```

Example: 2.5% of ADV in a stock with 2% daily volatility, Y = 1,
delta = 0.5: about 32 bps of impact, plus half the spread and fees.

## What the evidence says

- **Tóth et al. (2011)**: Delta(Q) = Y sigma sqrt(Q/V), with sigma and V the
  daily volatility and volume; Y is "of order unity". Across studies the
  exponent ranges about 0.4-0.7 (futures: about 0.5 for small-tick and 0.6
  for large-tick contracts), valid for Q/V from about 0.01% to a few
  percent. The concavity comes from thin liquidity close to the price.
- **Almgren, Thum, Hauptmann & Li (2005)**, US equities: temporary impact
  exponent **0.600 +/- 0.038** (they reject 0.5 at 95%), permanent impact
  about linear in size, with a liquidity factor from shares outstanding.
- So "square-root law" is a rule of thumb. Use delta = 0.5 for a first
  estimate and fit Y and delta to your own executions as soon as you have
  them (regress slippage vs arrival on sigma x (Q/ADV)).
- Bouchaud, Bonart, Donier & Gould, *Trades, Quotes and Prices* (2018),
  chapter 12, is the standard textbook treatment of metaorder impact.

## Temporary vs permanent

- **Temporary** impact is the price concession to get filled now; it fades
  after you stop trading.
- **Permanent** impact is the information your trading reveals; it stays.
- In Almgren-Chriss (2000) both are linear: permanent `g(v) = gamma v`,
  temporary `h(v) = epsilon sgn(v) + eta v` with epsilon about half the
  spread plus fees. Expected cost
  `E = gamma X^2 / 2 + epsilon sum|n_k| + (eta_tilde / tau) sum n_k^2`;
  the permanent part does not depend on the schedule at all, only the
  temporary part does.
- Linear impact is a convenient model, not a fact: it makes the optimal
  speed independent of order size, which the power law contradicts.

## Using the estimate

- **Split across days** when Q/ADV is large (above about 10% the estimates are
  rough and the information leakage is real). Under the power law each
  smaller slice costs less per share; whether the total is lower depends on
  how much of the impact decays between days, so check it in your own TCA.
- **Don't trade through the spread for alpha you don't have**: if the
  expected edge is 20 bps and the estimate is 30 bps, the trade loses money
  before it starts.
- **Crypto**: use the venue's own volume and depth, not aggregated volume
  (reported volume on some venues is unreliable), and include taker fees,
  which can exceed impact for small orders.
- **Backtests**: charge spread + fees + impact on every simulated fill; the
  backtesting pack covers cost models in detail.

## Pitfalls

- sigma must be daily volatility of returns (for bps) and ADV must be in the
  same units as Q (shares or contracts, not notional, unless both are).
- Impact estimates are averages with wide error bars; a single order can
  cost twice the estimate or less than nothing.
- An order that is a large share of the closing auction is a different
  problem: look at the published imbalance instead.
