import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import sys
import os

# Ensure local imports work
sys.path.append(os.path.dirname(__file__))
from data_pipeline import fetch_stock_data
from model_engine import train_and_predict
from teacher import explain_prediction, get_feature_importance_explanation
from database import engine

st.set_page_config(page_title="TechTrend Academy", layout="wide")

# --- SIDEBAR CONTROLS ---
st.sidebar.title("TechTrend Control Panel")
st.sidebar.markdown('Search for live stocks and control the indicators overlaid on the data.')

ticker = st.sidebar.text_input("Ticker Search Engine", value="AAPL").upper()
force_refresh = st.sidebar.checkbox("Force API Fetch (Bypass DB Cache)", value=False)

st.sidebar.markdown("### Indicator Toggles")
show_sma = st.sidebar.checkbox("Show 50-Day SMA", value=True)
show_rsi = st.sidebar.checkbox("Show 14-Day RSI", value=True)

# --- MAIN APP ---
st.title(f"TechTrend Academy: {ticker}")
st.markdown("*Teaching Explainable AI through Financial Data.*")

def load_data():
    with st.spinner(f"Loading data for {ticker}... (Checking Cache first)"):
        df = fetch_stock_data(ticker, force_api=force_refresh)
    return df

df = load_data()

if df is None or df.empty:
    st.error(f"Could not load data for ticker {ticker}. Please check the symbol and try again.")
    st.stop()

# Get latest metrics
latest_row = df.iloc[-1]
prev_row = df.iloc[-2] if len(df) > 1 else latest_row
price = latest_row['Close']
price_change = price - prev_row['Close']
pct_change = (price_change / prev_row['Close']) * 100

st.subheader("Live Metrics")
col1, col2, col3 = st.columns(3)
col1.metric("Current Price", f"${price:.2f}", f"{price_change:.2f} ({pct_change:.2f}%)")
col2.metric("Trading Volume", f"{int(latest_row['Volume']):,}")
sma_val = f"${latest_row['SMA_50']:.2f}" if pd.notna(latest_row['SMA_50']) else "N/A"
col3.metric("50-Day SMA", sma_val)

# --- CHARTING ---
st.markdown("### Interactive Financial Chart")

# Setup Plotly subplots if RSI is active
if show_rsi:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, 
                        vertical_spacing=0.03, subplot_titles=(f'{ticker} Price', 'RSI (14-Day)'),
                        row_width=[0.2, 0.7])
else:
    fig = make_subplots(rows=1, cols=1, subplot_titles=(f'{ticker} Price',))

# Candlestick
fig.add_trace(go.Candlestick(x=df.index,
                open=df['Open'], high=df['High'],
                low=df['Low'], close=df['Close'],
                name='Price'), row=1, col=1)

# SMA
if show_sma:
    fig.add_trace(go.Scatter(x=df.index, y=df['SMA_50'], 
                             line=dict(color='orange', width=2), 
                             name='50-Day SMA'), row=1, col=1)

# RSI
if show_rsi:
    fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], 
                             line=dict(color='purple', width=2), 
                             name='RSI'), row=2, col=1)
    # Add overbought/oversold lines
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)
    fig.update_yaxes(range=[0, 100], row=2, col=1)

# Layout tweaks
fig.update_layout(xaxis_rangeslider_visible=False, height=600 if show_rsi else 500, margin=dict(t=30, l=10, r=10, b=10))
st.plotly_chart(fig, use_container_width=True)


# --- ML INFERENCE AND PREDICTION ---
st.markdown("---")
st.header("The 'Glass Box' AI Prediction Engine")

with st.spinner("Training Random Forest and inferring next day's movement..."):
    ml_results = train_and_predict(df, ticker)

if ml_results is None:
    st.warning("Not enough data to run ML model. Wait a few days or check data source.")
else:
    prediction = ml_results['prediction']
    confidence = ml_results['confidence']
    importances = ml_results['importances']
    
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Binary Forecast")
        if prediction == "UP":
            st.success("The AI predicts the stock will go **UP** tomorrow. 📈")
        else:
            st.error("The AI predicts the stock will go **DOWN** tomorrow. 📉")
            
    with col_b:
        st.subheader("Confidence Score")
        st.progress(float(confidence))
        st.write(f"The model is **{confidence*100:.1f}%** confident in this forecast.")
        
    st.markdown("---")
    st.header("The Teacher (Interpretability Layer)")
    
    # Explanations from teacher
    st.markdown("### Explaining the *Why*")
    explanation = explain_prediction(prediction, confidence, price, latest_row['SMA_50'], latest_row['RSI'])
    st.info(explanation)
    
    st.markdown("### The Data Science 'Under the Hood' View")
    feature_exp = get_feature_importance_explanation(importances)
    st.write(feature_exp)
    
    # Feature Importance Plot
    imp_df = pd.DataFrame(list(importances.items()), columns=['Feature', 'Importance'])
    fig_imp = go.Figure(go.Bar(
        x=imp_df['Importance'],
        y=imp_df['Feature'],
        orientation='h',
        marker_color=['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728']
    ))
    fig_imp.update_layout(title="Feature Importance Chart", yaxis={'categoryorder':'total ascending'})
    st.plotly_chart(fig_imp, use_container_width=True)
    
# --- AUDIT LOG ---
st.markdown("---")
st.header("Prediction Audit Log")
st.write(f"History of predictions made for {ticker}.")

try:
    logs_df = pd.read_sql(f"SELECT Prediction_Date, Prediction, Confidence FROM prediction_logs WHERE Ticker = '{ticker}' ORDER BY Log_ID DESC LIMIT 10", con=engine)
    if not logs_df.empty:
        logs_df['Confidence'] = logs_df['Confidence'].apply(lambda x: f"{x*100:.1f}%")
        st.dataframe(logs_df, hide_index=True, use_container_width=True)
    else:
        st.write("No prior predictions logged for this ticker yet.")
except Exception as e:
    st.error(f"Error loading logs: {e}")
