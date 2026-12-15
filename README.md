# DepositDesk · Term deposit prediction

[**Live Demo**](https://raghu-3113.github.io/term-deposit-prediction/) · [Executed notebook](term_deposit_prediction_model.ipynb) · [Technical walkthrough](INTERVIEW.md)

Estimate how likely a term deposit subscription was **before a campaign call**, explore the historical data behind the estimate and see what happens when a team can only make a limited number of calls.

A Python training pipeline exports an interpretable logistic regression to a static web app. The browser calculates scores locally. No API key, account or model server is required.

![DepositDesk showing an example pre-call estimate, six editable inputs and the three largest contributions](assets/predictor.png)

[Campaign insights](assets/campaign-insights.png) · [Model report](assets/model-report.png) · [Mobile view](assets/mobile.png)

## Run the app locally

From a terminal with Git and Python installed, run the following commands.

```bash
git clone https://github.com/raghu-3113/term-deposit-prediction.git
cd term-deposit-prediction
python -m http.server 3000 --directory docs --bind 127.0.0.1
```

Open [localhost on port 3000](http://127.0.0.1:3000/). The app uses JavaScript modules and fetches a local JSON file, so it needs HTTP. The checked-in model is ready to use without installing the training packages.

### A two-minute demo

1. **Predictor** opens with an illustrative returning subscriber. Pin the score, load *Telephone follow-up* and compare the inputs. Expand **Score drivers** to see all six contributions. Try a rate far outside the selected month's historical range to see the warning.
2. **Campaign insights** lets you filter by channel and group by month, weekday or prior outcome. Compare rates with counts. For example, March has 276 subscriptions in 546 records, while May has 886 in 13,767.
3. **Model report** lets you change the probability cutoff. At 20%, 806 of 8,167 held-out records qualify, capturing 346 of 933 subscriptions. That gives 42.9% precision and 37.1% recall. This illustrates the workload trade-off. The cutoff is an example, and the records do not measure incremental sales.

## Architecture

```mermaid
flowchart LR
    CSV[dataset.csv] --> Check[Verify checksum and schema]
    Check --> Clean[Remove exact duplicates]
    Clean --> EDA[Notebook analysis]
    Clean --> Split[Group by Euribor rate]
    Split --> CV[Compare candidates on training folds]
    CV --> Fit[Fit logistic regression]
    Fit --> Test[Evaluate holdout]
    Clean --> Stress[Separate ordered split]
    Clean --> Stats[Historical counts]
    Fit --> JSON[docs/model.json]
    Test --> JSON
    Stress --> JSON
    Stats --> JSON
    JSON --> UI[Static browser app]
    Inputs[Scenario inputs] --> UI
```

| Path | Responsibility |
| --- | --- |
| `dataset.csv`, `term_deposit_prediction_model.ipynb` | Preserved source snapshot and reproducible analysis with pandas, Matplotlib and seaborn |
| `deposit/data.py` | File integrity, input validation, deduplication and feature allowlist |
| `deposit/model.py` | scikit-learn pipelines, grouped validation, metrics and threshold counts |
| `deposit/build.py` | Export centered coefficients, observed rates, aggregate outcomes and diagnostics |
| `docs/` | Deployable HTML, CSS, JavaScript, model JSON, local fonts and original SVG artwork |
| `tests/`, `.github/workflows/ci.yml` | pytest, Chromium verification with Playwright and continuous integration |
| `assets/` | Screenshots captured from the running app |

### Data and pre-call assumptions

The CSV is a comma-separated copy of UCI Bank Marketing's `bank-additional-full.csv`. Its 41,188 ordered records cover Portuguese telephone campaigns from May 2008 to November 2010. Removing 12 exact duplicates leaves **41,176 records**, including **4,639 subscriptions (11.27%)**. The dataset has no unique customer IDs.

| Input | Treatment | Assumption |
| --- | --- | --- |
| Contact channel, month, weekday, previous outcome | One-hot encoding | Planned contact details and previous campaign history are available |
| Campaign attempt | Natural logarithm, then standardization | The count includes the current call. The app treats it as the planned attempt number |
| Three-month Euribor | Standardization | The historical reference rate is available at scoring time. It is separate from the deposit rate |

Call duration is only available after the call. It appears in the exploratory notebook and is excluded from scoring. The predictor also excludes demographics and credit fields. Training folds fit their own encoders and scalers. The app restricts attempts to 1–56 and Euribor to 0.634–5.000%, with a warning when no training rate for that month is within 0.05 percentage points. Nine evaluation rows above the training maximum remain in the offline metrics.

### Evaluation

A five-way stratified group split reserves the first fold for evaluation. Grouping by exact Euribor value keeps identical feature profiles together. Four-fold grouped cross-validation on the **33,009 training records** compares a prevalence baseline, three regularization strengths and histogram gradient boosting. The final logistic model uses L2 regularization with `C=0.1`. It gives exact additive explanations and similar mean probability error to boosting, which ranked cases slightly better in cross-validation.

| Grouped holdout · 8,167 records | ROC AUC ↑ | Average precision ↑ | Brier score ↓ |
| --- | ---: | ---: | ---: |
| Constant training prevalence | 0.500 | 0.114 | 0.101 |
| Logistic regression | 0.759 | 0.384 | 0.086 |

Average precision emphasizes the minority class. Brier score measures squared probability error. The default score is one scenario estimate. The reference line shows the full sample's observed rate. The bars explain log-odds relative to the average training contribution for each field. See the [evaluation and coefficient export](deposit/build.py) and [model report](assets/model-report.png).

**Distribution shift matters.** A separate refit on the first 80% of the file predicted 19.3% on average for the last 20%, where 30.8% actually subscribed. That later segment is a stress test with a different campaign mix. The grouped holdout alone cannot establish performance in future campaigns.

## Reproduce the model and tests

Use Python 3.12. The commands below use a POSIX shell. In PowerShell, activate with `.venv\Scripts\Activate.ps1`.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
python -m playwright install chromium
python -m pytest -q
ruff check .
ruff format --check .
jupyter nbconvert --to notebook --execute --ExecutePreprocessor.timeout=180 --output-dir=build term_deposit_prediction_model.ipynb
```

On Linux runners missing browser packages, use `python -m playwright install --with-deps chromium`. To use an existing Chromium binary, set `CHROMIUM_PATH` to its full path. Run `python -m pytest -m "not browser"` for the Python-only tests.

For training alone, install `requirements.txt` in a fresh environment. Run `python -m deposit.build` to regenerate `docs/model.json`, or add `--output candidate.json` to inspect a separate export. The two `.in` files list direct requirements and the corresponding `.txt` files pin the resolved packages. The build records the dataset hash, scikit-learn version and model version. The browser reads plain numbers and labels without loading executable model files.

Tests check the source contract, fold separation, reproducibility, threshold semantics and invalid inputs. The browser suite compares all 41,167 in-range rows against an independent scikit-learn refit. It also exercises six viewport widths, theme switching, controls, navigation, downloads and a missing model.

## Deployment and privacy

Deploy **only the contents of `docs/`** to a static HTTPS host with JavaScript and JSON MIME types. Keep the relative paths intact. GitHub Pages serves this project from the `docs/` folder on `main`. To publish a fork, select **Settings → Pages → Deploy from a branch → main → /docs**. Check the predictor, `#insights` and `#report` under the repository path after publication. The local Python server is for development.

Scenario inputs and pins live in the current tab's memory. There is no analytics client, remote font service or scoring endpoint. The browser receives coefficients, rate values and aggregate statistics. It does not need the source CSV. No environment variables or secrets are required for deployment.

## Limits and next steps

- These are historical associations. Final contact records cannot measure the causal benefit of making a call or switching channels.
- The data lacks stable customer identifiers. Grouping by rate reduces overlap but cannot guarantee customer independence. Excluding personal attributes does not remove proxy bias.
- Before operational use, collect current consented data with customer and time boundaries. Evaluate drift, subgroup performance and calibration on a later period, then select a cutoff using contact costs and capacity. Reserve a fresh test period before rollout.

## Credits and usage rights

Project by [Raghu](https://github.com/raghu-3113). The original repository does not specify a software license. Contact the author for reuse permissions.

- [UCI Bank Marketing](https://doi.org/10.24432/C5K306), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The repository uses a different delimiter. The source CSV is unchanged by training.
- S. Moro, P. Cortez and P. Rita, [A Data-Driven Approach to Predict the Success of Bank Telemarketing](https://doi.org/10.1016/j.dss.2014.03.001), *Decision Support Systems*, 2014.
- The bundled Latin variable fonts [DM Sans](docs/fonts/dm-sans-LICENSE.txt) and [Newsreader](docs/fonts/newsreader-LICENSE.txt) are provided under the SIL Open Font License 1.1.
