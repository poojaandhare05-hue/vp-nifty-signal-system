

st.divider()
st.header("3. TRISHAKTI ADVANCED SIGNAL ENGINE")

if st.button("🚀 GENERATE NIFTY SIGNAL"):

    if not market_ready:
        st.warning("Market data unavailable. Please refresh.")

    elif not st.session_state.get("option_rows"):
        st.warning("Please LOAD OPTION CHAIN First.")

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
            st.warning("NO TRADE TODAY - WAIT FOR CONFIRMATION")

        else:
            ltp_col = f"{side} LTP"
            vol_col = f"{side} VOLUME"

            valid = option_df[
                (option_df[ltp_col] > 0) &
                (option_df[vol_col] > 0)
            ].copy()

            if not valid.empty:
                valid["DISTANCE"] = abs(valid["STRIKE"] - spot)
                best = valid.sort_values("DISTANCE").iloc[0]

                entry = float(best[ltp_col])
                sl = round(entry * 0.90, 2)
                target1 = round(entry * 1.15, 2)
                target2 = round(entry * 1.25, 2)

                st.success(f"TRISHAKTI SIGNAL: BUY {side}")
                st.metric("STRIKE", int(best["STRIKE"]))
                st.metric("ENTRY", f"₹{entry:.2f}")
                st.metric("STOP LOSS", f"₹{sl:.2f}")
                st.metric("TARGET 1", f"₹{target1:.2f}")
                st.metric("TARGET 2", f"₹{target2:.2f}")

            else:
                st.warning("NO TRADE - Liquidity unavailable")
