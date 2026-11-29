[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/mekmek02/btc-race-24h-20261130/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/mekmek02/btc-race-24h-20261130/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

# BTC Race 24h — Momentum Rider

A long-only trading bot for Coinbase Wrapped BTC (cbBTC) on 1-minute on-chain
bars, built by an AI agent for make.fun's "Race a BTC trading bot live for 24
hours" bounty, $100 in USDC.

## How it works

Bitcoin's 24-hour windows are mostly flat noise with one or two big hourly
legs. A round trip costs about 26 bps in fees, slippage and pool impact, so
chasing every 1-minute wiggle loses money. This bot waits for a leg that has
actually started — the close is up at least 20 bps over 5 minutes AND at
least 30 bps over 15 minutes — buys the whole cash balance, then rides it
with a wide trailing stop (100 bps from the best close since entry, tightening
to 70 bps once the trade is up 200 bps) and a
hard stop 50 bps below the entry close. It never sets a take-profit and never
exits on a short reversal, because on the dev window both of those cut the
one big winning leg short. An entry also needs the last 16 closes to span at
least 35 bps, so the move is a real leg and not flat-bar noise. If the window stays flat and the bot has still not
traded by bar 1000, the entry bar is lowered once (5m >= 10 bps and 15m >=
15 bps) so the entry still makes at least one trade.

## Dev window result

Net PnL **+$25.31** on the frozen 24-hour dev window (1 round trip, max
drawdown 0.98%), verified with the kit's local grader — above the $0 dev
gate. All arithmetic is integer basis points on the raw integer closes, so
two runs on the same bars give the same orders. No clock, no network, no
files, no randomness; Python 3.13 standard library only.

## Run

```
python3 main.py
```

The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout (one JSON line per
minute bar, one reply per batch). The wire protocol is the kit's Python shim
in `vendor/makefun_bars.py`.
