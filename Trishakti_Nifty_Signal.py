

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from datetime import date

st.set_page_config(
    page_title="Trishakti Nifty Signal System",
    page_icon="📈",
    layout="wide"
)

BASE_URL = "https://api.upstox.com/v2"
INSTRUMENT = "NSE_INDEX|Nifty 50"
ACCESS_TOKEN = st.secrets.get("UPSTOX_ACCESS_TOKEN", "")

st.title("📈 TRISHAKTI NIFTY SIGNAL SYSTEM")
st.caption("NIFTY 50 Technical Analysis & Option Chain")

if ACCESS_TOKEN:
    st.success("Upstox Token Loaded")
else:
    st.warning("Upstox Token Not Found")

# --------------------------------
# MARKET DATA
# --------------------------------

@st.cache_data(ttl=60)
def get_market_data():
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

    for col in ["Close", "High", "Low"]:
        if col not in df.columns:
            return None

        if isinstance(df[col], pd.DataFrame):
            df[col] = df[col].iloc[:, 0]

    return df.dropna(subset=["Close", "High", "Low"])


if st.button("🔄 REFRESH MARKET DATA"):
    st.cache_data.clear()

# --------------------------------
# TECHNICAL ANALYSIS
# --------------------------------

try:
    df = get_market_data()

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

        high_close = (
            df["High"] - close.shift()
        ).abs()

        low_close = (
            df["Low"] - close.shift()
        ).abs()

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

        if np.isfinite(
            [price, ema9, ema21, rsi, atr]
        ).all():

            st.subheader("📊 MARKET OVERVIEW")

            c1, c2, c3, c4 = st.columns(4)

            c1.metric("NIFTY 50", f"{price:,.2f}")
            c2.metric("RSI", f"{rsi:.2f}")
            c3.metric("EMA 9", f"{ema9:,.2f}")
            c4.metric("EMA 21", f"{ema21:,.2f}")

            bullish = (
                price > ema9 > ema21
                and 52 < rsi < 70
            )

            bearish = (
                price < ema9 < ema21
                and 30 < rsi < 48
            )

            strike = int(round(price / 50) * 50)

            st.divider()
            st.subheader("🚦 AUTOMATIC TRADING SIGNAL")

            if bullish:

                st.success("🟢 BULLISH MARKET - BUY CE BIAS")

                st.write("Signal: BUY CE")
                st.metric("ATM Strike", strike)
                st.metric("Spot Entry", f"{price:.2f}")
                st.metric("Spot Stop Loss", f"{price - atr:.2f}")
                st.metric("Spot Target", f"{price + 1.5 * atr:.2f}")

            elif bearish:

                st.error("🔴 BEARISH MARKET - BUY PE BIAS")

                st.write("Signal: BUY PE")
                st.metric("ATM Strike", strike)
                st.metric("Spot Entry", f"{price:.2f}")
                st.metric("Spot Stop Loss", f"{price + atr:.2f}")
                st.metric("Spot Target", f"{price - 1.5 * atr:.2f}")

            else:

                st.warning("🟡 NO TRADE TODAY")
                st.write("Wait for a clear market trend.")

            st.subheader("📈 MARKET INDICATORS")

            st.write(f"EMA 9: {ema9:.2f}")
            st.write(f"EMA 21: {ema21:.2f}")
            st.write(f"RSI: {rsi:.2f}")
            st.write(f"ATR: {atr:.2f}")

            st.line_chart(
                df[["Close", "EMA9", "EMA21"]]
            )

        else:
            st.warning("Indicators are not ready.")

    else:
        st.warning("NIFTY data unavailable. Refresh later.")

except Exception as e:
    st.error("Market Data Error")
    st.write(str(e))


st.divider()

# --------------------------------
# UPSTOX OPTION CHAIN
# --------------------------------

st.subheader("📊 UPSTOX NIFTY OPTION CHAIN")

