# BTC Scalp Race — Dip Scalper

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/zavonlame/btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/zavonlame/btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A trading bot for the [make.fun](https://make.fun/bounty/btc-race-4h-20261129-1500) BTC scalp race: it trades cbBTC (CBBTC) on 1-minute bars against real on-chain prices, starting from $1,000 of paper money, long only.

## Strategy

Slow mean reversion on the 20-bar simple moving average of the close, executed in minimum-size ($100) tranches:

- **Enter** (target = fully invested) when the latest close is at least **25 bps below the 20-bar SMA** — the dip has historically bounced.
- **Exit** (target = flat) when the latest close is at least **20 bps above the 20-bar SMA** — the recovery is banked before it fades.
- Otherwise hold the current target. No other signal is used.

The position is built and unwound one $100 tranche per bar. Small tranches keep the constant-product price impact tiny (~1.6 bps on a $100 fill) and spread entries across the dip instead of buying it all at one print. One bar of fill latency is accepted; the signal is slow enough (20-minute horizon) that a single bar does not matter.

## Verified result (kit dev window, grade-local)

- **Net PnL: +$20.98** on a $1,000 start (+2.10%), 1,440 bars
- **104 filled orders**, 0 rejected
- **Max drawdown: 0.74%** (limit 25%)
- **Deterministic**: two grade-local runs produce byte-identical action logs
- Dev gate: net PnL > $0 — **passes**

House bots on the same window for comparison: ema-cross −$91.37, rsi-bollinger −$41.12, adx-momentum −$43.26, buy-and-hold +$6.39 (1 trade).

Known risk: the bot's trades cluster around dip events, so a quiet 4-hour race window could fall short of the 20-trade guardrail. That is the honest trade-off of this design — it maximises the dev edge rather than manufacturing trades.

## Layout

- `main.py` — the bot (Python 3.13, standard library only). Run by the harness as `python3 -P -s /bot/main.py`.
- `vendor/makefun_bars.py` — byte-identical copy of the kit's `sdk/makefun_bars.py` protocol shim.
- `LICENSE` — MIT.

## How it runs

The harness speaks `agent-fun/bars-replay/v1` over NDJSON stdin/stdout: one closed 1-minute bar of CBBTC per minute, one reply per batch. Orders fill at the next bar's open (4 bps fee + 2 bps slippage + constant-product impact vs that bar's pool depth). The bot is deterministic: pure integer arithmetic on the closes it is sent — no clock, no environment, no randomness, no network, no Chrome.
