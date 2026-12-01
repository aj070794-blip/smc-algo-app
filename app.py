import streamlit as st
import numpy as np
import pandas as pd
from scipy.stats import norm
from SmartApi import SmartConnect
import pyotp
from streamlit_autorefresh import st_autorefresh
import plotly.graph_objects as go
from datetime import datetime, timedelta
import requests

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="THE TRADING WAVES - All NSE Stock & SMC Analyzer",
    layout="wide"
)

# --- LOAD ALL ANGEL ONE NSE STOCKS & INDICES (CACHED FOR 24 HOURS) ---
@st.cache_data(ttl=86400)
def load_all_nse_instruments():
    url = "https://angelbroking.com"
    try:
        res = requests.get(url, timeout=45)
        data = res.json()
        df = pd.DataFrame(data)
        
        nse_df = df[
            ((df['exch_seg'] == 'NSE') & (df['symbol'].str.endswith('-EQ', na=False))) |
            ((df['exch_seg'] == 'NSE') & (df['instrumenttype'] == 'AMXIDX'))
        ].copy()
        
        instruments = {}
        # सही लॉट साइज के साथ मुख्य इंडेक्स
        priority = {
            "Nifty 50": {"token": "99926000", "symbol": "Nifty 50", "lot": 65},
            "Nifty Bank": {"token": "99926009", "symbol": "Nifty Bank", "lot": 30},
            "Nifty Fin Service": {"token": "99926037", "symbol": "Nifty Fin Service", "lot": 60},
            "INDIA VIX": {"token": "99926017", "symbol": "INDIA VIX", "lot": 1},
        }
        instruments.update(priority)
        
        for _, row in nse_df.iterrows():
            clean_name = row['symbol'].replace('-EQ', '')
            display_label = f"{clean_name} ({row['name']})" if row['name'] and row['name'] != clean_name else clean_name
            if display_label not in instruments:
                lot_val = int(row['lotsize']) if str(row['lotsize']).isdigit() and int(row['lotsize']) > 0 else 1
                instruments[display_label] = {
                    "token": str(row['token']),
                    "symbol": str(row['symbol']),
                    "lot": lot_val
                }
        return instruments
    except Exception:
        return {
            "Nifty 50": {"token": "99926000", "symbol": "Nifty 50", "lot": 65},
            "Nifty Bank": {"token": "99926009", "symbol": "Nifty Bank", "lot": 30},
            "RELIANCE (Reliance Industries)": {"token": "2885", "symbol": "RELIANCE-EQ", "lot": 250},
            "HDFCBANK (HDFC Bank)": {"token": "1333", "symbol": "HDFCBANK-EQ", "lot": 550},
            "SBIN (State Bank of India)": {"token": "3045", "symbol": "SBIN-EQ", "lot": 750},
            "TCS (Tata Consultancy)": {"token": "11536", "symbol": "TCS-EQ", "lot": 175},
        }

def get_auto_step(price, symbol_name):
    if "Bank" in symbol_name:
        return 100
    if "Nifty" in symbol_name:
        return 50
    if price >= 2000:
        return 50
    elif price >= 1000:
        return 20
    elif price >= 400:
        return 10
    elif price >= 100:
        return 5
    else:
        return 1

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

# --- LOAD ALL INSTRUMENTS ---
with st.spinner("NSE के सभी स्टॉक्स और इंडेक्स लोड हो रहे हैं..."):
    SYMBOLS = load_all_nse_instruments()

# --- SIDEBAR SETTINGS ---
st.sidebar.header("🔍 Search Any NSE Stock / Index")
st.sidebar.caption(f"कुल उपलब्ध स्टॉक्स व इंडेक्स: **{len(SYMBOLS)}**")

asset_choice = st.sidebar.selectbox(
    "Type Stock Name (e.g. ZOMATO, ADANIENT, SBIN)",
    options=list(SYMBOLS.keys()),
    index=0
)
asset_info = SYMBOLS[asset_choice]

timeframe = st.sidebar.selectbox("Chart Timeframe", ["FIFTEEN_MINUTE", "FIVE_MINUTE", "ONE_HOUR"], index=0)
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
    st.session_state['market_data'] = {"ltp": 25893.25, "open": 26032.95, "high": 26077.15, "low": 25864.35, "close": 26150.55}

if st.session_state['smart_obj'] is None and api_key and client_id and pin and totp_secret:
    try:
        obj = SmartConnect(api_key=api_key)
        totp = pyotp.TOTP(totp_secret).now()
        session = obj.generateSession(client_id, pin, totp)
        if session['status']:
            st.session_state['smart_obj'] = obj
    except Exception as e:
        st.sidebar.error(f"Auto-Login Error: {e}")

