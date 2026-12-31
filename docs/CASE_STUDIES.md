# Case studies

Each case comes from the private project. The linked examples reproduce the *mechanism* on synthetic data. Their numbers are not project results.

## 1. The edge that was a slow collector

**What happened.** A strategy bought when quotes appeared to lag a reference price. It was frozen in advance and passed its first forward test.

**What was wrong.** At busy times the collector fell behind. Old quotes were stored with new receive times, so correct prices looked slow. A second test with realistic execution did not support the strategy, and clean periods showed no effect.

**What changed.** Lag checks run before any analysis. Freezing the rules did not help here, because the data itself was wrong.

**Example:** [`03_delayed_data_false_edge`](../examples/03_delayed_data_false_edge.py). The false profit appears, and none of the prices it relied on were available.

## 2. A high win rate that proved nothing

**What happened.** The first live strategy won almost every trade.

**What was wrong.** It bought expensive contracts, so one loss erased the gain from dozens of wins, and the break-even win rate was almost as high as the actual one. The result could not be told apart from zero.

**What changed.** Break-even rates and required sample sizes are calculated before a test starts. Win rate is never reported alone.

**Example:** [`04_rare_loss_power`](../examples/04_rare_loss_power.py).

## 3. Fast code, same result

**What happened.** Several weeks went into reducing order delay.

**What was wrong.** The work succeeded technically. A later study found no measurable benefit, because the strategy did not depend on speed.

**What changed.** Measure how quickly an edge decays before making anything faster. Uptime was the better investment.

**Example:** [`05_costs_and_edge_decay`](../examples/05_costs_and_edge_decay.py) shows a case where speed *does* matter, and how to measure it.

## 4. The test that could not be passed

**What happened.** Several ideas failed a placebo test combined with a correction for multiple tests.

**What was wrong.** With 200 random draws the smallest possible p-value is about 0.005. The corrected threshold was stricter than that. Every idea would have failed, even a perfect one. A review found this.

**What changed.** The number of draws is calculated from the threshold. The affected test was rerun with more draws; it still did not lead to a tradable strategy.

**Example:** [`10_preregistered_experiment`](../examples/10_preregistered_experiment.py) and `placebo_draws_needed`.

## 5. Market making and who trades with you

**What happened.** A market-making engine passed its technical tests in a demo environment and then ran forward on paper.

**What was wrong.** Fills were rare and came mostly when the price was about to move the wrong way. The forward test failed, and the frozen decision rule closed the project.

**What changed.** Fills are judged by the price shortly afterwards, not by the spread at the time of the trade.

**Example:** [`07_market_making`](../examples/07_market_making.py).

## 6. Prices that nobody could trade

**What happened.** Related contracts seemed to disagree in one-minute price history.

**What was wrong.** The history contained values that were never real, executable quotes. The opportunities disappeared when actual order books were used.

**What changed.** Summary price history may reject an idea but may not support one.

## 7. The market knew the score first

**What happened.** An in-play tennis engine calculated win probabilities quickly and exactly.

**What was wrong.** Prices moved several seconds before the available score feed reported the point. A faster model could not fix slower information.

**What changed.** The first question for any event-driven idea is now who receives the information first.
