---
name: smart-order-routing
description: Route child orders across venues safely and cheaply - fragmentation and protected quotes, maker-taker vs inverted fee models, fee and rebate tiers (Binance spot VIP 0 0.10%/0.10%, Binance USDⓈ-M futures 0.02%/0.05%, Kraken Pro 17 tiers from 0.40%/0.80%; Coinbase fees vary), fee-adjusted consolidated books, latency and stale-quote risk, SEC Rule 606 routing reports, and the engineering that keeps a router from double-filling - deterministic client order IDs, treating timeouts and HTTP 5xx as unknown (Binance -1007), querying before resending, reconciling partial fills from fills not requests, and 429/418 back-off. Use when someone builds a multi-exchange router or arbitrage bot, compares venue costs, or handles timeouts and partial fills.
---

# Smart order routing

A router decides where each child order goes. The price shown is not the
price you get: fees, rebates, fill probability and latency all change the
real cost, and a router that resends on every timeout will eventually fill
twice. Facts checked 7 December 2026; sources in `reference.md`.

## Cost per venue

```text
effective buy price  = quoted ask x (1 + taker fee)            (taking)
effective sell price = quoted bid x (1 - taker fee)
passive buy price    = your bid  x (1 + maker fee)   x fill probability adjustment
```

Rank venues by effective price for the quantity, walking each book's depth,
not just the top of book. Published fee schedules (check your own tier):

| Venue | Base maker / taker | Notes |
|---|---|---|
| Binance spot | 0.100% / 0.100% (VIP 0) | 0.075% paying with BNB; VIP tiers by 30-day volume and BNB balance |
| Binance USDⓈ-M futures | 0.02% / 0.05% | BNB discount available |
| Kraken Pro spot | 0.40% / 0.80% at $0+ | 17 tiers down to 0.00% / 0.05% at $500M+ |
| Coinbase Advanced | varies | tiered and recalculated on trailing volume; read the fee endpoint at run time |

US equities: maker-taker exchanges charge takers up to the access-fee cap
($0.003 per share today) and pay makers rebates; inverted venues pay takers
and charge makers, which buys queue priority. Rule 611 still requires routing
to (or sweeping) better protected quotes first.

## Fragmentation and latency

- Liquidity is split across venues; a large child order sent to one venue
  fades the others as fast traders see your first fill.
- When sweeping several venues, time the IOCs to arrive together.
- Quotes you route against can be stale by the time you arrive: measure fill
  rates per venue and per message latency, and discount slow venues.
- Arbitrage that looks risk-free on the screen often disappears after fees,
  latency and partial fills; model all three before trading it.

## Never double-fill: idempotency

The most expensive router bug is resending an order that actually reached
the exchange.

1. **One client order ID per child order** (for example
   `parentId-childSeq`), stored before sending and **never changed on a
   retry**. It is a lookup key, not a guard: on Binance spot the ID only has to
   be unique among *open* orders, so after the first order fills a resend with
   the same ID is accepted and you trade twice.
2. **Timeouts and 5xx are unknown, not failed.** Binance says an HTTP 5XX
   must not be treated as a failure, and error -1007 (timeout) means the
   status is unknown. Query the order by its client order ID (or check the
   user-data stream and recent trades) and resend only when the exchange
   confirms the order does not exist.
3. **Partial fills**: compute the remaining quantity from confirmed fills
   (user-data stream or trade queries), never from what you requested.
4. **Back off**: on 429 slow down; a 418 is an IP ban that escalates from 2
   minutes to 3 days. Keep `recvWindow` small (default 5,000 ms) and the
   clock synced.
5. **Reconcile** open orders and positions against the exchange on start-up
   and after every disconnect.
6. A **kill switch** that cancels all open child orders on every venue.

## Routing disclosures (US)

Rule 606(a): brokers publish quarterly where they route held, non-directed
orders (top 10 venues and any with 5% or more), with payment for order flow,
fees and rebates per venue. Rule 606(b)(3): customers can request a
not-held order routing report covering six months, delivered within seven
business days. Use these to check whether your broker routes for rebates.
