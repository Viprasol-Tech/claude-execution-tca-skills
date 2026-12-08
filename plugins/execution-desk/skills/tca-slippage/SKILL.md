---
name: tca-slippage
description: Measure execution cost properly - implementation shortfall (Perold 1988) split into delay, trading, opportunity cost and fees against the decision price, arrival-price slippage, VWAP and interval-VWAP benchmarks and why VWAP can be gamed, markouts and realized spread, effective and realized spread as defined in SEC Rule 605 (amended 2024, compliance from August 2026; horizons 50 ms to 5 min), sign conventions so a positive number is always a cost for buys and sells, and basis points. Includes a tested calculator (exact decimals) that takes the parent order and a fills CSV. Use when someone asks what a trade really cost, compares brokers or algos, builds a TCA report, or wonders why live results trail the backtest.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/tca.py *)
---

# TCA and slippage

Transaction cost analysis answers one question: how much worse did the
trade do than a paper portfolio that traded instantly at the decision
price? Facts checked 7 December 2026; sources in `reference.md`.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/scripts/tca.py order.json fills.csv
python ${CLAUDE_SKILL_DIR}/scripts/tca.py order.json fills.csv --json
```

`order.json`: `side`, `quantity`, `decision_price` (required), plus
`arrival_price`, `end_price` (needed if anything went unfilled),
`market_vwap` and `market_volume` for the same interval. `fills.csv`:
`time,price,qty,fee` (time and fee optional). Fees must be in the price
currency: convert fees charged in the received asset or in BNB first, and
enter maker rebates as negative fees. Exact decimal arithmetic; positive
numbers are costs for both buys and sells.

## Implementation shortfall

With s = +1 for a buy and -1 for a sell:

| Component | Formula | What it means |
|---|---|---|
| Delay | s x filled x (arrival - decision) | the market moved between decision and the first order |
| Trading | s x sum(q_i x (p_i - arrival)) | spread, impact and timing while working the order |
| Opportunity | s x unfilled x (end - decision) | what the part you never bought cost you (or saved) |
| Fees | sum of fees | commissions, exchange and regulatory fees |
| **Shortfall** | sum of the above | equals s x sum(q_i (p_i - decision)) + opportunity + fees |

Report each in currency and in basis points of the paper portfolio
(quantity x decision price). Perold (1988) defined implementation shortfall as
the gap between the paper and the real portfolio; Almgren & Chriss (2000)
note their cost measure is essentially the same thing.

## Benchmarks

- **Arrival price** (mid when the order reached the desk or broker): the
  fairest measure of the execution itself. Use it to compare algos and brokers.
- **Decision price**: includes delay; it measures the whole investment
  process, including how long the order took to reach the market.
- **Interval VWAP** (only the order's active window): fine for orders that
  are a small share of volume. Full-day VWAP penalises orders that start late.
- **Why VWAP can be gamed**: your own fills are part of the market VWAP;
  at 100% participation VWAP slippage is zero by construction, and a broker
  can "beat VWAP" by back-loading after the price moves. It also ignores delay
  and unfilled quantity. Pair it with arrival-price slippage.
- **Close**: the benchmark for index and NAV-tracking orders.

## Spreads and markouts (SEC definitions)

- **Effective spread** (Rule 600(b)): for buys 2 x (price - NBBO midpoint at
  order receipt), for sells 2 x (midpoint - price), share-weighted.
- **Realized spread**: the same against the midpoint a set time after the
  execution. The amended Rule 605 reports it at 50 ms, 1 s, 15 s, 1 min and
  5 min (summary reports: 15 s and 1 min).
- **Markout cost**: s x (fill price - mid at t + h), positive = the price
  moved against your fill afterwards (same sign convention as the rest of this
  skill). Persistently positive markout costs on your passive fills mean you
  are being adversely selected (filled just before the price moves against
  you).

## Rule 605 (US execution-quality reports)

Amended in 2024 (Release 34-99679); compliance moved to **1 August 2026**.
Market centers and brokers with 100,000 or more customer accounts publish
monthly reports, now with order sizes in notional buckets (under $250 to
$200,000 and above, split by odd lot and round lot), execution-speed buckets
from under 100 microseconds, and best-available-displayed-price statistics
from November 2026. Use these reports to compare where your broker routes.

## Doing TCA well

1. Timestamp everything: decision, arrival at broker, each child order and
   fill (exchange time, not your log time).
2. Keep the unfilled quantity in the analysis; dropping it flatters
   passive strategies.
3. Aggregate in bps weighted by notional, and look at distributions, not
   just averages (a few large orders dominate).
4. Separate what you control (algo choice, urgency, limit prices) from the
   market (volatility, the day's volume).
5. Feed realized costs back into the pre-trade model (`market-impact`) and
   into backtests.
