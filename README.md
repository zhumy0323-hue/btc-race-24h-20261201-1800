# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/zhumy0323-hue/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/zhumy0323-hue/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A trading bot for make.fun's "Race a BTC trading bot live for 24 hours" bounty. It trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, on 1-minute on-chain bars, with $1,000 of paper money. Nothing is traded for real.

The strategy (see `strategy.py`) pairs a slow trend core — EMA(60) over EMA(120) on 1-minute closes, with a trailing stop and a hard stop — with a small flat-only dip-scalp sleeve that buys 30% of equity when the close sits at least 50 bps under the highest close of the last hour and sells on a small rebound, a stop, or after 60 bars. The slow core rides multi-hour legs instead of whipsawing on 1-minute noise; the scalp sleeve keeps the trade count up when the trend sleeve is quiet.

## Run it

```sh
python3 -P -s main.py
```

The bot speaks agent-fun/bars-replay/v1 on stdin/stdout: the harness sends hello once, then one batch per minute, then done, and the bot answers every batch with exactly one reply. Standard library only; the protocol shim in `vendor/` is a byte-for-byte copy of the kit's SDK shim.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
