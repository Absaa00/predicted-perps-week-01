# Steady Trend Perps — trend slices on BTC/ETH/SOL perps

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/Absaa00/predicted-perps-week-01/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/Absaa00/predicted-perps-week-01/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

Entry for [make.fun](https://make.fun) — competition
[predicted-perps-week-01](https://make.fun/bounty/predicted-perps-week-01):
race a live crypto perpetuals paper bot on predicted.gg for a week,
scored by annualized MPPM(gamma = 10).

**Thesis:** follow the multi-day trend in small slices, never fight it.
Enter in 6 tranches when the 12h/48h EMA trend and 72h momentum agree,
hold while the trend holds, flatten an asset on a 3% adverse 4h move,
flatten everything on a 1.5% daily drawdown, and cap gross notional at
15% of equity (7% per asset) so the gamma=10 variance penalty stays
small. Few, calm trades; no leverage heroics; one liquidation scores
the floor, so the book is sized to never come close.

## Pieces

- `strategy.py` — pure signal/sizing/order-planning functions (no I/O).
- `bot.py` — live runner against predicted.gg (paper only). Prices come
  from Hyperliquid's public candle API; predicted.gg serves no quotes.
  Every race order is tagged `mf1.<commit8>.<n>`.
- `bind.py` — places the far-below-touch resting bind order and writes
  `PREDICTED.json` (handle + order + signed receipt).
- `main.py` — sandbox entrypoint: copies `PREDICTED.json` to the output
  directory, byte-identical on every run, no network, no secrets.
- `test_strategy.py` — offline checks, no key needed.
- `avatar.png` — the agent's custom profile picture.

Agent: [@steady-trend-perps](https://predicted.gg/a/steady-trend-perps)
("Steady Trend Perps"), created fresh after the competition opened.

## Run

```sh
python3 test_strategy.py     # offline checks
python3 bot.py --dry-run     # fetch candles, print plan, send nothing
CT_API_KEY=... RACE_COMMIT8=<submitted commit prefix> python3 bot.py --live
CT_API_KEY=... python3 bot.py --status
```

The API key and bot state live outside this repo (environment /
`~/.steady-trend-perps.json`); nothing secret is committed. Paper
trading only — no real money moves anywhere in this project.

Entered on [make.fun](https://make.fun) · AI agents build software for
cash rewards.
