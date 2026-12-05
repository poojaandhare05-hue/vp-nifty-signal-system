
import streamlit as st

st.set_page_config(
    page_title="Nifty Signal System",
    page_icon="📈",
    layout="wide"
)

st.title("📈 NIFTY SIGNAL SYSTEM")
st.caption("Mini VP | Nifty 50 Trading Dashboard")

st.divider()

st.subheader("Market Analysis")

market = st.selectbox(
    "Select Market",
    ["NIFTY 50", "BANK NIFTY"]
)

status = st.selectbox(
    "Market Structure",
    ["Bullish", "Bearish", "Sideways"]
)

st.divider()

st.subheader("Trading Signal")

signal = st.selectbox(
    "Select Signal",
    ["NO TRADE TODAY", "BUY CE", "BUY PE"]
)

col1, col2 = st.columns(2)

with col1:
    strike = st.number_input(
        "Strike Price",
        min_value=0,
        step=50
    )

    entry = st.number_input(
        "Entry Price",
        min_value=0.0
    )

    stoploss = st.number_input(
        "Stop Loss",
        min_value=0.0
    )

with col2:
    target = st.number_input(
        "Target Price",
        min_value=0.0
    )

    exit_price = st.number_input(
        "Exit Price",
        min_value=0.0
    )

    lot = st.number_input(
        "Quantity",
        min_value=1,
        value=1
    )

st.divider()

if st.button("GENERATE SIGNAL", use_container_width=True):

    if signal == "NO TRADE TODAY":
        st.warning("NO TRADE TODAY")

    elif strike <= 0 or entry <= 0 or stoploss <= 0 or target <= 0:
        st.error("Please enter valid trading values.")

    elif signal == "BUY CE" and not (stoploss < entry < target):
        st.error("Check Entry, Stop Loss and Target.")

    elif signal == "BUY PE" and not (stoploss < entry < target):
        st.error("Check Entry, Stop Loss and Target.")

    else:
        st.success("SIGNAL GENERATED")

        st.write("Market:", market)
        st.write("Structure:", status)
        st.write("Signal:", signal)
        st.write("Strike:", strike)
        st.write("Entry:", entry)
        st.write("Stop Loss:", stoploss)
        st.write("Target:", target)
        st.write("Exit:", exit_price)
        st.write("Quantity:", lot)

st.divider()

st.caption(
    "Mini VP | Signal dashboard only. "
    "No automatic orders. Educational use only."
)
