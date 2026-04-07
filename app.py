import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
from fpdf import FPDF

st.set_page_config(page_title="Crash Impact Engine", layout="wide")


def run_simulation(
    initial_aum,
    market_drop,
    redemption_rate,
    cash_buffer,
    liquid_assets,
    price_impact
):
    post_market_aum = initial_aum * (1 - market_drop / 100)
    redemption_amount = post_market_aum * (redemption_rate / 100)

    cash_available = post_market_aum * (cash_buffer / 100)
    liquid_available = post_market_aum * (liquid_assets / 100) * 0.7

    remaining_redemption = redemption_amount

    cash_used = min(cash_available, remaining_redemption)
    remaining_redemption -= cash_used

    liquid_used = min(liquid_available, remaining_redemption)
    remaining_redemption -= liquid_used

    illiquid_used = max(0.0, remaining_redemption)

    liquid_impact = liquid_used * (price_impact * 0.2)
    illiquid_impact = illiquid_used * price_impact
    impact_loss = liquid_impact + illiquid_impact

    final_aum = post_market_aum - redemption_amount - impact_loss

    remaining_investor_base = max(post_market_aum - redemption_amount, 1e-6)
    stayer_penalty = (impact_loss / remaining_investor_base) * 100

    if redemption_amount > 0:
        illiquid_ratio = (illiquid_used / redemption_amount) * 100
    else:
        illiquid_ratio = 0.0

    return {
        "post_market_aum": post_market_aum,
        "redemption_amount": redemption_amount,
        "cash_used": cash_used,
        "liquid_used": liquid_used,
        "illiquid_used": illiquid_used,
        "impact_loss": impact_loss,
        "final_aum": final_aum,
        "stayer_penalty": stayer_penalty,
        "illiquid_ratio": illiquid_ratio,
    }


def classify_fund(result):
    if result["illiquid_used"] == 0:
        return "Stable"
    elif result["stayer_penalty"] < 1:
        return "Watchlist"
    else:
        return "Fragile"


def find_cash_exhaustion_point(initial_aum, market_drop, cash_buffer):
    if cash_buffer <= 0:
        return 0.0
    return float(cash_buffer)


def find_liquidity_cliff(initial_aum, market_drop, cash_buffer, liquid_assets, price_impact):
    for rr in np.linspace(0, 100, 1001):
        sim = run_simulation(
            initial_aum,
            market_drop,
            rr,
            cash_buffer,
            liquid_assets,
            price_impact
        )
        if sim["illiquid_used"] > 0:
            return round(float(rr), 2)
    return None


