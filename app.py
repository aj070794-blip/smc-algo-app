import streamlit as st
import numpy as np
from scipy.stats import norm
from SmartApi import SmartConnect
import pyotp
from streamlit_autorefresh import st_autorefresh

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="THE TRADING WAVES - Auto Live Analyzer",
    layout="wide"
)

# --- STOCK & INDEX MASTER DICTIONARY ---
SYMBOLS = {
    "Nifty 50": {"token": "99926000", "symbol": "Nifty 50", "step": 50, "lot": 75},
    "Bank Nifty": {"token": "99926009", "symbol": "Nifty Bank", "step": 100, "lot": 30},
    "Reliance": {"token": "2885", "symbol": "RELIANCE-EQ", "step": 20, "lot": 250},
    "HDFC Bank": {"token": "1333", "symbol": "HDFCBANK-EQ", "step": 10, "lot": 550},
    "ICICI Bank": {"token": "4963", "symbol": "ICICIBANK-EQ", "step": 10, "lot": 700},
    "SBI": {"token": "3045", "symbol": "SBIN-EQ", "step": 5, "lot": 750},
    "TCS": {"token": "11536", "symbol": "TCS-EQ", "step": 50, "lot": 175},
    "Infosys": {"token": "1594", "symbol": "INFY-EQ", "step": 20, "lot": 400},
    "Tata Motors": {"token": "3456", "symbol": "TATAMOTORS-EQ", "step": 10, "lot": 550},
}

# --- GREEKS & PRICING FUNCTION ---
def calculate_greeks(S, K, T, r, sigma, option_type):
    if T <= 0 or sigma <= 0:
        return {"Price": 0.0, "Delta": 0.0, "Theta": 0.0, "Gamma": 0.0, "Vega": 0.0}
    
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    
    if option_type == "CE (Call)":
        price = S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
        delta = norm.cdf(d1)
        theta = (- (S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T)) - r * K * np.exp(-r * T) * norm.cdf(d2)) / 365.0
    else:
        price = K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
        delta = norm.cdf(d1) - 1
        theta = (- (S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T)) + r * K * np.exp(-r * T) * norm.cdf(-d2)) / 365.0
        
    gamma = norm.pdf(d1) / (S * sigma * np.sqrt(T))
    vega = (S * norm.pdf(d1) * np.sqrt(T)) / 100.0
    
    return {
        "Price": round(price, 2),
        "Delta": round(delta, 3),
        "Theta": round(theta, 2),
        "Gamma": round(gamma, 5),
        "Vega": round(vega, 2)
    }

# --- SIDEBAR SETTINGS ---
st.sidebar.header("⚙️ Auto-Live Settings")
asset_choice = st.sidebar.selectbox("Select Index / Stock", list(SYMBOLS.keys()))
asset_info = SYMBOLS[asset_choice]

auto_refresh = st.sidebar.toggle("🔄 Auto-Refresh Live Data (10s)", value=True)
if auto_refresh:
    st_autorefresh(interval=10000, key="live_market_refresh")

# --- AUTO LOGIN FROM SECRETS ---
api_key = st.secrets.get("API_KEY", "")
client_id = st.secrets.get("CLIENT_ID", "")
pin = st.secrets.get("PIN", "")
totp_secret = st.secrets.get("TOTP_SECRET", "")

if 'smart_obj' not in st.session_state:
    st.session_state['smart_obj'] = None
if 'market_data' not in st.session_state:
    st.session_state['market_data'] = {"ltp": 24200.0, "open": 24150.0, "high": 24250.0, "low": 24100.0, "close": 24120.0}

# अपने आप लॉगिन करना (अगर Secrets सेव हैं)
if st.session_state['smart_obj'] is None and api_key and client_id and pin and totp_secret:
    try:
        obj = SmartConnect(api_key=api_key)
        totp = pyotp.TOTP(totp_secret).now()
        session = obj.generateSession(client_id, pin, totp)
        if session['status']:
            st.session_state['smart_obj'] = obj
    except Exception as e:
        st.sidebar.error(f"Auto-Login Error: {e}")

# अपने आप लाइव डेटा लाना
if st.session_state['smart_obj'] is not None:
    try:
        obj = st.session_state['smart_obj']
        quote_res = obj.getMarketData("FULL", {"NSE": [asset_info["token"]]})
        if quote_res['status'] and quote_res['data']['fetched']:
            q = quote_res['data']['fetched'][0]
            st.session_state['market_data'] = {
                "ltp": float(q['ltp']),
                "open": float(q['open']),
                "high": float(q['high']),
                "low": float(q['low']),
                "close": float(q['close'])
            }
        else:
            ltp_res = obj.ltpData("NSE", asset_info["symbol"], asset_info["token"])
            st.session_state['market_data']['ltp'] = float(ltp_res['data']['ltp'])
    except Exception:
        # सेशन एक्सपायर होने पर रीसेट करें ताकि अगली बार फिर लॉगिन हो जाए
        st.session_state['smart_obj'] = None

# --- MAIN HEADER & LIVE MARKET BAR ---
st.title(f"🌊 THE TRADING WAVES - {asset_choice} Auto Analyzer")

if st.session_state['smart_obj'] is not None:
    st.success(f"🟢 AUTO-LIVE CONNECTED | **{asset_choice}** | Lot Size: **{asset_info['lot']}** | Auto-Refresh: **{'ON (10s)' if auto_refresh else 'OFF'}**")
else:
    st.warning("⚠️ Auto-Login के लिए Streamlit Secrets में API_KEY, CLIENT_ID, PIN और TOTP_SECRET सेव करें।")

