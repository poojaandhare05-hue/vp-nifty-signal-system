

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

st.title("📈 TRISHAKTI NIFTY SIGNAL SYSTEM")
st.caption("Market Analysis | Option Chain | CE / PE Signals")

# ---------------- TOKEN ----------------

try:
    ACCESS_TOKEN = st.secrets["UPSTOX_ACCESS_TOKEN"]
except Exception:
    ACCESS_TOKEN = ""

headers = {
    "Accept": "application/json",
    "Authorization": f"Bearer {ACCESS_TOKEN}"
}

# ---------------- MARKET DATA ----------------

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

    for col in ["Close", "High", "Low"]:
        if col not in df.columns:
            return None
        if isinstance(df[col], pd.DataFrame):
            df[col] = df[col].iloc[:, 0]

    df = df.dropna(subset=["Close", "High", "Low"])

    if len(df) < 25:
        return None

    return df


def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / period,
        min_periods=period
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / period,
        min_periods=period
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


# ---------------- LOAD MARKET ----------------

st.header("1. NIFTY MARKET ANALYSIS")

if st.button("🔄 REFRESH MARKET DATA"):
    st.cache_data.clear()

market = get_market_data()

market_ready = False

if market is not None:
    close = market["Close"]
    high = market["High"]
    low = market["Low"]

    price = float(close.iloc[-1])
    ema9 = float(close.ewm(span=9).mean().iloc[-1])
    ema21 = float(close.ewm(span=21).mean().iloc[-1])
    rsi = float(calculate_rsi(close).iloc[-1])

    atr = float(
        (high - low).rolling(14).mean().iloc[-1]
    )

    momentum = float(close.iloc[-1] - close.iloc[-3])

    market_ready = True

    c1, c2, c3 = st.columns(3)
    c1.metric("NIFTY PRICE", f"{price:.2f}")
    c2.metric("EMA 9", f"{ema9:.2f}")
    c3.metric("EMA 21", f"{ema21:.2f}")

    c4, c5, c6 = st.columns(3)
    c4.metric("RSI", f"{rsi:.2f}")
    c5.metric("ATR", f"{atr:.2f}")
    c6.metric("MOMENTUM", f"{momentum:.2f}")

    bullish = (
        price > ema9 > ema21
        and 52 <= rsi <= 68
        and momentum > 0
    )

    bearish = (
        price < ema9 < ema21
        and 32 <= rsi <= 48
        and momentum < 0
    )

    if bullish:
        market_trend = "BULLISH"
        st.success("Market Trend: BULLISH")
    elif bearish:
        market_trend = "BEARISH"
        st.error("Market Trend: BEARISH")
    else:
        market_trend = "SIDEWAYS"
        st.warning("Market Trend: SIDEWAYS / UNCLEAR")

else:
    st.warning("Market data not available. Please refresh.")
    market_trend = "SIDEWAYS"


# ---------------- OPTION CHAIN ----------------

st.divider()
st.header("2. LIVE OPTION CHAIN")

if not ACCESS_TOKEN:
    st.error("UPSTOX_ACCESS_TOKEN not found in Streamlit Secrets.")

if "option_rows" not in st.session_state:
    st.session_state.option_rows = []

if st.button("📊 LOAD OPTION CHAIN"):
    if not ACCESS_TOKEN:
        st.error("Please add your Upstox token in Secrets.")

    else:
        try:
            contract_response = requests.get(
                f"{BASE_URL}/option/contract",
                headers=headers,
                params={"instrument_key": INSTRUMENT},
                timeout=20
            )

            contract_response.raise_for_status()
            contracts = contract_response.json().get("data", [])

            expiries = sorted(set(
                item.get("expiry")
                for item in contracts
                if item.get("expiry")
                and item.get("expiry") >= date.today().isoformat()
            ))

            if not expiries:
                st.error("No upcoming expiry found.")

            else:
                expiry = expiries[0]

                chain_response = requests.get(
                    f"{BASE_URL}/option/chain",
                    headers=headers,
                    params={
                        "instrument_key": INSTRUMENT,
                        "expiry_date": expiry
                    },
                    timeout=20
                )

                chain_response.raise_for_status()
                option_data = chain_response.json().get("data", [])

                rows = []

                for item in option_data:
                    call = item.get("call_options") or {}
                    put = item.get("put_options") or {}

                    call_md = call.get("market_data") or {}
                    put_md = put.get("market_data") or {}

                    rows.append({
                        "STRIKE": item.get("strike_price"),
                        "CE LTP": call_md.get("ltp", 0),
                        "PE LTP": put_md.get("ltp", 0),
                        "CE OI": call_md.get("oi", 0),
                        "PE OI": put_md.get("oi", 0),
                        "CE VOLUME": call_md.get("volume", 0),
                        "PE VOLUME": put_md.get("volume", 0),
                        "PCR": item.get("pcr", 0)
                    })

                option_df = pd.DataFrame(rows)

                if not option_df.empty:
                    option_df["STRIKE"] = pd.to_numeric(
                        option_df["STRIKE"], errors="coerce"
                    )
                    option_df = option_df.dropna(
                        subset=["STRIKE"]
                    ).sort_values("STRIKE")

                    st.session_state.option_rows = option_df.to_dict(
                        orient="records"
                    )

                    st.session_state.option_spot = float(
                        option_data[0].get("underlying_spot_price", 0)
                    )

                    st.session_state.option_expiry = expiry

                    st.success("Option Chain Loaded Successfully")

                else:
                    st.error("Option Chain data is empty.")

        except Exception as e:
            st.error(f"Option Chain Error: {e}")


