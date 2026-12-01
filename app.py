import streamlit as st
import numpy as np
import pandas as pd
from scipy.stats import norm
from SmartApi import SmartConnect
import pyotp
from streamlit_autorefresh import st_autorefresh
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import yfinance as yf
import requests
from datetime import datetime
import pytz

# --- CUSTOM BRAND NAME & ICON ---
st.set_page_config(
    page_title="THE TRADING WAVES - Pro SMC & Greeks",
    page_icon="🌊",
    layout="wide"
)

IST = pytz.timezone('Asia/Kolkata')

# --- TOP INDICES & NSE F&O STOCKS ---
SYMBOLS = {
    "Nifty 50": {"token": "99926000", "symbol": "Nifty 50", "nse_oc": "NIFTY", "is_index": True, "yf": "^NSEI", "step": 50, "lot": 65},
    "Nifty Bank (Bank Nifty)": {"token": "99926009", "symbol": "Nifty Bank", "nse_oc": "BANKNIFTY", "is_index": True, "yf": "^NSEBANK", "step": 100, "lot": 30},
    "Nifty Fin Service (Finnifty)": {"token": "99926037", "symbol": "Nifty Fin Service", "nse_oc": "FINNIFTY", "is_index": True, "yf": "NIFTY_FIN_SERVICE.NS", "step": 50, "lot": 60},
    "Reliance Industries": {"token": "2885", "symbol": "RELIANCE-EQ", "nse_oc": "RELIANCE", "is_index": False, "yf": "RELIANCE.NS", "step": 20, "lot": 250},
    "HDFC Bank": {"token": "1333", "symbol": "HDFCBANK-EQ", "nse_oc": "HDFCBANK", "is_index": False, "yf": "HDFCBANK.NS", "step": 10, "lot": 550},
    "ICICI Bank": {"token": "4963", "symbol": "ICICIBANK-EQ", "nse_oc": "ICICIBANK", "is_index": False, "yf": "ICICIBANK.NS", "step": 10, "lot": 700},
    "State Bank of India (SBI)": {"token": "3045", "symbol": "SBIN-EQ", "nse_oc": "SBIN", "is_index": False, "yf": "SBIN.NS", "step": 5, "lot": 750},
    "TCS": {"token": "11536", "symbol": "TCS-EQ", "nse_oc": "TCS", "is_index": False, "yf": "TCS.NS", "step": 50, "lot": 175},
    "Infosys": {"token": "1594", "symbol": "INFY-EQ", "nse_oc": "INFY", "is_index": False, "yf": "INFY.NS", "step": 20, "lot": 400},
    "Tata Motors": {"token": "3456", "symbol": "TATAMOTORS-EQ", "nse_oc": "TATAMOTORS", "is_index": False, "yf": "TATAMOTORS.NS", "step": 10, "lot": 550},
    "Adani Enterprises": {"token": "25", "symbol": "ADANIENT-EQ", "nse_oc": "ADANIENT", "is_index": False, "yf": "ADANIENT.NS", "step": 50, "lot": 300},
    "Zomato (Eternal)": {"token": "5097", "symbol": "ETERNAL-EQ", "nse_oc": "ETERNAL", "is_index": False, "yf": "ZOMATO.NS", "step": 5, "lot": 2000},
    "Bajaj Finance": {"token": "317", "symbol": "BAJFINANCE-EQ", "nse_oc": "BAJFINANCE", "is_index": False, "yf": "BAJFINANCE.NS", "step": 100, "lot": 125},
    "Axis Bank": {"token": "5900", "symbol": "AXISBANK-EQ", "nse_oc": "AXISBANK", "is_index": False, "yf": "AXISBANK.NS", "step": 10, "lot": 625},
    "Kotak Mahindra Bank": {"token": "1922", "symbol": "KOTAKBANK-EQ", "nse_oc": "KOTAKBANK", "is_index": False, "yf": "KOTAKBANK.NS", "step": 20, "lot": 400},
    "Larsen & Toubro (LT)": {"token": "11483", "symbol": "LT-EQ", "nse_oc": "LT", "is_index": False, "yf": "LT.NS", "step": 50, "lot": 150},
    "ITC": {"token": "1660", "symbol": "ITC-EQ", "nse_oc": "ITC", "is_index": False, "yf": "ITC.NS", "step": 5, "lot": 1600},
    "Bharti Airtel": {"token": "10604", "symbol": "BHARTIARTL-EQ", "nse_oc": "BHARTIARTL", "is_index": False, "yf": "BHARTIARTL.NS", "step": 20, "lot": 475},
    "Maruti Suzuki": {"token": "10999", "symbol": "MARUTI-EQ", "nse_oc": "MARUTI", "is_index": False, "yf": "MARUTI.NS", "step": 100, "lot": 50},
    "Sun Pharma": {"token": "3351", "symbol": "SUNPHARMA-EQ", "nse_oc": "SUNPHARMA", "is_index": False, "yf": "SUNPHARMA.NS", "step": 20, "lot": 350},
}

