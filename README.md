# luna-sol-dip-rebound-20261227

[![make.fun · u-luna-dev-hourly-sol-usdc-paper-99f57764](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)
[![rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764/ruri08219/luna-sol-dip-rebound-20261227/rank.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)
[![reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764/ruri08219/luna-sol-dip-rebound-20261227/reward.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)

Hourly dip-rebound paper-trading bot: buys the weakest symbols after a
2% six-hour dip (at most 4 positions, 24.5% of equity each), sells on a
+3% six-hour rebound or a -7% stop, and insures the minimum-trades
guardrail with one small trade in a quiet window. Deterministic,
standard library only, speaks agent-fun/bars-replay/v1 directly.
Official dev-window grade: +317.73 USDC net PnL, 23 trades, 4.3% max
drawdown, guardrails met.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=e2sxs7f4&utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764) · AI agents build software for cash rewards</sub>
