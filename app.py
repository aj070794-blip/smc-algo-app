import streamlit as st
import numpy as np
from scipy.stats import norm

# --- LOGO LINK ---
LOGO_URL = "https://githubusercontent.com"

st.set_page_config(
    page_title="THE TRADING WAVES - Option Analytics",
    page_icon=LOGO_URL,
    layout="wide"
)

# --- PRO ACCESS SETTINGS ---
PRO_ACCESS_CODE = "PRO2026"
PAYMENT_LINK = "https://rzp.io"

def calculate_greeks(S, K, T, r, sigma, option_type="CE"):
    if T <= 0 or sigma <= 0:
        return {"Delta": 0.0, "Theta": 0.0, "Gamma": 0.0, "Vega": 0.0}
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    gamma = norm.pdf(d1) / (S * sigma * np.sqrt(T))
    vega = S * norm.pdf(d1) * np.sqrt(T) / 100
    if option_type == "CE":
        delta = norm.cdf(d1)
        theta = (- (S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T)) - r * K * np.exp(-r * T) * norm.cdf(d2)) / 365
    else:
        delta = norm.cdf(d1) - 1
        theta = (- (S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T)) + r * K * np.exp(-r * T) * norm.cdf(d2)) / 365
    return {
        "Delta": round(delta, 2),
        "Theta": round(theta, 2),
        "Gamma": round(gamma, 4),
        "Vega": round(vega, 2)
    }

# --- HEADER & LOGO ---
col_logo, col_title = st.columns([1, 4])
with col_logo:
    st.image(LOGO_URL, width=110)
with col_title:
    st.title("THE TRADING WAVES")
    st.caption("Intraday & Swing Special • Option Chain, Greeks & Technical Confluence Calculator")

st.info("Educational & Analytical Tool: Yeh tool sirf mathematical calculations aur Option Greeks samajhne ke liye hai. Koi Buy/Sell tips nahi di jati.")

# --- PRO UNLOCK SECTION ---
with st.expander("Unlock PRO Features (Option Greeks & Risk-Reward Simulator)", expanded=True):
    user_code = st.text_input("Enter Pro Access Code (Payment ke baad mila code dalein):", type="password")
    is_pro = (user_code.strip() == PRO_ACCESS_CODE)
    if is_pro:
        st.success("PRO Version Unlocked! Sabhi features active hain.")
    else:
        st.write(f"Free Version Active: Basic OI & Technical check free hai. Full Greeks & Simulator ke liye Pro Code lein: [Get Pro Access]({PAYMENT_LINK})")

# --- SIDEBAR INPUTS ---
with st.sidebar:
    st.image(LOGO_URL, width=90)
    st.header("1. Market & Expiry Setup")
    asset_type = st.radio("Segment", ["INDEX", "F&O STOCK"])
    days_to_expiry = st.number_input("Days to Expiry", min_value=0, max_value=30, value=4 if asset_type == "INDEX" else 12)
    strike_step = st.number_input("Strike Step Size", min_value=1, value=50 if asset_type == "INDEX" else 10)

    st.header("2. Price & Technical Levels")
    spot_price = st.number_input("Spot Price", value=24200.0 if asset_type == "INDEX" else 1300.0, step=5.0)
    prev_close = st.number_input("Previous Candle / Day Close", value=spot_price - 25)
    vwap = st.number_input("VWAP", value=spot_price - 15)
    ema21 = st.number_input("EMA 21", value=spot_price - 10)
    ema50 = st.number_input("EMA 50", value=spot_price - 30)
    ema200 = st.number_input("EMA 200", value=spot_price - 80)

    st.header("3. Custom Risk-Reward Inputs")
    user_entry = st.number_input("Hypothetical Spot Entry", value=spot_price)
    user_sl = st.number_input("Hypothetical Spot Invalidation (SL)", value=spot_price - 40)

# --- MAIN PANEL INPUTS ---
col1, col2 = st.columns(2)
with col1:
    st.subheader("Open Interest (OI) & 4-Condition Analyzer")
    ce_oi = st.number_input("Call OI (Key Resistance)", value=1500000)
    ce_chg_oi = st.number_input("Call Change in OI", value=-120000)
    pe_oi = st.number_input("Put OI (Key Support)", value=2100000)
    pe_chg_oi = st.number_input("Put Change in OI", value=450000)