# --- AUTO LIVE OPTION CHAIN (OI & CHANGE IN OI) FETCHER ---
@st.cache_data(ttl=60)
def fetch_live_option_chain_oi(nse_symbol, is_index):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://nseindia.com"
        }
        session = requests.Session()
        session.get("https://nseindia.com", headers=headers, timeout=10)
        api_url = f"https://nseindia.com/api/option-chain-{'indices' if is_index else 'equities'}?symbol={nse_symbol}"
        res = session.get(api_url, headers=headers, timeout=10)
        if res.status_code == 200:
            data = res.json()
            filtered = data.get("filtered", {})
            tot_ce_oi = int(filtered.get("CE", {}).get("totOI", 0))
            tot_pe_oi = int(filtered.get("PE", {}).get("totOI", 0))
            records = filtered.get("data", [])
            ce_chg_sum, pe_chg_sum, max_ce_oi, max_pe_oi, res_strike, sup_strike = 0, 0, 0, 0, 0, 0
            for item in records:
                if "CE" in item:
                    ce = item["CE"]
                    ce_chg_sum += int(ce.get("changeinOpenInterest", 0))
                    if int(ce.get("openInterest", 0)) > max_ce_oi:
                        max_ce_oi = int(ce.get("openInterest", 0))
                        res_strike = item.get("strikePrice", 0)
                if "PE" in item:
                    pe = item["PE"]
                    pe_chg_sum += int(pe.get("changeinOpenInterest", 0))
                    if int(pe.get("openInterest", 0)) > max_pe_oi:
                        max_pe_oi = int(pe.get("openInterest", 0))
                        sup_strike = item.get("strikePrice", 0)
            if tot_ce_oi > 0 or tot_pe_oi > 0:
                return {
                    "status": True, "call_oi": tot_ce_oi, "put_oi": tot_pe_oi,
                    "call_chg": ce_chg_sum, "put_chg": pe_chg_sum,
                    "res_strike": res_strike, "sup_strike": sup_strike
                }
    except Exception:
        pass
    return {"status": False}

# --- TECHNICAL INDICATORS: 21/50/200 EMA, VWAP, RSI ---
def add_technical_indicators(df):
    df = df.copy()
    df["EMA_21"] = df["Close"].ewm(span=21, adjust=False).mean()
    df["EMA_50"] = df["Close"].ewm(span=50, adjust=False).mean()
    df["EMA_200"] = df["Close"].ewm(span=200, adjust=False).mean()
    
    typical_price = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].replace(0, np.nan).fillna(1)
    df["Date_Only"] = pd.to_datetime(df["Time"]).dt.date
    df["Cum_TP_Vol"] = (typical_price * vol).groupby(df["Date_Only"]).cumsum()
    df["Cum_Vol"] = vol.groupby(df["Date_Only"]).cumsum()
    df["VWAP"] = df["Cum_TP_Vol"] / df["Cum_Vol"]
    
    delta = df["Close"].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = (100.0 - (100.0 / (1.0 + rs))).fillna(50.0)
    return df

