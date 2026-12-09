

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests

st.set_page_config(
    page_title="Trishakti Nifty Signal System",
    page_icon="📈",
    layout="wide"
)

ACCESS_TOKEN = st.secrets.get("UPSTOX_ACCESS_TOKEN", "")

st.title("📈 TRISHAKTI NIFTY SIGNAL SYSTEM")
st.caption("NIFTY 50 Technical Analysis & Option Chain")

if ACCESS_TOKEN:
    st.success("Upstox Token Loaded")
else:
    st.warning("Upstox Token Not Found")

st.divider()

# NIFTY MARKET DATA
@st.cache_data(ttl=60)
def get_data():
    df = yf.download(
        "^NSEI",
        period="5d",
        interval="15m",
        progress=False,
        auto_adjust=False
    )

    if df.empty:
        return None

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    return df.dropna()


if st.button("🔄 REFRESH MARKET DATA"):
    st.cache_data.clear()

try:
    df = get_data()

    if df is not None and len(df) >= 30:

        close = df["Close"]

        df["EMA9"] = close.ewm(
            span=9, adjust=False
        ).mean()

        df["EMA21"] = close.ewm(
            span=21, adjust=False
        ).mean()

        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()

        rs = gain / loss.replace(0, np.nan)
        df["RSI"] = 100 - (100 / (1 + rs))

        high_low = df["High"] - df["Low"]
        high_close = (df["High"] - close.shift()).abs()
        low_close = (df["Low"] - close.shift()).abs()

        tr = pd.concat(
            [high_low, high_close, low_close],
            axis=1
        ).max(axis=1)

        df["ATR"] = tr.rolling(14).mean()

        latest = df.iloc[-1]

        price = float(latest["Close"])
        ema9 = float(latest["EMA9"])
        ema21 = float(latest["EMA21"])
        rsi = float(latest["RSI"])
        atr = float(latest["ATR"])

        if np.isfinite([price, ema9, ema21, rsi, atr]).all():

            st.subheader("MARKET OVERVIEW")

            c1, c2, c3 = st.columns(3)
            c1.metric("NIFTY 50", f"{price:,.2f}")
            c2.metric("RSI", f"{rsi:.2f}")
            c3.metric("EMA 9", f"{ema9:,.2f}")

            bullish = price > ema9 > ema21 and 52 < rsi < 70
            bearish = price < ema9 < ema21 and 30 < rsi < 48

            strike = int(round(price / 50) * 50)

            st.subheader("AUTOMATIC TRADING SIGNAL")

            if bullish:
                st.success("🟢 BULLISH - BUY CE BIAS")
                st.write("Signal: BUY CE")
                st.metric("Indicative ATM Strike", strike)
                st.metric("Spot Reference Entry", f"{price:.2f}")
                st.metric("Spot Stop Loss", f"{price - atr:.2f}")
                st.metric("Spot Target", f"{price + 1.5 * atr:.2f}")

            elif bearish:
                st.error("🔴 BEARISH - BUY PE BIAS")
                st.write("Signal: BUY PE")
                st.metric("Indicative ATM Strike", strike)
                st.metric("Spot Reference Entry", f"{price:.2f}")
                st.metric("Spot Stop Loss", f"{price + atr:.2f}")
                st.metric("Spot Target", f"{price - 1.5 * atr:.2f}")

            else:
                st.warning("🟡 NO TRADE TODAY")

            st.subheader("MARKET INDICATORS")
            st.write(f"EMA 9: {ema9:.2f}")
            st.write(f"EMA 21: {ema21:.2f}")
            st.write(f"RSI: {rsi:.2f}")
            st.write(f"ATR: {atr:.2f}")

            st.line_chart(df[["Close", "EMA9", "EMA21"]])

        else:
            st.warning("Indicators are not ready. Refresh later.")

    else:
        st.warning("NIFTY market data is unavailable. Try refreshing.")

except Exception as e:
    st.error("NIFTY data error.")
    st.write(str(e))


st.divider()

# UPSTOX OPTION CHAIN
st.subheader("📊 UPSTOX NIFTY OPTION CHAIN")

if ACCESS_TOKEN:

    if st.button("🔄 LOAD OPTION CHAIN"):

        try:
            url = "https://api.upstox.com/v2/option/chain"

            params = {
                "instrument_key": "NSE_INDEX|Nifty 50",
                "expiry_date": "current_week"
            }

            headers = {
                "Accept": "application/json",
                "Authorization": f"Bearer {ACCESS_TOKEN}"
            }

            response = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=20
            )

            if response.status_code == 200:

                result = response.json()
                option_data = result.get("data", [])

                if option_data:

                    rows = []

                    for item in option_data:

                        call = item.get("call_options") or {}
                        put = item.get("put_options") or {}

                        call_md = call.get("market_data") or {}
                        put_md = put.get("market_data") or {}

                        rows.append({
                            "CE OI": call_md.get("oi"),
                            "CE LTP": call_md.get("ltp"),
                            "STRIKE": item.get("strike_price"),
                            "PE LTP": put_md.get("ltp"),
                            "PE OI": put_md.get("oi"),
                            "PCR": item.get("pcr")
                        })

                    option_df = pd.DataFrame(rows)
                    option_df = option_df.sort_values("STRIKE")

                    st.success("Option Chain Loaded Successfully")

                    st.dataframe(
                        option_df,
                        use_container_width=True,
                        hide_index=True
                    )

                else:
                    st.warning("Option Chain data is empty.")
                    st.write("API response:")
                    st.json(result)

            else:
                st.error(f"Upstox API Error: {response.status_code}")
                st.write(response.text)

        except Exception as e:
            st.error("Option Chain connection failed.")
            st.write(str(e))

    else:
        st.info("Click LOAD OPTION CHAIN to get data.")

else:
    st.warning("Please check UPSTOX_ACCESS_TOKEN in Streamlit Secrets.")

st.divider()

st.caption(
    "Educational signals only. No automatic orders. "
    "Entry, Stop Loss and Target are NIFTY spot levels, "
    "not option premiums. Verify data before making decisions."
)
