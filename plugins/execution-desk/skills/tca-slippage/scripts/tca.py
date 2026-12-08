#!/usr/bin/env python3
"""Transaction cost analysis for one parent order: implementation shortfall and slippage.

Part of claude-execution-tca-skills by Viprasol Tech Private Limited.

Usage:
  python tca.py order.json fills.csv
  python tca.py order.json fills.csv --json
  python tca.py --self-test

order.json:
  {"side": "buy", "quantity": 10000, "decision_price": 100.00, "arrival_price": 100.05,
   "end_price": 100.40, "market_vwap": 100.18, "market_volume": 250000}
  side, quantity and decision_price are required. arrival_price defaults to
  decision_price (no delay cost); end_price is needed when part of the order did
  not fill (opportunity cost); market_vwap and market_volume are optional
  benchmarks for the same interval.

fills.csv (header required; fee optional, in the price currency):
  time,price,qty,fee
  09:31:02,100.06,1200,0.60

Decomposition (Perold 1988, as used in Kissell's and Johnson's texts), with
s = +1 for buys and -1 for sells, so a positive number is always a cost:
  delay       = s * filled   * (arrival - decision)
  trading     = s * sum(q_i  * (p_i - arrival))
  opportunity = s * unfilled * (end - decision)
  fees        = sum(fee)
  shortfall   = delay + trading + opportunity + fees
Basis points are relative to the paper portfolio (quantity x decision price).
Arrival and VWAP slippage use the filled quantity and average fill price.
Exact decimal arithmetic. Exit codes: 0 ok, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from decimal import Decimal, InvalidOperation

BP = Decimal(10000)


def dec(v, name: str, positive: bool | None = True) -> Decimal:
    """positive=True: > 0; positive=False: >= 0; positive=None: any finite number (fees, where rebates are < 0)."""
    if isinstance(v, bool) or v is None:
        raise ValueError(f"{name} is required and must be a number")
    if isinstance(v, str):
        s = v.strip()
        if "," in s:
            raise ValueError(f"{name} {v!r}: use '.' as the decimal separator and no thousands separators")
        v = s
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise ValueError(f"{name} {v!r} is not a number") from None
    if not d.is_finite():
        raise ValueError(f"{name} must be finite")
    if positive and d <= 0:
        raise ValueError(f"{name} must be greater than 0")
    if positive is False and d < 0:
        raise ValueError(f"{name} cannot be negative")
    return d


def load_order(obj) -> dict:
    if not isinstance(obj, dict):
        raise TypeError("order must be a JSON object")
    side = str(obj.get("side", "")).lower()
    if side not in ("buy", "sell"):
        raise ValueError("side must be 'buy' or 'sell'")
    order = {"side": side, "quantity": dec(obj.get("quantity"), "quantity"),
             "decision_price": dec(obj.get("decision_price"), "decision_price")}
    order["arrival_price"] = (dec(obj["arrival_price"], "arrival_price") if obj.get("arrival_price") is not None
                              else order["decision_price"])
    for key in ("end_price", "market_vwap", "market_volume"):
        order[key] = dec(obj[key], key) if obj.get(key) is not None else None
    return order


def load_fills(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    names = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    if not {"price", "qty"} <= set(names):
        raise ValueError("fills.csv needs a header with at least price and qty (time and fee are optional)")
    dupes = sorted({n for n in names if n and names.count(n) > 1})
    if dupes:
        raise ValueError(f"fills.csv has duplicate columns: {', '.join(dupes)}")
    fills = []
    for i, raw in enumerate(reader, 2):
        if raw.get(None):
            raise ValueError(f"line {i}: more values than header columns")
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k is not None}
        if not any(r.values()):
            continue
        fee = r.get("fee", "")
        fills.append({"time": r.get("time", ""), "price": dec(r["price"], f"line {i} price"),
                      "qty": dec(r["qty"], f"line {i} qty"),
                      "fee": dec(fee, f"line {i} fee", positive=None) if fee else Decimal(0)})
    return fills


def analyse(order: dict, fills: list[dict]) -> dict:
    s = 1 if order["side"] == "buy" else -1
    q_total, decision, arrival = order["quantity"], order["decision_price"], order["arrival_price"]
    filled = sum((f["qty"] for f in fills), Decimal(0))
    if filled > q_total:
        raise ValueError(f"fills total {filled} is more than the order quantity {q_total}")
    unfilled = q_total - filled
    notional_paper = q_total * decision
    fees = sum((f["fee"] for f in fills), Decimal(0))
    delay = s * filled * (arrival - decision)
    trading = s * sum((f["qty"] * (f["price"] - arrival) for f in fills), Decimal(0))
    notes = []
    if unfilled and order["end_price"] is None:
        raise ValueError(f"{unfilled} did not fill: give end_price (the price when the order ended) "
                         "to measure opportunity cost")
    opportunity = s * unfilled * (order["end_price"] - decision) if unfilled else Decimal(0)
    shortfall = delay + trading + opportunity + fees
    out = {"side": order["side"], "quantity": q_total, "filled": filled, "fill_rate": filled / q_total,
           "costs": {"delay": delay, "trading": trading, "opportunity": opportunity, "fees": fees,
                     "implementation_shortfall": shortfall},
           "bps": {k: v / notional_paper * BP for k, v in
                   (("delay", delay), ("trading", trading), ("opportunity", opportunity), ("fees", fees),
                    ("implementation_shortfall", shortfall))},
           "notes": notes}
    if filled:
        avg = sum((f["qty"] * f["price"] for f in fills), Decimal(0)) / filled
        out["average_price"] = avg
        out["arrival_slippage_bps"] = s * (avg - arrival) / arrival * BP
        if order["market_vwap"] is not None:
            out["vwap_slippage_bps"] = s * (avg - order["market_vwap"]) / order["market_vwap"] * BP
            notes.append("VWAP slippage is a weak benchmark: your own volume moves the market VWAP toward your price")
        if order["market_volume"] is not None:
            out["participation"] = filled / order["market_volume"]
            if out["participation"] > Decimal("0.2"):
                notes.append("participation above 20% of market volume: expect your trades to have moved the price")
    if unfilled:
        notes.append(f"{unfilled} unfilled: opportunity cost uses end_price {order['end_price']}")
    if fees < 0:
        notes.append("fees are negative overall: net rebates reduce the shortfall")
    return out


def fmt(d: Decimal, places: int = 2) -> str:
    return f"{d:,.{places}f}"


def report(r: dict) -> str:
    lines = [f"{r['side']} {r['quantity']}: filled {r['filled']} ({fmt(r['fill_rate'] * 100, 1)}%)"]
    if "average_price" in r:
        lines.append(f"average fill price      {fmt(r['average_price'], 4)}")
    lines.append("cost (positive = worse than the decision price)")
    for k in ("delay", "trading", "opportunity", "fees", "implementation_shortfall"):
        lines.append(f"  {k:<25}{fmt(r['costs'][k]):>14}   {fmt(r['bps'][k]):>8} bps")
    for k, label in (("arrival_slippage_bps", "slippage vs arrival"), ("vwap_slippage_bps", "slippage vs VWAP")):
        if k in r:
            lines.append(f"{label:<24}{fmt(r[k]):>8} bps")
    if "participation" in r:
        lines.append(f"participation           {fmt(r['participation'] * 100, 1)}% of market volume")
    lines += [f"note: {n}" for n in r["notes"]]
    return "\n".join(lines)


def self_test() -> None:
    order = load_order({"side": "buy", "quantity": 1000, "decision_price": 100, "arrival_price": 100.1,
                        "end_price": 101, "market_vwap": 100.3, "market_volume": 20000})
    fills = load_fills("﻿time,price,qty,fee\n09:31,100.2,400,1\n09:40,100.4,400,1.5\n")
    r = analyse(order, fills)
    c = r["costs"]
    # delay 800*0.1=80; trading 400*0.1+400*0.3=160; opportunity 200*(101-100)=200; fees 2.5
    assert (c["delay"], c["trading"], c["opportunity"], c["fees"]) == (80, 160, 200, Decimal("2.5")), c
    assert c["implementation_shortfall"] == Decimal("442.5")
    # paper-portfolio identity: shortfall = s*sum(q*(p - decision)) + s*unfilled*(end - decision) + fees
    direct = sum(f["qty"] * (f["price"] - 100) for f in fills) + 200 * 1 + Decimal("2.5")
    assert direct == c["implementation_shortfall"]
    assert r["bps"]["implementation_shortfall"] == Decimal("44.25")
    assert r["average_price"] == Decimal("100.3") and r["vwap_slippage_bps"] == 0
    # sell side: selling below the decision price is a cost (positive)
    sell = analyse(load_order({"side": "sell", "quantity": 100, "decision_price": 50}),
                   load_fills("price,qty\n49.5,100\n"))
    assert sell["costs"]["implementation_shortfall"] == 50 and sell["arrival_slippage_bps"] == 100
    # price improvement shows as a negative cost
    better = analyse(load_order({"side": "buy", "quantity": 10, "decision_price": 10}), load_fills("price,qty\n9.9,10\n"))
    assert better["costs"]["implementation_shortfall"] == -1
    for bad in ({"side": "hold", "quantity": 1, "decision_price": 1}, {"side": "buy", "quantity": 0, "decision_price": 1},
                {"side": "buy", "quantity": 1, "decision_price": "1,5"}, {"side": "buy", "quantity": 1,
                                                                         "decision_price": "nan"}, []):
        try:
            load_order(bad)
        except (ValueError, TypeError):
            pass
        else:
            raise AssertionError(f"accepted {bad}")
    rebate = load_fills("price,qty,fee\n100,10,-0.02\n")
    assert rebate[0]["fee"] == Decimal("-0.02")
    r2 = analyse(load_order({"side": "buy", "quantity": 10, "decision_price": 100}), rebate)
    assert r2["costs"]["fees"] == Decimal("-0.02") and any("rebates" in n for n in r2["notes"])
    assert load_fills("price,qty\n") == []                       # header only: no fills, but a valid file
    assert len(load_fills("price,qty,\n1,2,\n")) == 1             # trailing comma everywhere is fine
    for bad_csv in ("price,qty\n-1,5\n", "px,size\n1,1\n", "px,size\n", "price,qty\n100.5,5,extra\n",
                    "price,qty,qty\n1,2,3\n", "price,qty,fee\n1,1,abc\n"):
        try:
            load_fills(bad_csv)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad_csv!r}")
    try:
        analyse(load_order({"side": "buy", "quantity": 5, "decision_price": 1}), load_fills("price,qty\n1,6\n"))
    except ValueError:
        pass
    else:
        raise AssertionError("overfill accepted")
    try:
        analyse(load_order({"side": "buy", "quantity": 5, "decision_price": 1}), load_fills("price,qty\n1,2\n"))
    except ValueError as exc:
        assert "end_price" in str(exc)
    else:
        raise AssertionError("missing end_price accepted")
    assert "44.25 bps" in report(r)
    print("tca self-test passed")


def main() -> int:
    ap = argparse.ArgumentParser(description="Implementation shortfall and slippage for one parent order")
    ap.add_argument("order", nargs="?")
    ap.add_argument("fills", nargs="?")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not (a.order and a.fills):
        ap.error("give order.json and fills.csv, or --self-test")
    try:
        with open(a.order, encoding="utf-8-sig") as fh:
            order = load_order(json.load(fh))
        with open(a.fills, encoding="utf-8-sig", newline="") as fh:
            fills = load_fills(fh.read())
        r = analyse(order, fills)
    except (OSError, ValueError, TypeError, UnicodeDecodeError, KeyError, AttributeError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, default=str, indent=2))
    else:
        print(report(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
