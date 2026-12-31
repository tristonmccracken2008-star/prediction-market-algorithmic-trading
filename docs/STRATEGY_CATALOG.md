# Strategies investigated

Outcomes are described without numbers, thresholds or exchange names. Publication rights for results based on exchange data have not been confirmed, and some work is still private.

**Outcome labels:** *rejected* means the evidence was against it; *not feasible* means it could not be tested or traded properly; *inconclusive* means the sample was too small.

| Family | Question | Outcome |
|---|---|---|
| Short-horizon crypto contracts, taker | Are some prices close to expiry slightly wrong? | The only family traded live for a longer period. **Inconclusive** |
| Slow quotes ("gap") | Do quotes lag the reference price? | Passed a first forward test, then traced to delayed data. **Rejected** with realistic execution |
| Order flow and book imbalance | Does the book predict the next move? | About 1,050 trials; none survived costs. **Rejected** |
| Final-minute and reversal rules | Do prices overreact near expiry? | **Rejected** |
| Time-of-day volatility | Does the market ignore predictable volatility changes? | Partly yes, but not by enough to cover costs. **Rejected** |
| Volatility shocks | Are prices slow after sudden moves? | **Rejected** |
| Independent price forecaster | Can a statistical model beat the market? | Beat its baselines and matched the market. No trading value shown |
| Very short contracts (5–15 minutes) | Does the same idea work at shorter horizons? | **Rejected** |
| Other crypto assets | Does it transfer? | Thin books or no edge. **Rejected** or not feasible |
| Market making | Can resting orders earn the spread? | Adverse selection. Failed its forward paper test. **Rejected** |
| Liquidity rewards | Do rewards pay for the risk? | Failed its forward test. **Rejected** |
| Arbitrage within and across exchanges | Do related contracts disagree? | Differences were too small, too brief or not executable. **Rejected** |
| Weather | Are public forecasts better than prices? | Market prices were better. **Rejected** |
| Economic releases, elections, metals | Is there enough liquidity? | Mostly one-sided or very thin books. **Not feasible** |
| Team sports | Do models beat bookmaker prices? | No. **Rejected** |
| Tennis, in-play prototype | Can a point-by-point model trade live? | The engine worked, but prices moved before the official score did. **Rejected** |
| Table tennis | Same question | Same answer. **Rejected** |
| Copying successful traders | Does it survive delay? | **Rejected** |

## Patterns in the failures

1. **The price already contained the information.** This was the most common result.
2. **The effect was real but smaller than the costs.**
3. **The effect came from the data,** through delay, bad quotes or information used too early.
4. **The effect could not be confirmed** with the number of trades available.

Some work did not get a clean ending: a few early studies have no written verdict, and some forward tests were stopped or never read.