def build_pdf_bytes(summary_df, scenario_inputs, winner_text, interpretation_text, cliff_df):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Crash Impact Engine - Stress Test Report", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Scenario Inputs", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 11)
    for k, v in scenario_inputs.items():
        pdf.cell(0, 7, f"{k}: {v}", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Stress Verdict", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 7, winner_text)

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Interpretation", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 7, interpretation_text)

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Liquidity Cliff Summary", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(50, 8, "Fund", border=1)
    pdf.cell(65, 8, "Cash Exhaustion (%)", border=1)
    pdf.cell(65, 8, "Liquidity Cliff (%)", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 10)
    for _, row in cliff_df.iterrows():
        pdf.cell(50, 8, str(row["Fund"]), border=1)
        pdf.cell(65, 8, str(row["Cash Exhaustion Point (%)"]), border=1)
        pdf.cell(65, 8, str(row["Liquidity Cliff (%)"]), border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Summary Table", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(70, 8, "Metric", border=1)
    pdf.cell(55, 8, "Fund A", border=1)
    pdf.cell(55, 8, "Fund B", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 8)
    for _, row in summary_df.iterrows():
        pdf.cell(70, 8, str(row["Metric"])[:35], border=1)
        pdf.cell(55, 8, str(row["Fund A"])[:25], border=1)
        pdf.cell(55, 8, str(row["Fund B"])[:25], border=1, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


st.title("Crash Impact Engine")
st.write("Compares how two mutual funds behave under the same market shock and redemption pressure.")

st.sidebar.header("Market Scenario")

initial_aum = st.sidebar.number_input("Initial AUM (₹)", value=1000.0)
market_drop = st.sidebar.slider("Market Drop (%)", 0, 50, 25)
redemption_rate = st.sidebar.slider("Redemption Rate (%)", 0, 50, 25)

st.sidebar.subheader("Fund A Profile")
cash_a = st.sidebar.slider("Fund A Cash Buffer (%)", 0, 50, 10)
liquid_a = st.sidebar.slider("Fund A Liquid Assets (%)", 0, 100, 60)
impact_a = st.sidebar.slider("Fund A Illiquid Price Impact", 0.0, 1.0, 0.20)

st.sidebar.subheader("Fund B Profile")
cash_b = st.sidebar.slider("Fund B Cash Buffer (%)", 0, 50, 5)
liquid_b = st.sidebar.slider("Fund B Liquid Assets (%)", 0, 100, 20)
impact_b = st.sidebar.slider("Fund B Illiquid Price Impact", 0.0, 1.0, 0.40)

fund_a = run_simulation(
    initial_aum,
    market_drop,
    redemption_rate,
    cash_a,
    liquid_a,
    impact_a
)

fund_b = run_simulation(
    initial_aum,
    market_drop,
    redemption_rate,
    cash_b,
    liquid_b,
    impact_b
)

status_a = classify_fund(fund_a)
status_b = classify_fund(fund_b)

st.subheader("Headline Comparison")

col1, col2 = st.columns(2)

with col1:
    st.markdown("### Fund A")
    st.metric("Final AUM", f"₹{fund_a['final_aum']:.2f}")
    st.metric("Liquidity Loss", f"₹{fund_a['impact_loss']:.2f}")
    st.metric("Stayer Penalty", f"{fund_a['stayer_penalty']:.2f}%")
    st.metric("Illiquid Sale", f"₹{fund_a['illiquid_used']:.2f}")

with col2:
    st.markdown("### Fund B")
    st.metric("Final AUM", f"₹{fund_b['final_aum']:.2f}")
    st.metric("Liquidity Loss", f"₹{fund_b['impact_loss']:.2f}")
    st.metric("Stayer Penalty", f"{fund_b['stayer_penalty']:.2f}%")
    st.metric("Illiquid Sale", f"₹{fund_b['illiquid_used']:.2f}")

st.subheader("Stress Verdict")

if fund_a["stayer_penalty"] < fund_b["stayer_penalty"]:
    winner_text = "Fund A is more resilient under this scenario."
    st.success(winner_text)
elif fund_b["stayer_penalty"] < fund_a["stayer_penalty"]:
    winner_text = "Fund B is more resilient under this scenario."
    st.success(winner_text)
else:
    winner_text = "Both funds are equally resilient under this scenario."
    st.info(winner_text)

status_col1, status_col2 = st.columns(2)

with status_col1:
    if status_a == "Stable":
        st.success(f"Fund A status: {status_a}")
    elif status_a == "Watchlist":
        st.warning(f"Fund A status: {status_a}")
    else:
        st.error(f"Fund A status: {status_a}")

with status_col2:
    if status_b == "Stable":
        st.success(f"Fund B status: {status_b}")
    elif status_b == "Watchlist":
        st.warning(f"Fund B status: {status_b}")
    else:
        st.error(f"Fund B status: {status_b}")

st.subheader("Liquidity Cliff Analysis")

cash_exhaust_a = find_cash_exhaustion_point(initial_aum, market_drop, cash_a)
cash_exhaust_b = find_cash_exhaustion_point(initial_aum, market_drop, cash_b)

cliff_a = find_liquidity_cliff(initial_aum, market_drop, cash_a, liquid_a, impact_a)
cliff_b = find_liquidity_cliff(initial_aum, market_drop, cash_b, liquid_b, impact_b)

cliff_col1, cliff_col2 = st.columns(2)

with cliff_col1:
    st.markdown("### Fund A")
    st.metric("Cash Exhaustion Point", f"{cash_exhaust_a:.2f}%")
    st.metric("Liquidity Cliff", "No cliff up to 100%" if cliff_a is None else f"{cliff_a:.2f}%")

with cliff_col2:
    st.markdown("### Fund B")
    st.metric("Cash Exhaustion Point", f"{cash_exhaust_b:.2f}%")
    st.metric("Liquidity Cliff", "No cliff up to 100%" if cliff_b is None else f"{cliff_b:.2f}%")

cliff_df = pd.DataFrame({
    "Fund": ["Fund A", "Fund B"],
    "Cash Exhaustion Point (%)": [round(cash_exhaust_a, 2), round(cash_exhaust_b, 2)],
    "Liquidity Cliff (%)": [
        "No cliff up to 100%" if cliff_a is None else round(cliff_a, 2),
        "No cliff up to 100%" if cliff_b is None else round(cliff_b, 2),
    ]
})

st.dataframe(cliff_df, use_container_width=True, hide_index=True)

st.subheader("Stress Test Summary Table")

summary_df = pd.DataFrame({
    "Metric": [
        "Post-Market AUM",
        "Investor Outflows",
        "Cash Used",
        "Liquid Sold",
        "Illiquid Sold",
        "Liquidity Loss",
        "Final AUM",
        "Stayer Penalty (%)",
        "Illiquid Dependency (%)",
        "Status"
    ],
    "Fund A": [
        round(fund_a["post_market_aum"], 2),
        round(fund_a["redemption_amount"], 2),
        round(fund_a["cash_used"], 2),
        round(fund_a["liquid_used"], 2),
        round(fund_a["illiquid_used"], 2),
        round(fund_a["impact_loss"], 2),
        round(fund_a["final_aum"], 2),
        round(fund_a["stayer_penalty"], 2),
        round(fund_a["illiquid_ratio"], 2),
        status_a
    ],
    "Fund B": [
        round(fund_b["post_market_aum"], 2),
        round(fund_b["redemption_amount"], 2),
        round(fund_b["cash_used"], 2),
        round(fund_b["liquid_used"], 2),
        round(fund_b["illiquid_used"], 2),
        round(fund_b["impact_loss"], 2),
        round(fund_b["final_aum"], 2),
        round(fund_b["stayer_penalty"], 2),
        round(fund_b["illiquid_ratio"], 2),
        status_b
    ]
})

st.dataframe(summary_df, use_container_width=True, hide_index=True)

st.subheader("Export Stress Test")

scenario_inputs = {
    "Initial AUM (₹)": initial_aum,
    "Market Drop (%)": market_drop,
    "Redemption Rate (%)": redemption_rate,
    "Fund A Cash Buffer (%)": cash_a,
    "Fund A Liquid Assets (%)": liquid_a,
    "Fund A Illiquid Price Impact": impact_a,
    "Fund B Cash Buffer (%)": cash_b,
    "Fund B Liquid Assets (%)": liquid_b,
    "Fund B Illiquid Price Impact": impact_b,
}

interpretation_text = (
    f"Fund A has a stayer penalty of {fund_a['stayer_penalty']:.2f}% and illiquid dependency of "
    f"{fund_a['illiquid_ratio']:.2f}%. Fund B has a stayer penalty of {fund_b['stayer_penalty']:.2f}% "
    f"and illiquid dependency of {fund_b['illiquid_ratio']:.2f}%. "
    f"Fund A cash exhaustion point is {cash_exhaust_a:.2f}% and liquidity cliff is "
    f"{'No cliff up to 100%' if cliff_a is None else f'{cliff_a:.2f}%'}; "
    f"Fund B cash exhaustion point is {cash_exhaust_b:.2f}% and liquidity cliff is "
    f"{'No cliff up to 100%' if cliff_b is None else f'{cliff_b:.2f}%'}."
)

csv_data = summary_df.to_csv(index=False).encode("utf-8")
pdf_data = build_pdf_bytes(summary_df, scenario_inputs, winner_text, interpretation_text, cliff_df)

export_col1, export_col2 = st.columns(2)

with export_col1:
    st.download_button(
        label="Download CSV Report",
        data=csv_data,
        file_name="crash_impact_engine_report.csv",
        mime="text/csv"
    )

with export_col2:
    st.download_button(
        label="Download PDF Report",
        data=pdf_data,
        file_name="crash_impact_engine_report.pdf",
        mime="application/pdf"
    )

st.subheader("Fund A vs Fund B Comparison")

comparison_df = pd.DataFrame({
    "Metric": [
        "Final AUM",
        "Liquidity Loss",
        "Stayer Penalty",
        "Illiquid Sale"
    ],
    "Fund A": [
        fund_a["final_aum"],
        fund_a["impact_loss"],
        fund_a["stayer_penalty"],
        fund_a["illiquid_used"]
    ],
    "Fund B": [
        fund_b["final_aum"],
        fund_b["impact_loss"],
        fund_b["stayer_penalty"],
        fund_b["illiquid_used"]
    ]
})

comparison_long = comparison_df.melt(
    id_vars="Metric",
    var_name="Fund",
    value_name="Value"
)

fig_compare = px.bar(
    comparison_long,
    x="Metric",
    y="Value",
    color="Fund",
    barmode="group",
    title="Headline Metric Comparison"
)

st.plotly_chart(fig_compare, use_container_width=True)

st.subheader("Sensitivity Comparison: Stayer Penalty vs Redemption Rate")

rows = []

for rr in np.linspace(0, 50, 100):
    sim_a = run_simulation(
        initial_aum,
        market_drop,
        rr,
        cash_a,
        liquid_a,
        impact_a
    )

    sim_b = run_simulation(
        initial_aum,
        market_drop,
        rr,
        cash_b,
        liquid_b,
        impact_b
    )

    rows.append({
        "Redemption Rate": rr,
        "Stayer Penalty": sim_a["stayer_penalty"],
        "Fund": "Fund A"
    })

    rows.append({
        "Redemption Rate": rr,
        "Stayer Penalty": sim_b["stayer_penalty"],
        "Fund": "Fund B"
    })

curve_df = pd.DataFrame(rows)

fig_curve = px.line(
    curve_df,
    x="Redemption Rate",
    y="Stayer Penalty",
    color="Fund",
    title="Stayer Penalty Curves"
)

st.plotly_chart(fig_curve, use_container_width=True)

st.subheader("Sensitivity Comparison: Illiquid Sale vs Redemption Rate")

rows2 = []

for rr in np.linspace(0, 50, 100):
    sim_a = run_simulation(
        initial_aum,
        market_drop,
        rr,
        cash_a,
        liquid_a,
        impact_a
    )

    sim_b = run_simulation(
        initial_aum,
        market_drop,
        rr,
        cash_b,
        liquid_b,
        impact_b
    )

    rows2.append({
        "Redemption Rate": rr,
        "Illiquid Sale": sim_a["illiquid_used"],
        "Fund": "Fund A"
    })

    rows2.append({
        "Redemption Rate": rr,
        "Illiquid Sale": sim_b["illiquid_used"],
        "Fund": "Fund B"
    })

illiquid_curve_df = pd.DataFrame(rows2)

fig_illiquid_curve = px.line(
    illiquid_curve_df,
    x="Redemption Rate",
    y="Illiquid Sale",
    color="Fund",
    title="Illiquid Sale Curves"
)

st.plotly_chart(fig_illiquid_curve, use_container_width=True)

st.subheader("Heatmaps")

heatmap_col1, heatmap_col2 = st.columns(2)

heat_rows_a = []
heat_rows_b = []

for md in np.linspace(0, 50, 26):
    for rr in np.linspace(0, 50, 26):
        sim_a = run_simulation(
            initial_aum,
            md,
            rr,
            cash_a,
            liquid_a,
            impact_a
        )
        sim_b = run_simulation(
            initial_aum,
            md,
            rr,
            cash_b,
            liquid_b,
            impact_b
        )

        heat_rows_a.append({
            "Market Drop": round(md, 2),
            "Redemption Rate": round(rr, 2),
            "Stayer Penalty": sim_a["stayer_penalty"]
        })

        heat_rows_b.append({
            "Market Drop": round(md, 2),
            "Redemption Rate": round(rr, 2),
            "Stayer Penalty": sim_b["stayer_penalty"]
        })

heat_df_a = pd.DataFrame(heat_rows_a)
heat_df_b = pd.DataFrame(heat_rows_b)

heat_pivot_a = heat_df_a.pivot(index="Market Drop", columns="Redemption Rate", values="Stayer Penalty")
heat_pivot_b = heat_df_b.pivot(index="Market Drop", columns="Redemption Rate", values="Stayer Penalty")

with heatmap_col1:
    fig_heat_a = px.imshow(
        heat_pivot_a,
        labels=dict(x="Redemption Rate (%)", y="Market Drop (%)", color="Stayer Penalty (%)"),
        title="Fund A Heatmap"
    )
    st.plotly_chart(fig_heat_a, use_container_width=True)

with heatmap_col2:
    fig_heat_b = px.imshow(
        heat_pivot_b,
        labels=dict(x="Redemption Rate (%)", y="Market Drop (%)", color="Stayer Penalty (%)"),
        title="Fund B Heatmap"
    )
    st.plotly_chart(fig_heat_b, use_container_width=True)

st.subheader("Interpretation")

st.markdown(
    f"""
    Under this scenario, **Fund A** has a stayer penalty of **{fund_a['stayer_penalty']:.2f}%** and illiquid dependency of **{fund_a['illiquid_ratio']:.2f}%**.

    **Fund B** has a stayer penalty of **{fund_b['stayer_penalty']:.2f}%** and illiquid dependency of **{fund_b['illiquid_ratio']:.2f}%**.

    Fund A cash exhaustion point is **{cash_exhaust_a:.2f}%** and liquidity cliff is **{"No cliff up to 100%" if cliff_a is None else f"{cliff_a:.2f}%"}**.

    Fund B cash exhaustion point is **{cash_exhaust_b:.2f}%** and liquidity cliff is **{"No cliff up to 100%" if cliff_b is None else f"{cliff_b:.2f}%"}**.
    """
)

with st.expander("Model Notes"):
    st.markdown("""
    ### How the model works
    1. Market value falls first.
    2. Investors redeem after the fall.
    3. The fund meets redemptions using:
       - cash first
       - then liquid assets (with friction)
       - then illiquid assets (forced selling)
    4. Asset sales create liquidity-induced losses.
    5. Remaining investors bear these losses via the stayer penalty.

    ### What the liquidity cliff means
    - Cash exhaustion point: redemption rate at which cash alone stops being enough.
    - Liquidity cliff: redemption rate at which illiquid asset sales begin.

    ### What the heatmaps show
    - How stayer penalty changes across combinations of market drop and redemption pressure.

    ### Limitations
    - Single-period model
    - No security-level portfolio modelling
    - Simplified market impact assumptions
    """)