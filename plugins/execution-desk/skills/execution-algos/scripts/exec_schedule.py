#!/usr/bin/env python3
"""Plan child orders for a parent order: TWAP, VWAP, POV, Almgren-Chriss, and a pre-trade impact estimate.

Part of claude-execution-tca-skills by Viprasol Tech Private Limited.

Usage:
  python exec_schedule.py twap --qty 10000 --slices 13 --lot 100
  python exec_schedule.py vwap --qty 10000 --profile profile.csv --lot 100 --adv 2000000 --max-pov 0.1
  python exec_schedule.py pov  --qty 50000 --rate 0.08 --profile profile.csv --adv 2000000
  python exec_schedule.py ac   --qty 100000 --slices 10 --tau 1 --sigma 0.95 --eta 2.5e-6 --gamma 2.5e-7 --lam 1e-6
  python exec_schedule.py impact --qty 50000 --adv 2000000 --daily-vol 0.02 --price 100 --y 1.0
  python exec_schedule.py --self-test

profile.csv: one row per bucket with a label and that bucket's share of the day's
volume (any positive weights; they are normalised): `bucket,weight`.

- twap/vwap split the quantity exactly (child sizes are multiples of --lot, the
  rounding remainder goes to the largest buckets) and, with --adv and --max-pov,
  cap each bucket at max-pov x expected bucket volume and push the excess later.
- pov sends rate x expected bucket volume per bucket until done.
- ac is the Almgren & Chriss (2000) discrete trajectory: holdings
  x_j = X sinh(kappa (T - t_j)) / sinh(kappa T), with kappa from
  cosh(kappa tau) = 1 + lam sigma^2 tau^2 / (2 eta_tilde), eta_tilde = eta - gamma tau / 2;
  expected cost E = gamma X^2 / 2 + eps sum|n_j| + (eta_tilde / tau) sum n_j^2 and
  variance V = sigma^2 tau sum x_j^2. sigma is price volatility per sqrt(time unit) in
  price units, eta and gamma are impact coefficients in price per share (per share per
  time unit for eta), all in the same units as tau.
- impact is the power-law ("square-root") rule: cost ~= Y x daily_vol x (Q / ADV)^delta,
  with Y "of order unity" (Toth et al. 2011) and delta 0.5 by default; studies find
  0.4-0.7 (Almgren et al. 2005 estimated 0.6). Calibrate Y and delta on your own fills.

These are planning aids with textbook models, not predictions. Exit codes: 0 ok, 1 the
plan cannot finish within the limits given, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import io
import itertools
import math
import random
import sys
from decimal import Decimal, InvalidOperation


def positive(x, name) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number") from None
    if not math.isfinite(v) or v <= 0:
        raise ValueError(f"{name} must be a finite number greater than 0")
    return v


def as_dec(x) -> Decimal:
    try:
        return Decimal(str(x))
    except InvalidOperation:
        raise ValueError(f"{x!r} is not a number") from None


def lots(qty: float, lot: float) -> int:
    n = as_dec(qty) / as_dec(lot)
    if n != n.to_integral_value():
        raise ValueError(f"quantity {qty} is not a whole number of lots of {lot}")
    return int(n)


def lot_places(lot) -> int:
    return max(0, -as_dec(lot).normalize().as_tuple().exponent)


def amount(n_lots: int, lot) -> str:
    """n lots as an exact, comma-grouped quantity with the lot's decimal places."""
    return f"{Decimal(n_lots) * as_dec(lot):,.{lot_places(lot)}f}"


def nonneg(x, name) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number") from None
    if not math.isfinite(v) or v < 0:
        raise ValueError(f"{name} must be a finite number, 0 or more")
    return v


def split_exact(total_lots: int, weights: list[float]) -> list[int]:
    """Largest-remainder rounding: integer lots per bucket summing exactly to total_lots."""
    s = sum(weights)
    raw = [total_lots * w / s for w in weights]
    base = [math.floor(r) for r in raw]
    left = total_lots - sum(base)
    order = sorted(range(len(raw)), key=lambda i: (raw[i] - base[i], weights[i]), reverse=True)
    for i in order[:left]:
        base[i] += 1
    return base


