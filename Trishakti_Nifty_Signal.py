

import streamlit as st
import pandas as pd
import numpy as np
import requests
import yfinance as yf
from datetime import datetime

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="TRISHAKTI NIFTY SIGNAL SYSTEM",
    page_icon="📈",
    layout="wide"
)

BASE_URL = "https://api.upstox.com/v2"
INSTRUMENT = "NSE_INDEX|Nifty 50"

# ---------------- DESIGN ----------------
st.markdown("""
<style>
.stApp {background-color:#08111f;color:white;}
h1 {color:#00d4ff;}
h2,h3 {color:#ffffff;}
[data-testid="stMetric"] {
    background:#14243a;
    padding:15px;
    border-radius:12px;
}
</style>
""", unsafe_allow_html=True)

st.title("🚀 TRISHAKTI NIFTY SIGNAL SYSTEM")
st.caption("AI-STYLE MARKET ANALYSIS | OPTION CHAIN | CE / PE SIGNALS")
st.info("SIGNAL ONLY — NO AUTOMATIC ORDERS")

# ---------------- SESSION STATE ----------------
if "option_rows" not in st.session_state:
    st.session_state.option_rows = []

if "option_spot" not in st.session_state:
    st.session_state.option_spot = 0.0

if "market_data" not in st.session_state:
    st.session_state.market_data = None

# ---------------- TOKEN ----------------
try:
    ACCESS_TOKEN = st.secrets["UPSTOX_ACCESS_TOKEN"]
except Exception:
    ACCESS_TOKEN = ""

headers = {
    "Accept": "application/json",
    "Authorization": f"Bearer {ACCESS_TOKEN}"
}

