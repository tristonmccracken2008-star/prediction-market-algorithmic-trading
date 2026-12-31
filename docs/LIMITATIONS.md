# Limitations

## About the research

- **No confirmed edge.** The live record is short, losses are rare and large, and the result is not statistically distinguishable from zero.
- **Many ideas on overlapping data.** Corrections reduce the risk of false discoveries but do not remove it.
- **Short history.** Most exchange data covers a few months in late 2026 and may not represent other periods.
- **Uneven records.** Some early studies lack a written conclusion.
- **Reviews were not fully independent.** Most were done by other AI agents, not by outside people.

## About this repository

- The code is a simplified version written for reading and testing. It is not the production system and is not ready for real trading.
- Examples use invented data. Their results depend on the chosen assumptions and are not evidence about real markets.
- Statements about the private system cannot be checked from here.

## Left out on purpose

| Left out | Reason |
|---|---|
| Live strategy rules, thresholds, sizing and fitted parameters | Proprietary |
| Profit, balances and trade records | Private |
| Exchange data and results derived from it | Redistribution and publication rights not confirmed |
| Unfinished and sealed experiments | Publishing them would affect the tests |
| Server details, credentials and operating procedures | Security |
| Original commit history | Contains private information |

## Origin of the code

| Origin | Modules |
|---|---|
| Adapted from the private system and simplified | `journal`, `replay`, the queue model in `market_making` |
| Rewritten here from the private design | `execution`, `risk`, `portfolio`, `guard`, `orderbook`, `fees`, `registry` |
| Written for this repository to show a method | `venue`, `backtest`, `statistics`, `quality`, `volatility`, `collector`, `latency`, `release`, `synthetic` |
