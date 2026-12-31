# Backtesting, costs and fills

A binary contract pays one dollar or nothing. At a price of 96 cents the best outcome is a gain of 4 cents, so spread, fee and delay decide the result.

## Rules

| Rule | Common shortcut it replaces |
|---|---|
| Buy at the displayed ask and sell at the displayed bid | Trading at the midpoint |
| Trade at the quote in force when the order *arrives* | Trading at the quote that triggered the decision |
| Fill only the displayed size, up to the limit price | Unlimited size |
| Charge the exchange's fee, including rounding | A flat percentage or no fee |
| Count missed orders | Ignoring orders that did not fill |
| Use information only from the time it was received | Using exchange time stamps for the decision |
| Take the outcome from official settlement | An approximation from another price source |

## Passive orders

A resting order needs a queue position. Trades show only that *somebody* was filled. The project's simulators used two conservative assumptions: an order is filled only if the price trades through it, or only after the visible queue ahead of it has traded. Being touched by the price does not count as a fill.

Resting orders also suffer from adverse selection: they are filled most often when the price is about to move against them. [`07_market_making`](../examples/07_market_making.py) shows this. When 10% of traders are informed, about 30% of the maker's fills come from them, because informed traders take everything available.

## Edge decay

[`05_costs_and_edge_decay`](../examples/05_costs_and_edge_decay.py) gives a trader a real advantage and then slows the trader down (synthetic data):

![Edge decay](../figures/edge_decay.png)

Costs remove more than half of the advantage before any delay. The remainder is gone after about 0.4 seconds, although the quotes stay wrong for 0.8 seconds. The practical conclusion is to measure decay *before* building anything fast.

## Checking the simulator against reality

A replay of live periods was compared with what the live system had decided and executed. Differences pointed to simulator errors, such as fees, delay and missing data, and sometimes to live errors. A backtest that cannot reproduce the live system's own trades is not evidence.