# --- ADVANCED SMC ENGINE: BOS, CHoCH, FVG, ORDER BLOCKS, EQUILIBRIUM ---
def analyze_smc_levels(df):
    recent = df.tail(80).reset_index(drop=True)
    swing_high = round(float(recent["High"].max()), 2)
    swing_low = round(float(recent["Low"].min()), 2)
    equilibrium = round((swing_high + swing_low) / 2.0, 2)
    last_close = float(recent["Close"].iloc[-1])
    
    mid_idx = len(recent) // 2
    prev_high = float(recent["High"].iloc[:mid_idx].max())
    prev_low = float(recent["Low"].iloc[:mid_idx].min())
    
    if last_close > prev_high:
        structure = "Bullish BOS (Break of Structure)"
        smc_bias = 1
    elif last_close < prev_low:
        structure = "Bearish CHoCH (Change of Character)"
        smc_bias = -1
    else:
        structure = "Internal Range / Consolidation"
        smc_bias = 0

    zone_type = "Discount Zone (Buy Area)" if last_close <= equilibrium else "Premium Zone (Sell Area)"

    fvgs = []
    for i in range(max(2, len(recent) - 30), len(recent)):
        c1_high = float(recent["High"].iloc[i - 2])
        c1_low = float(recent["Low"].iloc[i - 2])
        c3_low = float(recent["Low"].iloc[i])
        c3_high = float(recent["High"].iloc[i])
        if c3_low > c1_high:
            fvgs.append({"type": "Bullish FVG", "top": c3_low, "bottom": c1_high, "time": recent["Time"].iloc[i - 1]})
        elif c3_high < c1_low:
            fvgs.append({"type": "Bearish FVG", "top": c1_low, "bottom": c3_high, "time": recent["Time"].iloc[i - 1]})

    latest_fvg = fvgs[-1]["type"] + f" (₹{round(fvgs[-1]['bottom'], 1)} - ₹{round(fvgs[-1]['top'], 1)})" if fvgs else "None Nearby"

    bull_ob_low, bull_ob_high = swing_low, round(swing_low + (swing_high - swing_low) * 0.12, 2)
    bear_ob_low, bear_ob_high = round(swing_high - (swing_high - swing_low) * 0.12, 2), swing_high

    for i in range(len(recent) - 3, 2, -1):
        if recent["Close"].iloc[i] < recent["Open"].iloc[i] and recent["Close"].iloc[i + 1] > recent["High"].iloc[i]:
            bull_ob_low = round(float(recent["Low"].iloc[i]), 2)
            bull_ob_high = round(float(recent["High"].iloc[i]), 2)
            break

    for i in range(len(recent) - 3, 2, -1):
        if recent["Close"].iloc[i] > recent["Open"].iloc[i] and recent["Close"].iloc[i + 1] < recent["Low"].iloc[i]:
            bear_ob_low = round(float(recent["Low"].iloc[i]), 2)
            bear_ob_high = round(float(recent["High"].iloc[i]), 2)
            break

    return {
        "swing_high": swing_high, "swing_low": swing_low, "equilibrium": equilibrium,
        "structure": structure, "zone_type": zone_type, "smc_bias": smc_bias,
        "fvgs": fvgs[-4:], "latest_fvg": latest_fvg,
        "bull_ob": (bull_ob_low, bull_ob_high), "bear_ob": (bear_ob_low, bear_ob_high)
    }

# --- BLACK-SCHOLES OPTION GREEKS ---
def calculate_greeks(S, K, T, r, sigma, option_type):
    if T <= 0 or sigma <= 0:
        return {"Price": 0.0, "Delta": 0.0, "Theta": 0.0, "Gamma": 0.0, "Vega": 0.0}
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
