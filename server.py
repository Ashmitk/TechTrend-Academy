from flask import Flask, jsonify, request, render_template
import pandas as pd
import numpy as np
import logging
import os

from data_pipeline import fetch_stock_data
from model_engine import train_and_predict
from teacher import explain_prediction, get_feature_importance_explanation
from database import engine

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/data', methods=['GET'])
def get_data():
    ticker = request.args.get('ticker', 'AAPL').upper()
    force_api = request.args.get('force_api', 'false').lower() == 'true'
    
    try:
        df = fetch_stock_data(ticker, force_api=force_api)
        if df is None or df.empty:
            return jsonify({'error': f'Could not load data for {ticker}'}), 404
            
        # Ensure we have datetime index as string for JSON
        df_json = df.reset_index()
        df_json['Date'] = df_json['Date'].astype(str)
        
        # Replace NaN/Infinity with None (null in JSON)
        df_json = df_json.replace([np.inf, -np.inf, np.nan], None)
        
        # Calculate recent metrics
        latest_row = df.iloc[-1]
        prev_row = df.iloc[-2] if len(df) > 1 else latest_row
        price = float(latest_row['Close'])
        price_change = float(price - prev_row['Close'])
        pct_change = float((price_change / prev_row['Close']) * 100)
        volume = int(latest_row['Volume'])
        sma_val = float(latest_row['SMA_50']) if pd.notna(latest_row['SMA_50']) else None
        
        return jsonify({
            'ticker': ticker,
            'metrics': {
                'current_price': price,
                'price_change': price_change,
                'pct_change': pct_change,
                'volume': volume,
                'sma_50': sma_val
            },
            'data': df_json.to_dict(orient='records')
        })
    except Exception as e:
        app.logger.error(f"Error fetching data: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/predict', methods=['GET'])
def predict():
    ticker = request.args.get('ticker', 'AAPL').upper()
    force_api = request.args.get('force_api', 'false').lower() == 'true'
    
    try:
        df = fetch_stock_data(ticker, force_api=force_api)
        if df is None or df.empty:
            return jsonify({'error': 'No data available for prediction'}), 400
            
        ml_results = train_and_predict(df, ticker)
        
        if ml_results is None:
            return jsonify({'error': 'Not enough data to run ML model. Wait a few days.'}), 400
            
        prediction = ml_results['prediction']
        confidence = float(ml_results['confidence'])
        importances = ml_results['importances']
        
        latest_row = df.iloc[-1]
        price = float(latest_row['Close'])
        sma_50 = float(latest_row['SMA_50']) if pd.notna(latest_row['SMA_50']) else 0.0
        rsi = float(latest_row['RSI']) if pd.notna(latest_row['RSI']) else 50.0
        
        explanation = explain_prediction(prediction, confidence, price, sma_50, rsi)
        feature_exp = get_feature_importance_explanation(importances)
        
        return jsonify({
            'prediction': prediction,
            'confidence': confidence,
            'explanation': explanation,
            'feature_explanation': feature_exp,
            'importances': importances
        })
    except Exception as e:
        app.logger.error(f"Error in prediction: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/logs', methods=['GET'])
def logs():
    ticker = request.args.get('ticker', 'AAPL').upper()
    try:
        logs_df = pd.read_sql(f"SELECT Prediction_Date, Prediction, Confidence FROM prediction_logs WHERE Ticker = '{ticker}' ORDER BY Log_ID DESC LIMIT 10", con=engine)
        if not logs_df.empty:
            logs_df['Prediction_Date'] = logs_df['Prediction_Date'].astype(str)
            logs_df['Confidence'] = logs_df['Confidence'].apply(lambda x: round(x * 100, 1))
            return jsonify({'logs': logs_df.to_dict(orient='records')})
        else:
            return jsonify({'logs': []})
    except Exception as e:
        app.logger.error(f"Error fetching logs: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Ensure templates and static folders exist
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    app.run(debug=True, port=5000)