m_data = st.session_state['market_data']
net_chg = round(m_data['ltp'] - m_data['close'], 2)
pct_chg = round((net_chg / m_data['close']) * 100, 2) if m_data['close'] > 0 else 0.0

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Live Spot (LTP)", f"₹{m_data['ltp']}", f"{net_chg} ({pct_chg}%)")
m2.metric("Day Open", f"₹{m_data['open']}")
m3.metric("Day High", f"₹{m_data['high']}")
m4.metric("Day Low", f"₹{m_data['low']}")
m5.metric("Prev Close", f"₹{m_data['close']}")

# --- SECTION 1: OPEN INTEREST (OI) ANALYZER ---
st.divider()
st.header("1. Open Interest (OI) Analyzer")
col1, col2 = st.columns(2)

with col1:
    call_oi = st.number_input("Call OI (Key Resistance)", value=1500000, step=50000)
    call_chg_oi = st.number_input("Call Change in OI", value=-120000, step=10000)
    volume = st.number_input("Strike Volume", value=15000, step=1000)

with col2:
    put_oi = st.number_input("Put OI (Key Support)", value=2100000, step=50000)
    put_chg_oi = st.number_input("Put Change in OI", value=450000, step=10000)
    pcr = round(put_oi / call_oi, 2) if call_oi > 0 else 0.0
    st.metric("Put-Call Ratio (PCR)", pcr)

# --- SECTION 2: OPTION STRIKE & IV SIMULATOR ---
st.divider()
st.header(f"2. {asset_choice} Option Strike & IV Simulator")
c1, c2, c3 = st.columns(3)

step = asset_info["step"]
spot_price = m_data['ltp']
default_strike = int(round(spot_price / step) * step)

with c1:
    st.metric("Auto Live Spot (₹)", f"₹{spot_price}")
    strike_price = st.number_input("Select ATM/OTM Strike Price", value=default_strike, step=step)

with c2:
    option_type = st.selectbox("Option Type", ["CE (Call)", "PE (Put)"])
    iv_percent = st.slider("Implied Volatility (IV %)", 5.0, 90.0, 18.0, 0.5)

with c3:
    dte = st.slider("Days to Expiry", 1, 30, 5)
    current_premium = st.number_input("Current Option Market Price (₹) [Optional]", value=0.0, step=1.0)

greeks = calculate_greeks(spot_price, strike_price, dte / 365.0, 0.07, iv_percent / 100.0, option_type)
entry_price = current_premium if current_premium > 0 else greeks["Price"]

g1, g2, g3, g4, g5 = st.columns(5)
g1.metric("Fair Value (₹)", f"₹{greeks['Price']}")
g2.metric("Delta", greeks["Delta"])
g3.metric("Theta", greeks["Theta"])
g4.metric("Gamma", greeks["Gamma"])
g5.metric("Vega", greeks["Vega"])

# --- SECTION 3: AUTO BUY / SELL & TARGET ENGINE ---
st.divider()
st.header(f"3. 🎯 {asset_choice} Auto Trade Setup & Target Levels")

bullish_score = 0
if pcr >= 1.15:
    bullish_score += 2
elif pcr <= 0.85:
    bullish_score -= 2

if put_chg_oi > call_chg_oi and put_chg_oi > 0:
    bullish_score += 2
elif call_chg_oi > put_chg_oi and call_chg_oi > 0:
    bullish_score -= 2

if call_chg_oi < 0 and put_chg_oi > 0:
    bullish_score += 1

if m_data['ltp'] > m_data['open'] and net_chg > 0:
    bullish_score += 1
elif m_data['ltp'] < m_data['open'] and net_chg < 0:
    bullish_score -= 1

sl_points = round(entry_price * 0.20, 2)
t1_points = round(entry_price * 0.30, 2)
t2_points = round(entry_price * 0.50, 2)

if bullish_score >= 3:
    st.success(f"🚀 **SIGNAL: STRONG BUY {asset_choice} {default_strike} CE** — OI डेटा और लाइव प्राइस एक्शन तेज़ी (Bullish) दिखा रहे हैं।")
    rec_side = f"{default_strike} CE Buy"
elif bullish_score <= -3:
    st.error(f"📉 **SIGNAL: STRONG BUY {asset_choice} {default_strike} PE** — OI डेटा और लाइव प्राइस एक्शन मंदी (Bearish) दिखा रहे हैं।")
    rec_side = f"{default_strike} PE Buy"
else:
    st.warning("⚖️ **SIGNAL: NO CLEAR TREND (Sideways / Wait)** — डेटा न्यूट्रल है, ब्रेकआउट का इंतज़ार करें।")
    rec_side = "Wait / No Trade"

t_col1, t_col2, t_col3, t_col4 = st.columns(4)
t_col1.metric("Recommended Action", rec_side)
t_col2.metric("Entry Premium", f"₹{round(entry_price, 2)}")
t_col3.metric("Stop Loss (SL)", f"₹{round(max(0.5, entry_price - sl_points), 2)}", f"-₹{sl_points}")
t_col4.metric("Target 1 / Target 2", f"₹{round(entry_price + t1_points, 2)} / ₹{round(entry_price + t2_points, 2)}", f"+₹{t1_points} / +₹{t2_points}")

lot = asset_info["lot"]
st.info(f"💼 **1 Lot ({lot} Qty) Risk/Reward:** अधिकतम जोखिम (SL): **₹{round(sl_points * lot, 2)}** | Target 1 लाभ: **₹{round(t1_points * lot, 2)}** | Target 2 लाभ: **₹{round(t2_points * lot, 2)}**")

st.caption("⚠️ अस्वीकरण (Disclaimer): यह टूल केवल शैक्षिक और डेटा विश्लेषण के उद्देश्य से बनाया गया है। वास्तविक ट्रेड लेने से पहले अपने रिस्क मैनेजमेंट और वित्तीय सलाहकार की सलाह अवश्य लें।")
