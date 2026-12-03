import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def build_metro_revenue_chart(metro_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(metro_df["metro"], metro_df["total_revenue_inr"], color="#E40000")
    ax.set_title("Total Revenue by Metro (INR)")
    ax.set_xlabel("Metro")
    ax.set_ylabel("Total Revenue (INR)")
    fig.tight_layout()
    return fig, ax


def build_bill_distribution_chart(subs_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(subs_df["total_bill_inr"], bins=20, color="#1f77b4", edgecolor="white")
    ax.set_title("Subscriber Monthly Bill Distribution (INR)")
    ax.set_xlabel("Total Bill (INR)")
    ax.set_ylabel("Subscribers")
    fig.tight_layout()
    return fig, ax


def chart_city_bar(tickets):
    fig, ax = plt.subplots()
    counts = tickets.groupby("metro").size().sort_values(ascending=False)
    ax.bar(counts.index.astype(str), counts.values)
    ax.set_title("Closed ticket count by city 2026")
    ax.set_ylim(bottom=0)
    ax.legend().set_visible(False) if ax.get_legend() is not None else None
    return fig


def chart_resolution_hist(tickets):
    values = pd.to_numeric(tickets.get("resolution_hours"), errors="coerce").dropna()
    fig, ax = plt.subplots()
    ax.hist(values, bins=12)
    ax.set_title("Resolution hours distribution 2026")
    return fig


def chart_corr_heatmap(features):
    fig, ax = plt.subplots()
    numeric = features.select_dtypes(include="number")
    cax = ax.imshow(numeric.corr(), cmap="coolwarm")
    ax.set_title("Feature correlation heatmap 2026")
    fig.colorbar(cax, ax=ax)
    return fig