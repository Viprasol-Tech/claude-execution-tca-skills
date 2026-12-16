<div align="center">

<img src=".github/social-preview.png" alt="Claude Execution and TCA Skills: trade big orders for less." width="100%">

# Claude Trade Execution Skills: VWAP, TWAP, Slippage and TCA

Claude Code skills for trade execution and transaction cost analysis.

**TWAP, VWAP, POV and Almgren–Chriss schedules · market impact · implementation shortfall and slippage · order types and venue rules · smart order routing · best execution**<br>
"Beat VWAP" and still lost 40 bps? These skills measure what your trades really cost and plan the next ones better.

[![Stars](https://img.shields.io/github/stars/Viprasol-Tech/claude-execution-tca-skills?style=for-the-badge&logo=github&color=d9ae58)](https://github.com/Viprasol-Tech/claude-execution-tca-skills/stargazers)
[![License: MIT](https://img.shields.io/badge/license-MIT-25342f?style=for-the-badge)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude_Code-skills_%2B_plugin-d97757?style=for-the-badge)](https://code.claude.com/docs/en/skills)
[![Skills](https://img.shields.io/badge/skills-6-765820?style=for-the-badge)](#-whats-inside)
[![CI](https://img.shields.io/github/actions/workflow/status/Viprasol-Tech/claude-execution-tca-skills/ci.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/Viprasol-Tech/claude-execution-tca-skills/actions/workflows/ci.yml)

[Quick start](#-quick-start) · [What's inside](#-whats-inside) · [Examples](#-just-ask) · [Scripts](#-bundled-scripts) · [Questions](#-questions-people-ask) · [Changelog](CHANGELOG.md)

</div>

---

## 💬 Just ask

Install once, then talk to Claude Code normally. The right skill loads by itself.

```text
> Here are my fills for yesterday's buy. What did it really cost, and where did the money go?
> Plan a VWAP for 220,000 shares capped at 10% of volume.
> How much impact should I expect selling 3% of ADV in this stock?
> Add a TWAP executor to my bot that never double-fills on timeouts.
> Which order types and cut-offs do I need to trade the Nasdaq close?
> Write our best-execution policy and quarterly review checklist.
```

## 📦 What's inside

| Skill | What it does |
| --- | --- |
| 🧭 **`execution-algos`** | TWAP, VWAP, POV, implementation shortfall and close algos, **Almgren–Chriss trajectories**, icebergs, anti-gaming. Ships a **child-order scheduler**. |
| 📉 **`market-impact`** | The **square-root / power law** and what the evidence really says (exponent 0.6 in US equities), temporary vs permanent impact, pre-trade estimates. |
| 🧾 **`tca-slippage`** | **Implementation shortfall** (delay, trading, opportunity, fees), arrival and VWAP slippage, markouts, SEC Rule 605 spreads. Ships a **TCA calculator**. |
| 🏛️ **`order-types-venues`** | Order types and time in force, **US auction cut-offs**, LULD, tick sizes (half-penny **postponed to Nov 2027**), CME and Binance self-trade prevention, NSE freeze quantities. |
| 🔀 **`smart-order-routing`** | Fee-adjusted routing, maker-taker vs inverted venues, latency, and **idempotent orders that never double-fill**. |
| ⚖️ **`best-execution`** | FINRA 5310, Rules 605/606, MiFID II after the RTS 27/28 removal, the UK and India, and what to document. |

Facts come from the original papers (Almgren & Chriss 2000, Almgren et al. 2005,
Tóth et al. 2011, Perold 1988), regulator rule text (eCFR, FINRA, EUR-Lex,
SEC releases, NSE and SEBI circulars) and exchange documentation, checked
7 December 2026 and linked in every skill's `reference.md`. Models are
planning aids; nothing here is financial or legal advice.

## ⚡ Quick start

**Option A: Claude Code plugin (recommended)**

```bash
claude plugin marketplace add Viprasol-Tech/claude-execution-tca-skills
claude plugin install execution-desk@claude-execution-tca-skills
```

Skills are then available as `/execution-desk:<skill>` and load
automatically when your request matches.

Want every Viprasol plugin? Add the [Viprasol marketplace](https://github.com/Viprasol-Tech/claude-plugins) once:
`claude plugin marketplace add Viprasol-Tech/claude-plugins`, then
`claude plugin install <plugin>@viprasol`.

**Option B: the open `skills` installer** ([skills.sh](https://skills.sh), needs Node.js)

```bash
npx skills add Viprasol-Tech/claude-execution-tca-skills --agent claude-code
```

Choose all skills when it asks: some of them share a script.

**Option C: installer** (copies the skills to `~/.claude/skills`, replacing
any existing skills with the same names)

```bash
git clone https://github.com/Viprasol-Tech/claude-execution-tca-skills
cd claude-execution-tca-skills
bash install.sh                                        # macOS / Linux
powershell -ExecutionPolicy Bypass -File install.ps1   # Windows
```

The scripts need only Python 3.10+, make no network calls and never place orders.

## 🧰 Bundled scripts

**`tca.py`** - what a parent order really cost. Given this order and its fills:

```json
{"side": "buy", "quantity": 50000, "decision_price": 100.00, "arrival_price": 100.08,
 "end_price": 101.00, "market_vwap": 100.29, "market_volume": 400000}
```

```csv
time,price,qty,fee
09:45:10,100.12,8000,2.40
10:15:32,100.21,9000,2.70
11:02:47,100.30,8000,2.40
12:31:05,100.26,7000,2.10
14:10:44,100.41,8000,2.40
```

```text
$ python tca.py order.json fills.csv
buy 50000: filled 40000 (80.0%)
average fill price      100.2588
cost (positive = worse than the decision price)
  delay                          3,200.00       6.40 bps
  trading                        7,150.00      14.30 bps
  opportunity                   10,000.00      20.00 bps
  fees                              12.00       0.02 bps
  implementation_shortfall      20,362.00      40.72 bps
slippage vs arrival        17.86 bps
slippage vs VWAP           -3.12 bps
participation           10.0% of market volume
note: VWAP slippage is a weak benchmark: your own volume moves the market VWAP toward your price
note: 10000 unfilled: opportunity cost uses end_price 101.0
```

The order beat the market VWAP by 3 bps and still cost 40.7 bps against the
decision price: the price ran away before and during the order, and a fifth
of it never filled.

**`exec_schedule.py`** - child-order plans. A VWAP capped at 10% of expected volume
cannot finish 220,000 shares in one day, and says so (exit code 1):

```text
$ python exec_schedule.py vwap --qty 220000 --profile profile.csv --lot 100 --adv 2000000 --max-pov 0.1
     09:30            35,000    10.0% of expected volume
     10:00            22,500    10.0% of expected volume
     11:00            17,500    10.0% of expected volume
     12:00            15,000    10.0% of expected volume
     13:00            15,000    10.0% of expected volume
     14:00            20,000    10.0% of expected volume
     15:00            30,000    10.0% of expected volume
     15:30            45,000    10.0% of expected volume
NOT FINISHED: 20,000 left within the limits; extend the window or raise the rate
```

The Almgren–Chriss trajectory for the paper's own worked example (1M shares over
5 days, risk aversion 1e-6): front-loaded, kappa about 0.6 per day:

```text
$ python exec_schedule.py ac --qty 1000000 --slices 5 --tau 1 --sigma 0.95 --eta 2.5e-6 --gamma 2.5e-7 --lam 1e-6 --eps 0.0625
   1  trade          458,044   left          541,956
   2  trade          252,101   left          289,854
   3  trade          141,957   left          147,897
   4  trade           85,756   left           62,142
   5  trade           62,142   left                0
kappa 0.607076   expected cost 911,226.99   std dev 603,430.67  (price units x shares)
```

## ❓ Questions people ask

### Can I reuse a Binance newClientOrderId after the first order fills?

Yes, on Binance spot. A `newClientOrderId` must be unique among open orders only, so once an order has filled, another order with the same ID is accepted. A client order ID is a lookup key, not an idempotency guarantee. Query by it before any resend, or the same ID is accepted and you trade twice.
[More on this](plugins/execution-desk/skills/order-types-venues/SKILL.md)

### What does Binance error -1007 mean, and should I resend the order?

Error -1007 (timeout) means the order status is unknown, not that it failed. Binance also says an HTTP 5XX must not be treated as a failure. Query the order by its client order ID, or check the user-data stream and recent trades, and resend only when the exchange confirms the order does not exist.
[More on this](plugins/execution-desk/skills/smart-order-routing/SKILL.md)

### What is the NSE freeze quantity for NIFTY and BANKNIFTY orders from October 2026?

From 5 October 2026 (NSE circular NSE/FAOP/76693), the freeze quantity is NIFTY 3,510, BANKNIFTY 1,440, FINNIFTY 3,240, MIDCPNIFTY 5,760 and NIFTYNXT50 1,125. It is the largest single order, and bigger orders are rejected, not partly filled. Slice under it and check for newer circulars.
[More on this](plugins/execution-desk/skills/order-types-venues/SKILL.md)

### Has the SEC half-penny tick size rule taken effect yet?

No. As of December 2026, the $0.01 tick and the 30-mil ($0.003) access-fee cap still apply. The SEC's 2024 amendments are postponed to the first business day of November 2027. They add a half-penny tick for stocks with a time-weighted average quoted spread of $0.015 or less, and a 10-mil cap.
[More on this](plugins/execution-desk/skills/order-types-venues/SKILL.md)

Answers come from the linked skills, checked in November and December 2026. Rules, fees and limits change, so confirm one before you rely on it.

## 🗂️ Repository layout

```text
.claude-plugin/marketplace.json          marketplace manifest
plugins/execution-desk/
  .claude-plugin/plugin.json             plugin manifest
  skills/<skill>/SKILL.md                one folder per skill
  skills/<skill>/reference.md            sources
  skills/execution-algos/scripts/exec_schedule.py
  skills/tca-slippage/scripts/tca.py
tests/validate_repo.py                   CI: manifests, frontmatter, links, scripts
```

## ⚠️ Disclaimer

Impact models and schedules are estimates with wide error bars; real costs
depend on the market, the day and your own information leakage. Rules, fees
and cut-off times change: check the venue and regulator before relying on a
number. Not financial or legal advice.

## 🤝 Contributing

Corrections that cite papers, rule text or exchange docs are the most valuable
contribution. See [CONTRIBUTING.md](CONTRIBUTING.md) and run
`python tests/validate_repo.py` before opening a PR. More free Claude Code
packs from Viprasol:
[claude-youtube-analytics-skills](https://github.com/Viprasol-Tech/claude-youtube-analytics-skills) ·
[claude-mt5-skills](https://github.com/Viprasol-Tech/claude-mt5-skills) ·
[claude-trading-risk-skills](https://github.com/Viprasol-Tech/claude-trading-risk-skills) ·
[claude-backtesting-skills](https://github.com/Viprasol-Tech/claude-backtesting-skills) ·
[claude-broker-api-skills](https://github.com/Viprasol-Tech/claude-broker-api-skills) ·
[claude-trading-skills](https://github.com/Viprasol-Tech/claude-trading-skills) ·
[claude-crypto-bot-skills](https://github.com/Viprasol-Tech/claude-crypto-bot-skills) ·
[claude-freqtrade-skills](https://github.com/Viprasol-Tech/claude-freqtrade-skills) ·
[claude-options-trading-skills](https://github.com/Viprasol-Tech/claude-options-trading-skills) ·
[claude-market-data-skills](https://github.com/Viprasol-Tech/claude-market-data-skills) ·
[claude-ml-trading-skills](https://github.com/Viprasol-Tech/claude-ml-trading-skills) ·
[claude-ai-trading-agent-skills](https://github.com/Viprasol-Tech/claude-ai-trading-agent-skills) ·
[claude-tradingview-automation-skills](https://github.com/Viprasol-Tech/claude-tradingview-automation-skills) ·
[claude-prediction-market-skills](https://github.com/Viprasol-Tech/claude-prediction-market-skills) ·
[claude-prop-firm-skills](https://github.com/Viprasol-Tech/claude-prop-firm-skills) ·
[claude-fintech-skills](https://github.com/Viprasol-Tech/claude-fintech-skills) ·
[claude-india-stack-skills](https://github.com/Viprasol-Tech/claude-india-stack-skills) ·
[claude-voice-agent-skills](https://github.com/Viprasol-Tech/claude-voice-agent-skills) ·
[claude-telegram-bot-skills](https://github.com/Viprasol-Tech/claude-telegram-bot-skills) ·
[claude-whatsapp-business-skills](https://github.com/Viprasol-Tech/claude-whatsapp-business-skills) ·
[claude-discord-bot-skills](https://github.com/Viprasol-Tech/claude-discord-bot-skills) ·
[claude-video-editing-skills](https://github.com/Viprasol-Tech/claude-video-editing-skills) ·
[claude-audio-editing-skills](https://github.com/Viprasol-Tech/claude-audio-editing-skills).

## 📬 Contact — Viprasol Tech Private Limited

Need execution algorithms, a TCA pipeline or a full trading system built? We build them.

- 🌐 Website: [viprasol.com](https://viprasol.com)
- ✉️ Email: [support@viprasol.com](mailto:support@viprasol.com)
- 💬 Telegram: [t.me/viprasol_help](https://t.me/viprasol_help) · 📱 WhatsApp: +91 96336 52112
- 🐙 GitHub: [@Viprasol-Tech](https://github.com/Viprasol-Tech) · 💼 [LinkedIn](https://www.linkedin.com/in/viprasol/) · 𝕏 [@viprasol](https://twitter.com/viprasol)

## License

[MIT](LICENSE) © 2026 Viprasol Tech Private Limited
