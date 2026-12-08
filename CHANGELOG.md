# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-07

### Added
- `execution-desk` Claude Code plugin with 6 skills: `execution-algos`,
  `market-impact`, `tca-slippage`, `order-types-venues`,
  `smart-order-routing`, `best-execution`.
- `exec_schedule.py`: exact TWAP, VWAP and POV child-order schedules with
  participation caps, Almgren-Chriss trajectories (tested against the paper's
  worked example and closed forms), and power-law impact estimates.
- `tca.py`: implementation shortfall (delay, trading, opportunity, fees),
  arrival and VWAP slippage and participation from a fills CSV, in exact
  decimals.