def load_profile(text: str) -> list[tuple[str, float]]:
    rows = [r for r in csv.reader(io.StringIO(text.lstrip("﻿"))) if r and any(c.strip() for c in r)]
    if rows and (len(rows[0]) < 2 or not _is_num(rows[0][1])):
        rows = rows[1:]                                  # header: the weight column is not a number
    out = []
    for r in rows:
        if len(r) < 2:
            raise ValueError("profile rows need a bucket label and a weight")
        out.append((r[0].strip(), positive(r[1], f"weight for {r[0].strip()!r}")))
    if not out:
        raise ValueError("profile is empty")
    return out


def _is_num(s: str) -> bool:
    try:
        float(s)
    except ValueError:
        return False
    return True


def cap_by_pov(child: list[int], expected: list[float], max_pov: float, lot: float) -> tuple[list[int], int]:
    """Cap each bucket at max_pov x expected volume (in lots); carry the excess forward. Returns (plan, left)."""
    if not 0 < max_pov <= 1:
        raise ValueError("max-pov must be in (0, 1], e.g. 0.1 for 10% of volume")
    out, carry = [], 0
    for c, vol in zip(child, expected):
        want = c + carry
        cap = math.floor(max_pov * vol / lot + 1e-9)
        take = min(want, cap)
        out.append(take)
        carry = want - take
    return out, carry


def twap(qty: float, slices: int, lot: float, jitter: float = 0.0, seed: int | None = None) -> list[int]:
    if slices < 1:
        raise ValueError("slices must be at least 1")
    weights = [1.0] * slices
    if jitter:
        if not 0 <= jitter < 1:
            raise ValueError("jitter must be in [0, 1)")
        rng = random.Random(seed)
        weights = [1 + rng.uniform(-jitter, jitter) for _ in range(slices)]
    return split_exact(lots(qty, lot), weights)


def pov(qty: float, rate: float, expected: list[float], lot: float) -> tuple[list[int], int]:
    if not 0 < rate <= 1:
        raise ValueError("rate must be in (0, 1]")
    need, out = lots(qty, lot), []
    for vol in expected:
        take = min(need, math.floor(rate * vol / lot + 1e-9))
        out.append(take)
        need -= take
    return out, need


def almgren_chriss(X: float, N: int, tau: float, sigma: float, eta: float, gamma: float, lam: float,
                   eps: float = 0.0) -> dict:
    if N < 1:
        raise ValueError("slices must be at least 1")
    for name, v in (("gamma", gamma), ("lam", lam), ("eps", eps)):
        if not math.isfinite(v) or v < 0:
            raise ValueError(f"{name} must be a finite number, 0 or more")
    eta_t = eta - gamma * tau / 2
    if eta_t <= 0:
        raise ValueError("eta - gamma*tau/2 must be positive (temporary impact too small for this gamma and tau)")
    T = N * tau
    # cosh(k tau) = 1 + lam sigma^2 tau^2 / (2 eta_t)  <=>  k = 2 asinh(sqrt(lam sigma^2 tau^2 / (4 eta_t))) / tau
    kappa = 2 * math.asinh(math.sqrt(lam * sigma ** 2 * tau ** 2 / (4 * eta_t))) / tau
    if kappa * T < 1e-12:
        x = [X * (1 - j / N) for j in range(N + 1)]          # risk-neutral limit: straight line (TWAP)
        kappa = 0.0
    else:
        if kappa * T > 700:
            raise ValueError("kappa*T is too large (extreme risk aversion): reduce lam or the horizon")
        x = [X * math.sinh(kappa * (T - j * tau)) / math.sinh(kappa * T) for j in range(N + 1)]
    n = [x[j - 1] - x[j] for j in range(1, N + 1)]
    cost = gamma * X ** 2 / 2 + eps * sum(abs(v) for v in n) + eta_t / tau * sum(v * v for v in n)
    var = sigma ** 2 * tau * sum(v * v for v in x[1:])
    return {"holdings": x, "trades": n, "kappa": kappa, "expected_cost": cost, "variance": var}


