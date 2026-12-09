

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

# UPSTOX TOKEN
ACCESS_TOKEN = st.secrets.get("UPSTOX_ACCESS_TOKEN", "")

st.title("📈 TRISHAKTI NIFTY SIGNAL SYSTEM")
st.caption("Automatic NIFTY 50 Technical Analysis")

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

    if df is None or len(df) < 30:
        st.error("Market data unavailable. Please try again.")
        st.stop()

    close = df["Close"]

    # EMA
    df["EMA9"] = close.ewm(
        span=9,
        adjust=False
    ).mean()

    df["EMA21"] = close.ewm(
        span=21,
        adjust=False
    ).mean()

    # RSI
    delta = close.diff()

    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()

    rs = gain / loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    # ATR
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

    if not np.isfinite(
        [price, ema9, ema21, rsi, atr]
    ).all():
        st.warning("Indicators are not ready. Refresh later.")
        st.stop()

    # MARKET OVERVIEW
    st.subheader("MARKET OVERVIEW")

    col1, col2, col3 = st.columns(3)

    col1.metric("NIFTY 50", f"{price:,.2f}")
    col2.metric("RSI", f"{rsi:.2f}")
    col3.metric("EMA 9", f"{ema9:,.2f}")

    st.divider()

    # TRADING SIGNAL
    bullish = (
        price > ema9 > ema21
        and 52 < rsi < 70
    )

    bearish = (
        price < ema9 < ema21
        and 30 < rsi < 48
    )

    strike = int(round(price / 50) * 50)

    st.subheader("AUTOMATIC TRADING SIGNAL")

    if bullish:
        signal = "BUY CE"
        stoploss = price - atr
        target = price + (1.5 * atr)
        st.success("🟢 BULLISH - BUY CE BIAS")

    elif bearish:
        signal = "BUY PE"
        stoploss = price + atr
        target = price - (1.5 * atr)
        st.error("🔴 BEARISH - BUY PE BIAS")

    else:
        signal = "NO TRADE TODAY"
        stoploss = None
        target = None
        st.warning("🟡 NO TRADE TODAY")

    st.write("Market: NIFTY 50")
    st.write("Signal:", signal)

    if signal != "NO TRADE TODAY":
        st.metric("Indicative ATM Strike", strike)
        st.metric("Spot Reference Entry", f"{price:.2f}")
        st.metric("Spot Stop Loss", f"{stoploss:.2f}")
        st.metric("Spot Target", f"{target:.2f}")

    st.divider()

    # MARKET INDICATORS
    st.subheader("MARKET INDICATORS")

    st.write(f"EMA 9: {ema9:.2f}")
    st.write(f"EMA 21: {ema21:.2f}")
    st.write(f"RSI: {rsi:.2f}")
    st.write(f"ATR: {atr:.2f}")

    st.line_chart(
        df[["Close", "EMA9", "EMA21"]]
    )

    st.divider()

    # UPSTOX OPTION CHAIN
    st.subheader("UPSTOX NIFTY OPTION CHAIN")

    if ACCESS_TOKEN:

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

                api_result = response.json()
st.write(api_result)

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

                if rows:
                    option_df = pd.DataFrame(rows)

                    option_df = option_df.sort_values(
                        "STRIKE"
                    )

                    st.dataframe(
                        option_df,
                        use_container_width=True,
                        hide_index=True
                    )

                else:
                    st.warning("Option Chain data is empty.")

            else:
                st.error(
                    f"Upstox API Error: {response.status_code}"
                )
                st.write(response.text)

        except Exception as e:
            st.error("Option Chain connection failed.")
            st.write(str(e))

    else:
        st.warning("Upstox token missing.")

    st.divider()

    st.caption(
        "Educational signals only. Data may be delayed. "
        "Entry, SL and Target are NIFTY spot levels, "
        "NOT option premiums. "
        "Option Chain data depends on Upstox API access. "
        "No automatic orders."
    )

except Exception as e:
    st.error("Data or calculation error.")
    st.write(str(e))
