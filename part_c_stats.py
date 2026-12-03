from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats


BASE_DIR = Path(__file__).resolve().parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
OUT_DIR = BASE_DIR / "outputs"
SEED = 42


def detect_outliers_iqr(series: pd.Series) -> dict:
    q1 = float(series.quantile(0.25))
    q3 = float(series.quantile(0.75))
    iqr = q3 - q1
    lower = round(q1 - 1.5 * iqr, 2)
    upper = round(q3 + 1.5 * iqr, 2)
    mask = (series < lower) | (series > upper)
    return {
        "q1": round(q1, 2),
        "q3": round(q3, 2),
        "iqr": round(iqr, 2),
        "lower_fence": lower,
        "upper_fence": upper,
        "outlier_count": int(mask.sum()),
        "outlier_pct": round(float(mask.mean() * 100.0), 2),
    }


def sampling_distribution_500x50(values: np.ndarray, n_samples: int = 500, sample_size: int = 50) -> dict:
    rng = np.random.default_rng(SEED)
    means = np.array([float(rng.choice(values, size=sample_size, replace=True).mean()) for _ in range(n_samples)])
    return {
        "n_samples": n_samples,
        "sample_size": sample_size,
        "pop_mean_inr": round(float(np.mean(values)), 2),
        "pop_std_inr": round(float(np.std(values, ddof=1)), 2),
        "sample_means_mean_inr": round(float(np.mean(means)), 2),
        "sample_means_se_inr": round(float(np.std(means, ddof=1)), 2),
    }


def run_hypothesis_tests(df: pd.DataFrame) -> dict:
    # T1: One-sample t-test on total_bill_inr vs INR 550 benchmark
    t1_stat, t1_p = stats.ttest_1samp(df["total_bill_inr"], popmean=550.0)

    # T2: Welch's t-test on total_bill_inr between churned (1) and retained (0) subscribers
    churn_yes = df.loc[df["churn"] == 1, "total_bill_inr"]
    churn_no = df.loc[df["churn"] == 0, "total_bill_inr"]
    t2_stat, t2_p = stats.ttest_ind(churn_yes, churn_no, equal_var=False)

    # T3: One-way ANOVA on total_bill_inr across the 4 metros
    groups = [grp["total_bill_inr"].to_numpy() for _, grp in df.groupby("metro")]
    t3_stat, t3_p = stats.f_oneway(*groups)

    # T4: Chi-square test of independence between metro and churn
    ct = pd.crosstab(df["metro"], df["churn"])
    t4_stat, t4_p, t4_dof, _ = stats.chi2_contingency(ct)

    # T5: Pearson & Spearman correlation between data_used_gb and total_bill_inr
    pearson_r, pearson_p = stats.pearsonr(df["data_used_gb"], df["total_bill_inr"])
    spearman_rho, spearman_p = stats.spearmanr(df["data_used_gb"], df["total_bill_inr"])

    return {
        "T1_one_sample_bill_vs_550_inr": {"t_stat": round(float(t1_stat), 4), "p_value": round(float(t1_p), 6)},
        "T2_welch_bill_churn_vs_retained": {"t_stat": round(float(t2_stat), 4), "p_value": round(float(t2_p), 6)},
        "T3_anova_bill_across_metros": {"f_stat": round(float(t3_stat), 4), "p_value": round(float(t3_p), 6)},
        "T4_chi2_metro_vs_churn": {"chi2_stat": round(float(t4_stat), 4), "dof": int(t4_dof), "p_value": round(float(t4_p), 6)},
        "T5_corr_data_gb_vs_bill_inr": {
            "pearson_r": round(float(pearson_r), 4),
            "pearson_p": round(float(pearson_p), 6),
            "spearman_rho": round(float(spearman_rho), 4),
            "spearman_p": round(float(spearman_p), 6),
        },
    }


def metro_confidence_intervals(df: pd.DataFrame, confidence: float = 0.95) -> list[dict]:
    results = []
    for metro, grp in df.groupby("metro"):
        arr = grp["total_bill_inr"].to_numpy(dtype=float)
        n = len(arr)
        mean_val = float(np.mean(arr))
        se = float(stats.sem(arr))
        low, high = stats.t.interval(confidence, df=max(n - 1, 1), loc=mean_val, scale=se)
        results.append({
            "metro": metro,
            "n": int(n),
            "mean_bill_inr": round(mean_val, 2),
            "se_inr": round(se, 2),
            "ci_95_low_inr": round(float(low), 2),
            "ci_95_high_inr": round(float(high), 2),
        })
    return results


def simulate_power_and_type1(n_sims: int = 1000, n_per_group: int = 80, effect_inr: float = 45.0, sigma_inr: float = 160.0, alpha: float = 0.05) -> dict:
    rng = np.random.default_rng(SEED)

    # Type I error rate under null (true diff = 0)
    false_positives = 0
    for _ in range(n_sims):
        g1 = rng.normal(loc=550.0, scale=sigma_inr, size=n_per_group)
        g2 = rng.normal(loc=550.0, scale=sigma_inr, size=n_per_group)
        _, p_val = stats.ttest_ind(g1, g2, equal_var=False)
        if p_val < alpha:
            false_positives += 1

    # Empirical power under alternative (true diff = effect_inr)
    detections = 0
    for _ in range(n_sims):
        g1 = rng.normal(loc=550.0 + effect_inr, scale=sigma_inr, size=n_per_group)
        g2 = rng.normal(loc=550.0, scale=sigma_inr, size=n_per_group)
        _, p_val = stats.ttest_ind(g1, g2, equal_var=False)
        if p_val < alpha:
            detections += 1

    return {
        "n_sims": n_sims,
        "n_per_group": n_per_group,
        "alpha": alpha,
        "effect_size_inr": effect_inr,
        "sigma_inr": sigma_inr,
        "empirical_type1_error": round(false_positives / n_sims, 4),
        "empirical_power": round(detections / n_sims, 4),
    }


def run_part_c() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    subs_df = pd.read_csv(CLEAN_DIR / "subscribers_clean.csv")

    summary = {
        "currency": "INR",
        "outliers_total_bill_inr": detect_outliers_iqr(subs_df["total_bill_inr"]),
        "outliers_data_used_gb": detect_outliers_iqr(subs_df["data_used_gb"]),
        "sampling_dist_500x50_bill_inr": sampling_distribution_500x50(subs_df["total_bill_inr"].to_numpy(dtype=float)),
        "hypothesis_tests_T1_T5": run_hypothesis_tests(subs_df),
        "metro_95_cis_inr": metro_confidence_intervals(subs_df),
        "simulation_type1_and_power": simulate_power_and_type1(),
    }
    (OUT_DIR / "part_c_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Part C stats complete. Wrote outputs/part_c_summary.json")


if __name__ == "__main__":
    run_part_c()