# Crash Impact Engine

A liquidity stress-testing simulator for mutual funds under redemption pressure.

## What it does
- Models market shock + investor outflows
- Uses cash, liquid assets, and illiquid assets in order
- Estimates liquidity-induced loss
- Calculates stayer penalty for remaining investors
- Compares two funds under the same stress scenario

## Built with
- Python
- Streamlit
- Pandas
- Plotly
- NumPy

## Run locally
```bash
pip install streamlit pandas plotly numpy
streamlit run app.py