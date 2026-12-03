from pathlib import Path
import json
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from charts import build_bill_distribution_chart, build_metro_revenue_chart
from mock_llm import generate_mock_response
from guards import guard


BASE_DIR = Path(__file__).resolve().parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
OUT_DIR = BASE_DIR / "outputs"


def main() -> None:
    st.set_page_config(page_title="Airtel CX Analytics", layout="wide")
    st.title("Airtel Customer-Experience Analytics")

    q01_path = OUT_DIR / "q01_metro_revenue_summary.csv"
    subs_path = CLEAN_DIR / "subscribers_clean.csv"
    part_d_path = OUT_DIR / "part_d_summary.json"

    q01_df = pd.read_csv(q01_path) if q01_path.exists() else pd.DataFrame()
    subs_df = pd.read_csv(subs_path) if subs_path.exists() else pd.DataFrame()
    part_d = json.loads(part_d_path.read_text(encoding="utf-8")) if part_d_path.exists() else {}

    col1, col2, col3 = st.columns(3)
    total_rev = float(q01_df["total_revenue_inr"].sum()) if not q01_df.empty else 0.0
    total_subs = int(len(subs_df)) if not subs_df.empty else 0
    best_model = part_d.get("selected_model", "logistic_regression")

    col1.metric("Total Revenue (INR)", f"INR {total_rev:,.2f}")
    col2.metric("Clean Subscribers", f"{total_subs}")
    col3.metric("Selected Churn Model", best_model)

    if not q01_df.empty and not subs_df.empty:
        c_left, c_right = st.columns(2)
        with c_left:
            fig1, _ = build_metro_revenue_chart(q01_df)
            st.pyplot(fig1)
            plt.close(fig1)
        with c_right:
            fig2, _ = build_bill_distribution_chart(subs_df)
            st.pyplot(fig2)
            plt.close(fig2)

    st.subheader("Care Desk Assistant")
    if "history" not in st.session_state:
        st.session_state.history = []

    question = st.text_input("Ask the care desk", key="question")
    if st.button("Ask", key="ask"):
        decision = guard(question)
        if decision != "allow":
            st.warning("Blocked: " + decision)
            outcome = "Blocked: " + decision
        else:
            result = generate_mock_response(question)
            answer = result["answer"]
            if answer == "I don't have enough verified information to answer that." or "cannot help" in answer.lower():
                st.error(answer)
            else:
                st.success(answer)
            outcome = answer
        st.session_state.history.append({"question": question, "outcome": outcome})

    if st.session_state.history:
        for entry in st.session_state.history:
            st.sidebar.markdown(entry["question"] + ": " + entry["outcome"])
            st.sidebar.divider()


if __name__ == "__main__":
    main()