if ACCESS_TOKEN:

    if st.button("🔄 LOAD OPTION CHAIN"):

        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {ACCESS_TOKEN}"
        }

        try:

            contract_response = requests.get(
                f"{BASE_URL}/option/contract",
                params={
                    "instrument_key": INSTRUMENT
                },
                headers=headers,
                timeout=25
            )

            if contract_response.status_code != 200:
                st.error("Contract API Error")
                st.write(contract_response.text)
                st.stop()

            contracts = contract_response.json().get("data", [])

            if not contracts:
                st.warning("No option contracts found.")
                st.stop()

            today = date.today()

            expiries = sorted({
                item.get("expiry")
                for item in contracts
                if item.get("expiry")
                and date.fromisoformat(item["expiry"]) >= today
            })

            if not expiries:
                st.warning("No upcoming expiry found.")
                st.stop()

            selected_expiry = expiries[0]

            st.info(f"Selected Expiry: {selected_expiry}")

            chain_response = requests.get(
                f"{BASE_URL}/option/chain",
                params={
                    "instrument_key": INSTRUMENT,
                    "expiry_date": selected_expiry
                },
                headers=headers,
                timeout=25
            )

            if chain_response.status_code != 200:
                st.error("Option Chain API Error")
                st.write(chain_response.text)
                st.stop()

            result = chain_response.json()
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

                option_df["STRIKE"] = pd.to_numeric(
                    option_df["STRIKE"], errors="coerce"
                )

                option_df["CE OI"] = pd.to_numeric(
                    option_df["CE OI"], errors="coerce"
                ).fillna(0)

                option_df["PE OI"] = pd.to_numeric(
                    option_df["PE OI"], errors="coerce"
                ).fillna(0)

                option_df = option_df.dropna(
                    subset=["STRIKE"]
                ).sort_values("STRIKE")

                if option_df.empty:
                    st.warning("Option Chain is empty.")
                    st.stop()

                total_ce_oi = option_df["CE OI"].sum()
                total_pe_oi = option_df["PE OI"].sum()

                pcr = (
                    total_pe_oi / total_ce_oi
                    if total_ce_oi > 0 else 0
                )

                max_ce = option_df.loc[
                    option_df["CE OI"].idxmax()
                ]

                max_pe = option_df.loc[
                    option_df["PE OI"].idxmax()
                ]

                spot = option_data[0].get(
                    "underlying_spot_price"
                )

                st.divider()
                st.subheader("📊 TRISHAKTI OI ANALYSIS")

                c1, c2, c3 = st.columns(3)

                c1.metric("TOTAL CE OI", f"{total_ce_oi:,.0f}")
                c2.metric("TOTAL PE OI", f"{total_pe_oi:,.0f}")
                c3.metric("PCR", f"{pcr:.2f}")

                st.write(
                    "Highest CE OI Strike:",
                    max_ce["STRIKE"]
                )

                st.write(
                    "Highest PE OI Strike:",
                    max_pe["STRIKE"]
                )

                if spot is not None:

                    atm = option_df.iloc[
                        (
                            option_df["STRIKE"] - float(spot)
                        ).abs().argmin()
                    ]["STRIKE"]

                    st.metric("ATM STRIKE", f"{atm:.0f}")

                if pcr > 1:
                    st.success("Put OI higher - Bullish support bias")

                elif 0 < pcr < 1:
                    st.warning("Call OI higher - Bearish resistance bias")

                else:
                    st.info("OI bias unavailable")

                st.success("Option Chain Loaded Successfully")

                st.dataframe(
                    option_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:
                st.warning("Option Chain data is empty.")
                st.json(result)

        except Exception as e:
            st.error("Option Chain connection failed.")
            st.write(str(e))

    else:
        st.info("Click LOAD OPTION CHAIN to get data.")

else:
    st.warning("Check UPSTOX_ACCESS_TOKEN in Secrets.")

# --------------------------------
# FOOTER
# --------------------------------

st.divider()

st.caption(
    "Educational signals only. No automatic orders. "
    "Entry, Stop Loss and Target are NIFTY spot levels, "
    "not option premiums. Verify data before making decisions."
)
