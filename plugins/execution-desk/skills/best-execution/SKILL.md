---
name: best-execution
description: Understand and document best execution - FINRA Rule 5310 (reasonable diligence; factors; regular and rigorous reviews at least quarterly, security by security and order type), the withdrawn SEC Regulation Best Execution proposal (withdrawn 12 June 2025), SEC Rules 605 and 606 as disclosure tools, MiFID II Article 27 after Directive (EU) 2024/790 (RTS 27 and RTS 28 reports removed, monitoring duty kept, PFOF banned under MiFIR Article 39a), the UK dropping RTS 27/28 from 1 December 2021, SEBI's best-available-price duty for Indian brokers, and a checklist of what a firm or a bot operator should record. General information, not legal advice. Use when someone writes an execution policy, reviews a broker, handles client orders, or asks what regulators expect.
---

# Best execution

Best execution means taking reasonable steps to get clients the best
overall result: price, costs, speed, likelihood of execution and settlement,
size and the order's nature. The obligation applies to brokers and investment
firms handling client orders; firms trading their own money still benefit
from the same discipline. General information, not legal advice. Facts
checked 7 December 2026; sources in `reference.md`.

## United States

- **FINRA Rule 5310**: use reasonable diligence to find the best market so
  the customer's price is as favourable as possible under prevailing
  conditions. Factors: the character of the market (price, volatility,
  liquidity), the size and type of the transaction, the number of markets
  checked, the accessibility of quotations, and the terms of the order.
  Interpositioning a third party between the customer and the best market is
  barred unless the firm can show the customer's total cost or proceeds were
  better as a result (5310(b)).
- **Regular and rigorous review** (Supplementary Material .09): firms that do
  not review each order must review execution quality **at least quarterly,
  security by security and order type by order type**, comparing price
  improvement and disimprovement, limit-order fill rates, speed, size,
  costs, and the effect of internalization and payment for order flow.
- **No SEC best-execution rule**: the SEC's proposed Regulation Best
  Execution (December 2022) was withdrawn on 12 June 2025 with other
  proposals; FINRA 5310 remains the operative standard.
- **Disclosure**: Rule 605 (execution quality, amended, compliance from
  1 August 2026) and Rule 606 (routing and payment for order flow) give the
  data for reviews (`tca-slippage`, `smart-order-routing`).

## European Union

- **MiFID II Article 27** (as amended by Directive (EU) 2024/790, to be
  transposed by 29 September 2025): the duty to obtain the best possible
  result stays; the **RTS 28** top-five venue report (Art 27(6)) and the
  **RTS 27** venue quality report are gone; firms must **monitor** the
  effectiveness of their execution arrangements and policy and reassess
  venues regularly. ESMA delivered draft standards on order execution
  policies (including for crypto-assets under MiCA) in April 2025; check
  whether the Commission has adopted them.
- **Payment for order flow** is banned for retail clients under MiFIR
  Article 39a (Regulation (EU) 2024/791); temporary national exemptions
  ended on 30 June 2026.

## United Kingdom

The FCA removed RTS 27 and RTS 28 reporting from 1 December 2021 (PS21/20);
the best-execution obligation itself remains.

## India

SEBI's stockbroker code of conduct requires brokers to execute orders at the
best available market price. The 1992 Stock Brokers Regulations were replaced
by the SEBI (Stock Brokers) Regulations, 2026 in January 2026; read the new
text for the current wording. Algo orders also fall under the retail algo
framework (`order-types-venues`).

## What to record

1. A written execution policy: the factors and their weights, venues and
   why, routing logic, how client instructions are handled.
2. Evidence of reviews: at least quarterly in the US, by security and order
   type, compared with other markets; regular monitoring in the EU.
3. TCA results (implementation shortfall, arrival slippage, fill rates) per
   broker, algo and venue, with what changed as a result.
4. Conflicts: rebates, payment for order flow, affiliated venues, and how
   they are controlled.
5. For bots and algos: versioned parameters, kill-switch tests, and logs
   that tie every child order to its parent and to the decision.
