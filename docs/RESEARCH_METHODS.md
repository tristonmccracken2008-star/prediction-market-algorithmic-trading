# Research methods

## Process

1. **State the hypothesis and mechanism.** Who is on the other side, and why would they pay?
2. **Check feasibility.** Is there enough depth, and could the available sample detect the expected effect?
3. **Freeze the rules.** Metric, sample size, decision rule and number of allowed variants are written down and hashed.
4. **Explore on training data only.**
5. **Read the holdout once.**
6. **Forward test** on data that did not exist when the rule was frozen.
7. **Record the outcome,** including failures and later corrections.

Most ideas stopped at step 2 or 4.

## Techniques

| Question | Technique | Code |
|---|---|---|
| Could this be luck? | Bootstrap that resamples whole days | `block_bootstrap` |
| How many ideas were tried? | Holm correction, fixed trial budgets | `holm`, `ExperimentRegistry` |
| Would a random rule do as well? | Placebo tests | `placebo_p_value` |
| Can this sample answer the question? | Exact power calculations for rare losses | `rare_loss_power`, `trades_needed` |
| Is the forecast any good? | Log loss, Brier score, calibration, QLIKE | `log_loss`, `qlike` |
| Is it better than something simple? | EWMA and previous-period baselines, walk-forward | `volatility.py` |
| Is it better than the market? | Same events, same time, using only prices already available | Not included |

## Models studied

Heterogeneous autoregressive (HAR) volatility, EWMA, GARCH, normal and Student-t distributions, gradient boosting, a small convolutional network, and a pre-trained time-series model. Simple models usually won. HAR with a Student-t distribution was the preferred volatility model. The pre-trained model did worse than HAR and EWMA.

A useful forecast is not the same as a profitable one. One model beat its statistical baselines out of sample and was still only about as good as the market price, which leaves nothing to trade after costs.

## Mistakes that were found and corrected

- A placebo test used too few random draws to pass its own threshold, whatever the data showed.
- Some intervals labelled 95% were 90%.
- A simulation used information that was not yet available at the decision time.
- Confidence intervals that treated trades on the same day as independent were far too narrow.
- Several forward tests were frozen and then not read on time.

Corrections were added to the record. Earlier versions were kept.
