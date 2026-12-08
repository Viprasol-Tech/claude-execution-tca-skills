---
name: order-types-venues
description: Use the right order types and respect venue rules - limit, market, stop, IOC/FAK, FOK, GTC/GTD, post-only (Binance spot LIMIT_MAKER, futures GTX), icebergs, pegged and auction orders (NYSE MOC/LOC cut-off 3:50 pm ET; Nasdaq MOC 3:55, LOC 3:58, no cancels after 3:50), LULD price bands and trading pauses, Reg NMS tick sizes and access-fee caps (the half-penny tick and 10-mil cap are postponed to November 2027), CME time-in-force and self-match prevention, Binance self-trade prevention modes (futures default EXPIRE_MAKER, spot default per symbol), reduce-only, client order ID rules, exchange filters, and India's NSE freeze quantities (NIFTY 3,510 and BANKNIFTY 1,440 from 5 Oct 2026) and SEBI's retail algo framework. Use when someone picks order types for a bot or algo, gets orders rejected, trades auctions, or works orders in US equities, CME futures, Binance or NSE.
---

# Order types and venue rules

Most rejected or badly filled child orders come from venue rules: a tick or
lot size, a missed auction cut-off, a price band, or a self-trade. Facts checked
7 December 2026 against rule text and exchange documentation; sources in
`reference.md`. Cut-offs, fees and limits change: re-check before relying on them.

## Order types and time in force

| Type | Behaviour | Watch out |
|---|---|---|
| Limit | rests at your price or better | may not fill; adverse selection when it does |
| Market | fills now at any price | no price protection; use marketable limits instead |
| Stop / stop-limit | triggers at a price | gaps skip stops; stop-limit may never fill |
| IOC (FAK) | fill what you can now, cancel the rest | the workhorse for taking liquidity |
| FOK | all or nothing, now | CME FOK = FAK with MinQty = OrderQty |
| GTC / GTD / Day | how long it rests | Binance futures GTD needs goodTillDate > now + 600 s |
| Post-only | rejected (or repriced) if it would take | Binance spot: LIMIT_MAKER; Binance futures: timeInForce GTX |
| Iceberg / reserve | shows part of the size | Binance spot requires GTC; CME uses display quantity |
| Auction (MOO/LOO/MOC/LOC) | executes in the open or close auction | strict entry and cancel cut-offs |

## US equities

- **Closing auctions (ET)**: NYSE MOC and LOC can be entered, changed or
  cancelled until **3:50 pm**; after that they can be entered only on the
  offsetting side of a significant imbalance, and cancelled only for a
  legitimate error (until 3:58 pm, best efforts). Nasdaq stops MOC entry at
  **3:55 pm** and LOC at **3:58 pm**, but on-close orders cannot be cancelled
  or changed from **3:50 pm**; imbalance-only orders until 4:00 pm.
- **LULD**: bands of 5% (Tier 1 above $3), 10% (Tier 2 above $3), 20% for
  $0.75-$3, the lesser of $0.15 or 75% below $0.75; doubled in the last 25
  minutes for Tier 1 and Tier 2 at or below $3. A limit state that does not
  clear in 15 seconds becomes a 5-minute trading pause.
- **Tick size and access fees**: the $0.01 tick and the 30-mil ($0.003)
  access-fee cap still apply. The SEC's 2024 amendments (half-penny tick for
  stocks with a time-weighted average quoted spread of $0.015 or less, and a
  10-mil cap) have been postponed to the **first business day of November 2027**.
  Do not hard-code $0.005 ticks yet.
- **Order protection (Rule 611)**: do not trade through protected quotes on
  other exchanges; intermarket sweep orders (ISO) let you take several
  venues at once.

## CME futures

- Time in force: Day, GTC, GTD, FAK, FOK. Market orders are protected
  (market-limit or market with protection).
- **Self-match prevention**: SMP ID (tag 7928) and instruction (tag 8000);
  the aggressing order's instruction applies, and the default cancels the
  resting order.

## Binance (spot and USDⓈ-M futures)

- **Self-trade prevention**: futures modes EXPIRE_TAKER, EXPIRE_MAKER,
  EXPIRE_BOTH, with **EXPIRE_MAKER the default for a single New Order** (batch
  and algo orders document NONE as their default), effective only with IOC,
  GTC or GTD. Always send the mode explicitly.
  Spot adds NONE, DECREMENT and TRANSFER, and the default is **per symbol**
  (`defaultSelfTradePreventionMode` in exchangeInfo); the taker's mode decides.
- **reduceOnly** (futures) cannot be sent in hedge mode. `priceMatch`
  (OPPONENT, QUEUE...) replaces `price` for limit and stop orders.
- **Filters** from exchangeInfo before sending: PRICE_FILTER (tick),
  LOT_SIZE (step), NOTIONAL / MIN_NOTIONAL, PERCENT_PRICE_BY_SIDE,
  MAX_NUM_ORDERS, ICEBERG_PARTS.
- **Client order IDs**: spot `newClientOrderId` must be unique among **open**
  orders only: once an order has filled, another order with the same ID is
  accepted. So a client order ID is a lookup key, not an idempotency guarantee:
  query by it before any resend (`smart-order-routing`). Futures IDs match
  `^[\.A-Z\:/a-z0-9_-]{1,36}$`.
- `PUT /api/v3/order/amend/keepPriority` reduces a spot order's quantity
  without losing queue priority.

## India (NSE)

- **Freeze quantity** is the largest single order; bigger orders are
  rejected, not partly filled. From 5 October 2026 (NSE circular
  NSE/FAOP/76693): NIFTY 3,510, BANKNIFTY 1,440, FINNIFTY 3,240,
  MIDCPNIFTY 5,760, NIFTYNXT50 1,125. Slice under it (broker iceberg orders
  do this) and check for newer circulars.
- **SEBI retail algo framework** (circular of 4 February 2025; applies to all
  brokers from 1 April 2026): API access from a static IP, every algo order
  tagged with an exchange algo ID, and self-built algos above 10 orders per
  second per segment must be registered with the exchange.

## Before sending any child order

1. Round price to the tick and size to the lot or step; check minimum notional.
2. Check the time against auction cut-offs and trading pauses.
3. Set a client order ID you can query later.
4. Choose STP/SMP so your own algos never trade with each other.