# ---------------- DISPLAY OPTION CHAIN ----------------

if st.session_state.option_rows:
    option_df = pd.DataFrame(st.session_state.option_rows)

    st.caption(
        f"Expiry: {st.session_state.option_expiry}"
    )

    st.dataframe(
        option_df,
        use_container_width=True,
        hide_index=True
    )

    st.metric(
        "OPTION CHAIN SPOT",
        f"{st.session_state.option_spot:.2f}"
    )


# ---------------- TRISHAKTI SIGNAL ENGINE ----------------

st.divider()
st.header("3. TRISHAKTI ADVANCED SIGNAL ENGINE")

if st.button("🚀 GENERATE NIFTY SIGNAL"):

    if not market_ready:
        st.warning("Market data is not ready. Refresh market data.")

    elif not st.session_state.option_rows:
        st.warning("First click LOAD OPTION CHAIN.")

    else:
        option_df = pd.DataFrame(st.session_state.option_rows)

        spot = st.session_state.option_spot

        strikes = sorted(
            option_df["STRIKE"].dropna().unique()
        )

        if len(strikes) < 3:
            st.warning("Not enough option strikes available.")

        else:
            atm = min(strikes, key=lambda x: abs(x - spot))

            atm_index = strikes.index(atm)

            nearby_strikes = strikes[
                max(0, atm_index - 1): atm_index + 2
            ]

            st.subheader("Three Strike Analysis")

            results = []

            if market_trend == "BULLISH":
                side = "CE"
                ltp_col = "CE LTP"
                volume_col = "CE VOLUME"
                oi_col = "CE OI"

            elif market_trend == "BEARISH":
                side = "PE"
                ltp_col = "PE LTP"
                volume_col = "PE VOLUME"
                oi_col = "PE OI"

            else:
                side = None

            if side:
                for strike in nearby_strikes:
                    row = option_df[
                        option_df["STRIKE"] == strike
                    ].iloc[0]

                    premium = float(row.get(ltp_col, 0) or 0)
                    volume = float(row.get(volume_col, 0) or 0)
                    oi = float(row.get(oi_col, 0) or 0)

                    distance = abs(strike - spot)

                    score = 0

                    if premium > 0:
                        score += 40

                    if volume > 0:
                        score += 20

                    if oi > 0:
                        score += 10

                    if distance == abs(atm - spot):
                        score += 20

                    if market_trend in ["BULLISH", "BEARISH"]:
                        score += 10

                    results.append({
                        "STRIKE": strike,
                        "OPTION": f"BUY {side}",
                        "PREMIUM": premium,
                        "VOLUME": volume,
                        "OI": oi,
                        "SCORE": score
                    })

            if not results:
                st.warning("NO TRADE TODAY")

            else:
                result_df = pd.DataFrame(results)

                st.dataframe(
                    result_df,
                    use_container_width=True,
                    hide_index=True
                )

                valid = result_df[
                    (result_df["PREMIUM"] > 0)
                    & (result_df["SCORE"] >= 70)
                ]

                if valid.empty:
                    st.warning("NO TRADE TODAY")
                    st.info(
                        "No suitable option premium or liquidity found."
                    )

                else:
                    best = valid.sort_values(
                        ["SCORE", "VOLUME"],
                        ascending=False
                    ).iloc[0]

                    entry = float(best["PREMIUM"])
                    stop_loss = round(entry * 0.80, 2)
                    target1 = round(entry * 1.20, 2)
                    target2 = round(entry * 1.35, 2)

                    st.success(
                        f"TRISHAKTI SIGNAL: {best['OPTION']}"
                    )

                    a, b, c = st.columns(3)

                    a.metric(
                        "SELECTED STRIKE",
                        f"{best['STRIKE']:.0f}"
                    )

                    b.metric(
                        "OPTION PREMIUM",
                        f"₹{entry:.2f}"
                    )

                    c.metric(
                        "SIGNAL SCORE",
                        f"{int(best['SCORE'])}/100"
                    )

                    d, e, f = st.columns(3)

                    d.metric("ENTRY", f"₹{entry:.2f}")
                    e.metric("STOP LOSS", f"₹{stop_loss:.2f}")
                    f.metric("TARGET 1", f"₹{target1:.2f}")

                    st.metric("TARGET 2", f"₹{target2:.2f}")

                    st.info(
                        "Signal is based on current market trend "
                        "and available option-chain data. "
                        "Premium levels are indicative, not guaranteed."
                    )

            if market_trend == "SIDEWAYS":
                st.warning("NO TRADE TODAY - Market trend unclear.")


# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "TRISHAKTI | Signal Only System | No Automatic Orders"
)

st.caption(
    "Use paper trading first. Signals can be wrong. "
    "Always verify live prices before making any decision."
)
