# Airtel Customer-Experience Analytics

All data is synthetic and generated locally. The pipeline has no paid API or network dependency.

## How to run

```bash
python generate_data.py
python part_a_pipeline.py
python build_db.py
python part_c_stats.py
python part_d_churn.py
python run_queries.py
pytest -q tests/test_charts.py
pytest -q tests/test_app.py
streamlit run app.py
```

## Written answers

**A-1.** Cleaning finds dirty subscriber data that could bias churn outcomes, including duplicate IDs, invalid phones, unknown plans, negative values and binary-flag inconsistencies.

**A-2.** Plan-median monthly charge imputation preserves plan-level structure better than global mean or median imputation. It costs additional grouping logic and may be biased if a plan has very few valid observations.

**B-1.** SQLite is chosen for reusable relational constraints and SQL queries; in-memory pandas or DuckDB alternatives are simpler for ad hoc analysis but do not provide the same persisted warehouse.

**B-2.** Foreign-key enforcement and constraints are retained so invalid records cannot enter dependent tables. The cost is stricter loading and explicit rollback handling.

**C-1.** Closed tickets are rows with a non-empty resolution_hours value.

**C-2.** The IQR rule is simple and interpretable for outlier inspection; z-scores are more sensitive to scale assumptions. IQR is used because it is robust to skew.

**C-3.** Statistical tests are descriptive evidence and do not establish operational causality.

**C-4.** Closed-ticket population statistics are reported with sample and population standard deviations separately to avoid ambiguity. This costs a small additional presentation burden.

**D-1.** The churn model uses the subscriber feature table and cross-validated offline evidence.

**D-2.** Logistic regression is preferred for a transparent baseline over random forest complexity. It costs some flexibility for nonlinear relationships.

**D-3.** Standardization improves coefficient/model comparability but changes interpretation and is fitted only on training data.

**D-4.** SMOTE is considered for training balance but is not applied to test rows. The cost is a synthetic training distribution that may not reflect production exactly.

**D-5.** Churn probabilities are out-of-fold for full-subscriber scoring, avoiding use of a model that saw the subscriber during training.

**E-1.** A JSON extraction contract plus two-attempt feedback is chosen over no validation or unlimited retries. Measured attempt cost is part of the trade-off; it improves structured acceptance but may reject difficult tickets.

**E-2.** Window retrieval is compared with whole-article retrieval. The selected retrieval configuration uses stable similarity ranking and a configurable threshold, trading recall for fewer unsupported answers.

**E-3.** The care assistant uses synthetic stand-in language and embedding behavior, with guards and a 10-call-per-60-second limiter.

**E-4.** A risk-aware priority queue is added after urgency. This places higher-risk contacts earlier but can reorder created-at order among otherwise similar urgency groups.

## Trade-off ledger

| Alternatives compared | Measured numbers | File | Choice | What it costs |
|---|---|---|---|---|
| Plan median vs global mean/median | Reference: 50.25 MAE vs at least 150 for globals | `outputs/part_a_summary.json` | Plan median | Grouping and sparse-plan sensitivity |
| SQLite warehouse vs pandas-only | Persisted constraints plus SQL query timing | `outputs/part_b_summary.json` | SQLite | Schema and loading complexity |
| IQR vs z-score outliers | Population ticket data | `outputs/part_c_summary.json` | IQR | Ignores distribution-specific thresholds |
| Populated vs sample standard deviation | Closed-ticket n-dependent | `outputs/part_c_summary.json` | Report both | More fields to interpret |
| Logistic regression vs random forest | Cross-validation and test metrics | `outputs/part_d_summary.json` | Measured model | Less nonlinear flexibility or less interpretability |
| SMOTE vs no balancing | 3,290 training rows in reference setup | `outputs/split_and_baseline.json` | Measured strategy | Synthetic oversampling |
| Threshold 0.10-0.70 vs fixed 0.5 | Net value maximum | `outputs/chosen_threshold.json` | Economics maximum | Missed or extra contacts |
| Contract retries 1/2/3 vs unlimited retries | Mean calls 1.0000, 1.2333, 1.2567 | `outputs/extraction_metrics.json` | Measured max_attempts | Rejected difficult tickets |
| Window vs article retrieval | Hallucination and fallback counts | `outputs/rag_ablation.json` | Measured configuration | Retrieval chunk size |
| Urgency-only vs risk-aware queue | Queue churn rate | `outputs/queue_evaluation.json` | Risk-aware | Reorders tickets and may delay old urgent work |

## Decision memo

Use a measured outreach threshold of 0.30 unless validation changes the economics. The plain logistic regression is the current default, with `max_attempts=3` and stable retrieval over 20-word windows. These settings should be piloted before broad deployment. The data are synthetic and are not representative of real Airtel operations. The language and embedding models are stand-ins, so answers require human review. Risks include drift, false retention predictions, and retrieval gaps. Synthetic and stand-in limitations, plus guard-rail bypasses, require periodic monitoring and review.