# ---------------- MARKET ANALYSIS ----------------
@st.cache_data(ttl=60)
def get_market_data():
    df = yf.download(
        "^NSEI",
        period="5d",
        interval="15m",
        progress=False
    )

    if df.empty:
        return None

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.dropna(subset=["Close"]).copy()

    df["EMA9"] = df["Close"].ewm(span=9).mean()
    df["EMA21"] = df["Close"].ewm(span=21).mean()

    delta = df["Close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    df["Momentum"] = df["Close"].diff(3)

    df = df.dropna()

    if len(df) < 25:
        return None

    return df


st.header("1. MARKET ANALYSIS")

if st.button("🔄 REFRESH MARKET DATA"):
    get_market_data.clear()

try:
    market = get_market_data()

    if market is None:
        st.session_state.market_data = None
        st.error("Market data unavailable. Please try again.")
        market_ready = False
    else:
        st.session_state.market_data = market
        market_ready = True

except Exception as e:
    st.session_state.market_data = None
    st.error(f"Market error: {e}")
    market_ready = False

if market_ready:
    latest = market.iloc[-1]

    price = float(latest["Close"])
    ema9 = float(latest["EMA9"])
    ema21 = float(latest["EMA21"])
    rsi = float(latest["RSI"])
    momentum = float(latest["Momentum"])

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("NIFTY 50", f"{price:,.2f}")
    c2.metric("EMA 9", f"{ema9:,.2f}")
    c3.metric("EMA 21", f"{ema21:,.2f}")
    c4.metric("RSI", f"{rsi:.2f}")
    c5.metric("MOMENTUM", f"{momentum:.2f}")

    if ema9 > ema21 and rsi > 55:
        trend = "BULLISH"
        st.success("🟢 MARKET TREND: BULLISH")
    elif ema9 < ema21 and rsi < 45:
        trend = "BEARISH"
        st.error("🔴 MARKET TREND: BEARISH")
    else:
        trend = "SIDEWAYS / UNCLEAR"
        st.warning("🟡 MARKET TREND: UNCLEAR")

else:
    st.warning("Refresh market data before generating a signal.")

# ---------------- OPTION CHAIN ----------------
st.divider()
st.header("2. UPSTOX OPTION CHAIN")

if st.button("📊 LOAD OPTION CHAIN"):
    if not ACCESS_TOKEN:
        st.error("UPSTOX_ACCESS_TOKEN missing in Streamlit Secrets.")
    else:
        try:
            response = requests.get(
                f"{BASE_URL}/option/chain",
                headers=headers,
                params={
                    "instrument_key": INSTRUMENT,
                    "expiry_date": "current_week"
                },
                timeout=20
            )

            result = response.json()

            if response.status_code != 200:
                st.error(f"Upstox API Error: {result}")
                st.session_state.option_rows = []
            elif result.get("status") != "success":
                st.error(f"Option Chain Error: {result}")
                st.session_state.option_rows = []
            else:
                rows = []

                for item in result.get("data", []):
                    call = item.get("call_options") or {}
                    put = item.get("put_options") or {}

                    call_data = call.get("market_data") or {}
                    put_data = put.get("market_data") or {}

                    rows.append({
                        "STRIKE": float(item.get("strike_price", 0)),
                        "CE LTP": float(call_data.get("ltp") or 0),
                        "CE VOLUME": float(call_data.get("volume") or 0),
                        "CE OI": float(call_data.get("oi") or 0),
                        "PE LTP": float(put_data.get("ltp") or 0),
                        "PE VOLUME": float(put_data.get("volume") or 0),
                        "PE OI": float(put_data.get("oi") or 0)
                    })

                if rows:
                    st.session_state.option_rows = rows
                    st.session_state.option_spot = float(
                        result["data"][0].get("underlying_spot_price") or 0
                    )
                    st.success("✅ OPTION CHAIN LOADED SUCCESSFULLY")
                else:
                    st.session_state.option_rows = []
                    st.warning("Option chain data is empty.")

        except Exception as e:
            st.error(f"Option Chain Error: {e}")

if st.session_state.option_rows:
    option_df = pd.DataFrame(st.session_state.option_rows)

    st.metric("OPTION CHAIN SPOT", f"₹{st.session_state.option_spot:,.2f}")

    st.dataframe(
        option_df,
        use_container_width=True,
        hide_index=True
    )

# ---------------- SIGNAL ENGINE ----------------
st.divider()
st.header("3. TRISHAKTI ADVANCED SIGNAL ENGINE")

if st.button("🚀 GENERATE NIFTY SIGNAL", use_container_width=True):

    if not market_ready:
        st.warning("Market data unavailable. Refresh first.")

    elif not st.session_state.option_rows:
        st.warning("Please LOAD OPTION CHAIN first.")

    else:
        option_df = pd.DataFrame(st.session_state.option_rows)
        spot = st.session_state.option_spot

        bullish_score = sum([
            price > ema9,
            ema9 > ema21,
            rsi > 50,
            momentum > 0
        ])

        bearish_score = sum([
            price < ema9,
            ema9 < ema21,
            rsi < 50,
            momentum < 0
        ])

        if bullish_score >= 3:
            side = "CE"
        elif bearish_score >= 3:
            side = "PE"
        else:
            side = None

        if side is None:
            st.warning("⏳ NO TRADE TODAY — WAIT FOR CONFIRMATION")

        else:
            ltp_col = f"{side} LTP"
            vol_col = f"{side} VOLUME"

            valid = option_df[
                (option_df[ltp_col] > 0) &
                (option_df[vol_col] > 0)
            ].copy()

            valid["DISTANCE"] = abs(valid["STRIKE"] - spot)
            valid = valid.sort_values("DISTANCE")

            # ATM and nearby 3 strikes
            nearby = valid.head(3)

            st.subheader(f"NEAR ATM {side} CONTRACTS")
            st.dataframe(nearby, use_container_width=True)

            if not nearby.empty:
                best = nearby.sort_values(
                    vol_col, ascending=False
                ).iloc[0]

                entry = float(best[ltp_col])
                sl = round(entry * 0.90, 2)
                target1 = round(entry * 1.15, 2)
                target2 = round(entry * 1.25, 2)

                st.success(f"🟢 TRISHAKTI SIGNAL: BUY {side}")

                a, b, c = st.columns(3)
                a.metric("STRIKE", int(best["STRIKE"]))
                b.metric("OPTION TYPE", side)
                c.metric("ENTRY", f"₹{entry:.2f}")

                d, e = st.columns(2)
                d.metric("STOP LOSS", f"₹{sl:.2f}")
                e.metric("TARGET 1", f"₹{target1:.2f}")

                st.metric("TARGET 2", f"₹{target2:.2f}")

                st.caption(
                    "Signal is educational and requires manual verification. "
                    "No automatic orders are placed."
                )

            else:
                st.warning("NO TRADE — LIQUIDITY UNAVAILABLE")

# ---------------- FOOTER ----------------
st.divider()
st.caption(
    "TRISHAKTI NIFTY SIGNAL SYSTEM | "
    "Market Analysis • Option Chain • CE/PE Signals"
)
st.caption("NO AUTOMATIC ORDERS | VERIFY ALL SIGNALS BEFORE ANY DECISION")