def sqrt_impact_bps(qty: float, adv: float, daily_vol: float, y: float, delta: float = 0.5) -> float:
    return y * daily_vol * (qty / adv) ** delta * 1e4


def self_test() -> None:
    t = twap(10000, 13, 100)
    assert sum(t) == 100 and max(t) - min(t) <= 1
    tj = twap(10000, 13, 100, jitter=0.3, seed=7)
    assert sum(tj) == 100 and tj != t and tj == twap(10000, 13, 100, jitter=0.3, seed=7)
    try:
        twap(1050, 3, 100)
    except ValueError:
        pass
    else:
        raise AssertionError("odd lot accepted")
    prof = load_profile("bucket,weight\n09:30,12\n10:00,8\n12:00,4\n15:30,16\n")
    w = [p[1] for p in prof]
    v = split_exact(100, w)
    assert v == [30, 20, 10, 40] and sum(split_exact(97, w)) == 97
    expected = [2_000_000 * x / sum(w) for x in w]
    capped, left = cap_by_pov([lots(500_000, 100) * x // 40 for x in (12, 8, 4, 16)], expected, 0.1, 100)
    assert left > 0 and all(c * 100 <= 0.1 * e + 1e-6 for c, e in zip(capped, expected))
    p, need = pov(50_000, 0.08, expected, 100)
    assert need == 0 and sum(p) == 500 and all(c * 100 <= 0.08 * e + 1e-6 for c, e in zip(p, expected))
    # Almgren-Chriss: endpoints, monotone, front-loaded with risk aversion, TWAP when lam = 0
    ac = almgren_chriss(1e6, 5, 1, 0.95, 2.5e-6, 2.5e-7, 2e-6)
    hx = ac["holdings"]
    assert abs(hx[0] - 1e6) < 1e-6 and abs(hx[-1]) < 1e-6 and all(a >= b for a, b in itertools.pairwise(hx))
    assert ac["trades"][0] > ac["trades"][-1]
    flat = almgren_chriss(1e6, 5, 1, 0.95, 2.5e-6, 2.5e-7, 0)
    assert all(abs(n - 2e5) < 1e-6 for n in flat["trades"])
    tiny = almgren_chriss(1e6, 5, 1, 0.95, 2.5e-6, 2.5e-7, 1e-15)
    assert all(abs(a - b) < 1 for a, b in zip(tiny["holdings"], flat["holdings"]))
    # more risk aversion: higher expected cost, lower variance (the efficient frontier)
    assert ac["expected_cost"] > flat["expected_cost"] and ac["variance"] < flat["variance"]
    # TWAP expected cost: gamma X^2/2 + (eta - gamma tau/2)/tau * N * (X/N)^2
    assert abs(flat["expected_cost"] - (2.5e-7 * 1e12 / 2 + (2.5e-6 - 1.25e-7) * 5 * (2e5) ** 2)) < 1e-3
    assert abs(sqrt_impact_bps(50_000, 2_000_000, 0.02, 1.0) - 31.6227766) < 1e-6
    # fractional lots stay exact and print with the lot's decimals
    assert lots(1.5, 0.001) == 1500 and lots(12345678.901, 0.001) == 12345678901
    assert amount(150, "0.001") == "0.150" and amount(4115226300, "0.001") == "4,115,226.300"
    assert sum(twap(1.5, 10, 0.001)) == 1500
    for bad in (-0.1, 0, 1.5):
        try:
            cap_by_pov([1], [100.0], bad, 1)
        except ValueError:
            pass
        else:
            raise AssertionError(f"max_pov {bad} accepted")
    # a profile without a header keeps its first row; one with a header drops it
    assert len(load_profile("09:30,12,open\n10:00,8,mid\n")) == 2
    assert len(load_profile("bucket,weight,note\n09:30,12,open\n")) == 1
    # AC edge cases: vanishing risk aversion falls back to TWAP; bad inputs rejected before maths
    for tiny_lam in (1e-30, 1e-300, 5e-324):
        tr = almgren_chriss(1e6, 5, 1, 0.95, 2.5e-6, 2.5e-7, tiny_lam)["trades"]
        assert all(abs(v - 2e5) < 1e-3 for v in tr), tr
    for kw in ({"gamma": float("nan")}, {"lam": -1e-6}, {"eps": float("inf")}):
        args = {"gamma": 2.5e-7, "lam": 1e-6, "eps": 0.0} | kw
        try:
            almgren_chriss(1e6, 5, 1, 0.95, 2.5e-6, args["gamma"], args["lam"], args["eps"])
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {kw}")
    assert sqrt_impact_bps(50_000, 2_000_000, 0.02, 1.0, 0.6) < sqrt_impact_bps(50_000, 2_000_000, 0.02, 1.0)
    # Almgren & Chriss (2000) section 3.4 worked example: lam = 1e-6 gives kappa ~ 0.6/day, kappa*T ~ 3
    ex = almgren_chriss(1e6, 5, 1, 0.95, 2.5e-6, 2.5e-7, 1e-6, eps=0.0625)
    assert abs(ex["kappa"] - 0.607) < 0.001 and abs(ex["kappa"] * 5 - 3.04) < 0.01, ex["kappa"]
    # closed-form expected cost (their eq. 20) equals the sum formula for the same trajectory
    k, tau, T, X, et = ex["kappa"], 1.0, 5.0, 1e6, 2.5e-6 - 1.25e-7
    closed = (2.5e-7 * X ** 2 / 2 + 0.0625 * X + et * X ** 2 * math.tanh(k * tau / 2)
              * (tau * math.sinh(2 * k * T) + 2 * T * math.sinh(k * tau)) / (2 * tau ** 2 * math.sinh(k * T) ** 2))
    assert abs(closed - ex["expected_cost"]) / closed < 1e-9, (closed, ex["expected_cost"])
    closed_v = (0.5 * 0.95 ** 2 * X ** 2 * (tau * math.sinh(k * T) * math.cosh(k * (T - tau)) - T * math.sinh(k * tau))
                / (math.sinh(k * T) ** 2 * math.sinh(k * tau)))
    assert abs(closed_v - ex["variance"]) / closed_v < 1e-9, (closed_v, ex["variance"])
    for bad in ("a,b\n", "bucket,weight\nx,-1\n", ""):
        try:
            load_profile(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted profile {bad!r}")
    print("exec_schedule self-test passed")


def print_plan(labels, plan, lot, expected=None) -> None:
    for lab, c, e in zip(labels, plan, expected or [None] * len(plan)):
        share = f"   {c * float(lot) / e:6.1%} of expected volume" if e else ""
        print(f"{lab:>10}  {amount(c, lot):>16}{share}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Child-order schedules and pre-trade impact")
    ap.add_argument("--self-test", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("twap", "vwap", "pov"):
        s = sub.add_parser(name)
        s.add_argument("--qty", required=True)
        s.add_argument("--lot", default="1", help="lot or step size, e.g. 100 shares or 0.001 BTC")
        if name == "twap":
            s.add_argument("--slices", type=int, required=True)
            s.add_argument("--jitter", type=float, default=0.0, help="randomise slice sizes by up to +/- this share")
            s.add_argument("--seed", type=int)
        else:
            s.add_argument("--profile", required=True)
            s.add_argument("--adv", required=name == "pov", help="expected volume for the whole profile period")
        if name == "vwap":
            s.add_argument("--max-pov", type=float)
        if name == "pov":
            s.add_argument("--rate", type=float, required=True)
    a_ = sub.add_parser("ac")
    for k in ("qty", "tau", "sigma", "eta", "gamma", "lam"):
        a_.add_argument(f"--{k}", required=True)
    a_.add_argument("--slices", type=int, required=True)
    a_.add_argument("--eps", default="0", help="fixed cost per share (e.g. half the spread)")
    im = sub.add_parser("impact")
    for k in ("qty", "adv", "daily-vol"):
        im.add_argument(f"--{k}", required=True, help="daily-vol is a fraction, e.g. 0.02" if k == "daily-vol" else None)
    im.add_argument("--price")
    im.add_argument("--y", default="1.0")
    im.add_argument("--exponent", default="0.5", help="impact exponent delta (0.4-0.7 in studies; 0.5 = square root)")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    try:
        if a.cmd == "twap":
            lot = positive(a.lot, "lot")
            plan = twap(positive(a.qty, "qty"), a.slices, lot, a.jitter, a.seed)
            print_plan([str(i + 1) for i in range(len(plan))], plan, a.lot)
        elif a.cmd in ("vwap", "pov"):
            lot = positive(a.lot, "lot")
            with open(a.profile, encoding="utf-8-sig") as fh:
                prof = load_profile(fh.read())
            labels, w = [p[0] for p in prof], [p[1] for p in prof]
            expected = [positive(a.adv, "adv") * x / sum(w) for x in w] if a.adv else None
            qty = positive(a.qty, "qty")
            if a.cmd == "vwap":
                plan, left = split_exact(lots(qty, lot), w), 0
                if a.max_pov is not None:
                    if not expected:
                        raise ValueError("--max-pov needs --adv")
                    plan, left = cap_by_pov(plan, expected, a.max_pov, lot)
            else:
                plan, left = pov(qty, a.rate, expected, lot)
            print_plan(labels, plan, a.lot, expected)
            if left:
                print(f"NOT FINISHED: {amount(left, a.lot)} left within the limits; extend the window or raise the rate")
                return 1
        elif a.cmd == "ac":
            X = positive(a.qty, "qty")
            r = almgren_chriss(X, a.slices, positive(a.tau, "tau"), positive(a.sigma, "sigma"),
                               positive(a.eta, "eta"), nonneg(a.gamma, "gamma"), nonneg(a.lam, "lam"),
                               nonneg(a.eps, "eps"))
            dp = 0 if X >= 1000 else 6
            for j, (h, n) in enumerate(zip(r["holdings"][1:], r["trades"]), 1):
                print(f"{j:>4}  trade {n:>16,.{dp}f}   left {h:>16,.{dp}f}")
            print(f"kappa {r['kappa']:.6g}   expected cost {r['expected_cost']:,.2f}   "
                  f"std dev {math.sqrt(r['variance']):,.2f}  (price units x shares)")
        elif a.cmd == "impact":
            q, adv, vol = positive(a.qty, "qty"), positive(a.adv, "adv"), positive(a.daily_vol, "daily-vol")
            if vol > 0.5:
                raise ValueError(f"daily-vol {vol:g} looks like a percentage: give a fraction, e.g. 0.02 for 2%")
            delta = positive(a.exponent, "exponent")
            if delta > 1:
                raise ValueError("exponent above 1 is not a concave impact law")
            bps = sqrt_impact_bps(q, adv, vol, positive(a.y, "y"), delta)
            print(f"order is {q / adv:.2%} of ADV; impact estimate {bps:.1f} bps (Y={a.y}, exponent {delta:g})")
            if a.price:
                print(f"about {bps / 1e4 * positive(a.price, 'price') * q:,.2f} in price currency")
            if q / adv > 0.1:
                print("note: above about 10% of ADV the estimate is rough; consider spreading over several days")
        else:
            ap.print_help()
            return 2
    except (OSError, ValueError, UnicodeDecodeError, OverflowError, ZeroDivisionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
