# DepositDesk technical walkthrough

## A short introduction

A campaign team has a fixed call budget. DepositDesk estimates historical subscription likelihood before a call and shows how a probability cutoff changes workload and coverage. The project combines a reproducible Python pipeline with local browser inference. The main engineering decisions concern what the model can know at call time, how to test on distinct records and how to show when predictions become unreliable.

## Walk through the code

| Question | What to demonstrate |
| --- | --- |
| What was broken? | The original notebook loaded the wrong filename and referenced undefined training variables. Its stored accuracy could not be reproduced. Show the executed notebook and shared `load_data()` instead. |
| How do you prevent leakage? | Open [data.py](deposit/data.py). Only six fields are allowed. Call duration is known after the call. The [pipeline](deposit/model.py) fits one-hot encoding and scaling on each training fold. |
| What can be known before a call? | Contact method and schedule are planned inputs. Campaign count is interpreted as the current attempt number. Prior outcome refers to an earlier campaign. The rate is a historical scenario value. The source only describes final contacts, so this is a modeling assumption. |
| Why group by rate? | Two identical model profiles necessarily share the same Euribor rate. Grouping keeps them together. The file has no customer ID, so the same person could still appear under different rates. |
| Why logistic regression? | Boosting had a small average-precision advantage in cross-validation. The logistic model has comparable Brier error, exposes exact additive terms and can run in a browser using a small JSON file. |
| Why these metrics? | Only 11.27% of cleaned records subscribed. Always predicting no would be about 88.7% accurate. ROC AUC measures ranking across classes, average precision summarizes the precision–recall trade-off, and Brier score measures squared probability error. |
| How do you prevent training and serving from diverging? | [build.py](deposit/build.py) exports the fitted transformations. [score.js](docs/score.js) consumes them. [Browser tests](tests/test_browser.py) compare 41,167 predictions against a fresh fit within an absolute tolerance of 0.0000001. |
| Why a static interface? | The model is small, public and linear. Client-side scoring avoids cold starts and sending scenario inputs to a service. The trade-off is that anyone can inspect the coefficients. A confidential model would need different deployment controls. |

## Explain one score

Open the default example, then expand **Score drivers**. The linear model adds six contributions to a baseline. Each categorical term subtracts the mean contribution of its one-hot group on the training data. Numeric inputs use the fitted mean and scale. The intercept absorbs the removed means, preserving the original predictions.

```text
log_odds = baseline + sum(contributions)
probability = 1 / (1 + exp(-log_odds))
```

For the default scenario, the training mean log-odds are about −2.544. Previous success adds about 1.492, Euribor adds about 1.116, and April subtracts about 0.174. The channel, weekday and first attempt add about 0.256 together. The resulting estimate rounds to 53.7%. A contribution of +1.49 is in log-odds units. It cannot be read as a 149 percentage point increase.

The reference line is the observed 11.3% rate in the entire cleaned sample. Applying a nonlinear sigmoid to average log-odds generally gives a different quantity.

## Show the business trade-off

Pin the default scenario, switch to *Telephone follow-up* and identify which inputs changed. To isolate a single modeled association, reset, pin again and switch only the channel.

In **Model report**, a 20% cutoff selects 806 records. There are 346 recorded subscriptions among them, giving 42.9% precision. Those subscriptions represent 37.1% of all 933 positives in the holdout. Raising the cutoff reduces the potential workload but can miss more subscribers. A production cutoff should be selected on validation data with a stated capacity and cost function.

## Be explicit about uncertainty

- The grouped holdout estimates generalization across historical rate groups. The separate ordered split probes a later period. There the mean forecast was 19.3%, compared with 30.8% observed. This is evidence of poor calibration in that period.
- The data records contacted customers. It cannot identify who would subscribe without a call. Measuring incremental effect requires an appropriate randomized comparison.
- Before operational use, obtain permissioned recent data with timestamps and customer IDs, measure calibration by period and relevant subgroup, evaluate fairness, and test on a later untouched window. Define monitoring and rollback criteria before deployment.
