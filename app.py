import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np

# -------------------------
# PAGE CONFIG
# -------------------------
st.set_page_config(page_title="Crash Impact Engine", layout="wide")

# -------------------------
# CORE MODEL FUNCTION
# -------------------------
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

    # Only 70% of liquid assets assumed usable immediately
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

# -------------------------
# TITLE
# -------------------------
st.title("Crash Impact Engine")
st.write("Compares how two mutual funds behave under the same market shock and redemption pressure.")

# -------------------------
# GLOBAL SCENARIO INPUTS
# -------------------------
st.sidebar.header("Market Scenario")

initial_aum = st.sidebar.number_input("Initial AUM (₹)", value=1000.0)
market_drop = st.sidebar.slider("Market Drop (%)", 0, 50, 25)
redemption_rate = st.sidebar.slider("Redemption Rate (%)", 0, 50, 25)

# -------------------------
# FUND A INPUTS
# -------------------------
st.sidebar.subheader("Fund A Profile")
cash_a = st.sidebar.slider("Fund A Cash Buffer (%)", 0, 50, 10)
liquid_a = st.sidebar.slider("Fund A Liquid Assets (%)", 0, 100, 60)
impact_a = st.sidebar.slider("Fund A Illiquid Price Impact", 0.0, 1.0, 0.20)

# -------------------------
# FUND B INPUTS
# -------------------------
st.sidebar.subheader("Fund B Profile")
cash_b = st.sidebar.slider("Fund B Cash Buffer (%)", 0, 50, 5)
liquid_b = st.sidebar.slider("Fund B Liquid Assets (%)", 0, 100, 20)
impact_b = st.sidebar.slider("Fund B Illiquid Price Impact", 0.0, 1.0, 0.40)

# -------------------------
# RUN BOTH FUNDS
# -------------------------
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

# -------------------------
# TOP COMPARISON METRICS
# -------------------------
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

# -------------------------
# WHO HOLDS UP BETTER
# -------------------------
st.subheader("Which Fund Holds Up Better?")

if fund_a["stayer_penalty"] < fund_b["stayer_penalty"]:
    st.success("Fund A is more resilient under this stress scenario.")
elif fund_b["stayer_penalty"] < fund_a["stayer_penalty"]:
    st.success("Fund B is more resilient under this stress scenario.")
else:
    st.info("Both funds are equally resilient under this scenario.")

# -------------------------
# COMPARISON BAR CHART
# -------------------------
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
    title="Fund A vs Fund B Comparison"
)

st.plotly_chart(fig_compare, use_container_width=True)

# -------------------------
# STAYER PENALTY CURVES
# -------------------------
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

# -------------------------
# ILQUID SALE CURVES
# -------------------------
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

# -------------------------
# INTERPRETATION
# -------------------------
st.subheader("Interpretation")

st.markdown(
    f"""
    - **Fund A** stayer penalty: **{fund_a['stayer_penalty']:.2f}%**
    - **Fund B** stayer penalty: **{fund_b['stayer_penalty']:.2f}%**
    - **Fund A** illiquid dependency: **{fund_a['illiquid_ratio']:.2f}%**
    - **Fund B** illiquid dependency: **{fund_b['illiquid_ratio']:.2f}%**
    """
)

# -------------------------
# MODEL NOTES
# -------------------------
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

    ### What comparison mode shows
    - Which fund structure is more resilient
    - How liquidity buffers delay forced selling
    - How different fund profiles respond to identical redemption pressure

    ### Limitations
    - Single-period model
    - No security-level portfolio modelling
    - Simplified market impact assumptions
    """)