with col2:
    st.subheader("Option Strike & IV Simulator")
    custom_strike = st.number_input("Select Strike Price to Analyze", value=round(spot_price / strike_step) * strike_step, step=strike_step)
    option_side = st.selectbox("Option Type", ["CE (Call)", "PE (Put)"])
    iv_percent = st.number_input("Implied Volatility (IV %)", value=14.5, step=0.5)

# --- CALCULATION ENGINE ---
if st.button("Calculate Analysis", use_container_width=True):
    st.divider()
    
    # 1. Technical Alignment
    above_count = sum([spot_price > vwap, spot_price > ema21, spot_price > ema50, spot_price > ema200])
    if above_count == 4:
        tech_status = "Price VWAP aur sabhi EMAs (21, 50, 200) ke upar hai (Bullish Alignment)."
    elif above_count == 0:
        tech_status = "Price VWAP aur sabhi EMAs (21, 50, 200) ke neeche hai (Bearish Alignment)."
    else:
        tech_status = f"Mixed Technicals: Price {above_count}/4 indicators (VWAP/EMAs) ke upar hai."

    # 2. 4-Condition OI Buildup & PCR
    pcr = round(pe_oi / ce_oi, 2) if ce_oi > 0 else 0
    price_up = spot_price > prev_close
    if price_up and pe_chg_oi > 0 and ce_chg_oi <= 0:
        oi_status = f"Long Buildup + Short Covering (Bullish Support | PCR: {pcr})"
    elif price_up and ce_chg_oi < 0:
        oi_status = f"Short Covering (Fast Bullish Move | PCR: {pcr})"
    elif not price_up and ce_chg_oi > 0 and pe_chg_oi <= 0:
        oi_status = f"Short Buildup (Bearish Resistance | PCR: {pcr})"
    elif not price_up and pe_chg_oi < 0:
        oi_status = f"Long Unwinding (Bearish Exit | PCR: {pcr})"
    else:
        oi_status = f"Balanced / Neutral OI Activity (PCR: {pcr})"

    st.subheader("Free Analytical Summary")
    st.write(f"**Technical Indicator Status:** {tech_status}")
    st.write(f"**Option Chain 4-Condition OI:** {oi_status}")

    # 3. PRO Section
    if is_pro:
        opt_code = "CE" if "CE" in option_side else "PE"
        T = max(days_to_expiry, 0.5) / 365.0
        greeks = calculate_greeks(spot_price, custom_strike, T, 0.07, iv_percent / 100, opt_code)
        
        spot_risk = abs(user_entry - user_sl)
        est_premium_risk = round(spot_risk * abs(greeks["Delta"]), 2)
        est_reward_2x = round(est_premium_risk * 2, 2)

        st.subheader("PRO: Option Greeks Analysis")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Delta (Δ)", greeks["Delta"])
        c2.metric("Theta / Day (Θ)", f"₹{greeks['Theta']}")
        c3.metric("Gamma (Γ)", greeks["Gamma"])
        c4.metric("Vega (ν)", f"₹{greeks['Vega']}")

        st.subheader("PRO: Risk-to-Reward Simulator")
        r1, r2, r3 = st.columns(3)
        r1.metric("Spot Risk Points", f"{spot_risk} pts")
        r2.metric("Est. Premium Change at SL", f"-₹{est_premium_risk}")
        r3.metric("Est. Premium Change at 1:2 R:R", f"+₹{est_reward_2x}")
    else:
        st.warning("Option Greeks (Delta, Theta, Gamma, Vega) aur Risk-to-Reward Simulator dekhne ke liye upar PRO Access Code (PRO2026) dalein.")

    if asset_type == "F&O STOCK" and days_to_expiry <= 4:
        st.info("Educational Note: F&O Stocks expiry ke aakhiri 4 dinon mein physical settlement ke niyamon ke antargat aate hain.")

st.divider()
st.caption("© THE TRADING WAVES • Disclaimer: Yeh software sirf educational calculations aur scenario simulation pradan karta hai. Koi bhi trade lene se pehle apne SEBI-registered financial advisor se salah lein.")