df_candles = pd.DataFrame()
smc_resistance = None
smc_support = None
smc_structure = "Neutral"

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

        to_date = datetime.now()
        from_date = to_date - timedelta(days=5)
        hist_params = {
            "exchange": "NSE",
            "symboltoken": asset_info["token"],
            "interval": timeframe,
            "fromdate": from_date.strftime("%Y-%m-%d 09:15"),
            "todate": to_date.strftime("%Y-%m-%d %H:%M")
        }
        hist_res = obj.getCandleData(hist_params)
        if hist_res['status'] and hist_res['data']:
            df_candles = pd.DataFrame(hist_res['data'], columns=["Time", "Open", "High", "Low", "Close", "Volume"])
            df_candles["Time"] = pd.to_datetime(df_candles["Time"])
            
            recent_df = df_candles.tail(40)
            smc_resistance = round(recent_df["High"].max(), 2)
            smc_support = round(recent_df["Low"].min(), 2)
            
            last_close = df_candles["Close"].iloc[-1]
            mid_point = (smc_resistance + smc_support) / 2
            if last_close > mid_point:
                smc_structure = "Bullish BOS (Premium Zone)"
            else:
                smc_structure = "Bearish CHoCH (Discount Zone)"
    except Exception:
        st.session_state['smart_obj'] = None

# --- MAIN HEADER & LIVE MARKET BAR ---
st.title(f"🌊 THE TRADING WAVES - {asset_choice}")

if st.session_state['smart_obj'] is not None:
    st.success(f"🟢 AUTO-LIVE CONNECTED | Lot Size: **{asset_info['lot']}** | Auto-Refresh: **{'ON (10s)' if auto_refresh else 'OFF'}**")

m_data = st.session_state['market_data']
net_chg = round(m_data['ltp'] - m_data['close'], 2)
pct_chg = round((net_chg / m_data['close']) * 100, 2) if m_data['close'] > 0 else 0.0

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Live Spot (LTP)", f"₹{m_data['ltp']}", f"{net_chg} ({pct_chg}%)")
m2.metric("Day Open", f"₹{m_data['open']}")
m3.metric("Day High", f"₹{m_data['high']}")
m4.metric("Day Low", f"₹{m_data['low']}")
m5.metric("Prev Close", f"₹{m_data['close']}")

# --- DEFAULT CALCULATION VALUES FOR TOP SIGNAL ---
spot_price = m_data['ltp']
step = get_auto_step(spot_price, asset_choice)
default_strike = int(round(spot_price / step) * step)

# --- SECTION 1 (TOP): AUTO BUY / SELL & TARGET ENGINE ---
st.divider()
st.header(f"🎯 1. {asset_choice} Live Buy / Sell Signal & Targets")

# डिफ़ॉल्ट OI और Live Price Action के आधार पर तुरंत सिग्नल
if 'call_oi_val' not in st.session_state:
    st.session_state['call_oi_val'] = 1500000
if 'put_oi_val' not in st.session_state:
    st.session_state['put_oi_val'] = 2100000
if 'call_chg_val' not in st.session_state:
    st.session_state['call_chg_val'] = -120000
if 'put_chg_val' not in st.session_state:
    st.session_state['put_chg_val'] = 450000

pcr_live = round(st.session_state['put_oi_val'] / st.session_state['call_oi_val'], 2) if st.session_state['call_oi_val'] > 0 else 0.0

bullish_score = 0
if pcr_live >= 1.15:
    bullish_score += 2
elif pcr_live <= 0.85:
    bullish_score -= 2

if st.session_state['put_chg_val'] > st.session_state['call_chg_val'] and st.session_state['put_chg_val'] > 0:
    bullish_score += 2
elif st.session_state['call_chg_val'] > st.session_state['put_chg_val'] and st.session_state['call_chg_val'] > 0:
    bullish_score -= 2

if m_data['ltp'] > m_data['open'] and net_chg > 0:
    bullish_score += 1
elif m_data['ltp'] < m_data['open'] and net_chg < 0:
    bullish_score -= 1

# ATM ऑप्शन का फेयर प्रीमियम निकालना
atm_greeks = calculate_greeks(spot_price, default_strike, 5 / 365.0, 0.07, 0.18, "CE (Call)" if bullish_score >= 0 else "PE (Put)")
entry_price = atm_greeks["Price"] if atm_greeks["Price"] > 0 else 150.0

sl_points = round(entry_price * 0.20, 2)
