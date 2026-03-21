import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from database import SessionLocal, PredictionLog
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

def prepare_data_for_ml(df):
    """
    Cleans missing values and separates features from target.
    Expects df with a DatetimeIndex
    """
    # Drop rows where essential features are NaN (e.g., initial rows due to SMA/RSI windows)
    # Target for the very last row will be NaN/None since we don't know tomorrow's price yet.
    # We drop NaN targets for training only.
    
    features = ['RSI', 'SMA_50', 'Lagged_Return', 'Volume']
    
    # We need the most recent day for inference (target is NA)
    inference_row = df.iloc[-1:]
    
    # For training, drop any rows missing target or features
    train_df = df.dropna(subset=features + ['Target'])
    
    if len(train_df) < 100:
        logger.warning("Not enough data to train model.")
        return None, None, None, None
        
    X_train_full = train_df[features]
    y_train_full = train_df['Target']
    
    # Time-Series Split (80% Train, 20% Test) - strictly no shuffling
    split_idx = int(len(X_train_full) * 0.8)
    X_train = X_train_full.iloc[:split_idx]
    y_train = y_train_full.iloc[:split_idx]
    X_test = X_train_full.iloc[split_idx:]
    y_test = y_train_full.iloc[split_idx:]
    
    # The data for tomorrow's prediction
    X_inference = inference_row[features]
    
    return (X_train, y_train, X_test, y_test), X_inference, train_df

def log_prediction_to_db(ticker, prediction_str, confidence):
    """Save the AI prediction to the database audit log."""
    try:
        with SessionLocal() as session:
            new_log = PredictionLog(
                Prediction_Date=datetime.today().date(),
                Ticker=ticker,
                Prediction=prediction_str,
                Confidence=float(confidence)
            )
            session.add(new_log)
            session.commit()
            logger.info(f"Logged prediction for {ticker}: {prediction_str} ({confidence:.2f})")
    except Exception as e:
        logger.error(f"Failed to log prediction: {e}")

def train_and_predict(df, ticker):
    """
    Trains a Random Forest model and predicts tomorrow's direction.
    """
    splits, X_inference, _ = prepare_data_for_ml(df)
    
    if splits is None:
        return None, None
        
    X_train, y_train, _, _ = splits
    
    # Initialize Random Forest
    rf = RandomForestClassifier(n_estimators=100, min_samples_split=10, random_state=42)
    
    # Train
    rf.fit(X_train, y_train)
    
    # Predict on the latest available day (for tomorrow)
    # Check if we can infer
    if X_inference.isna().any().any():
        logger.warning(f"Missing features in inference row for {ticker}. Cannot predict.")
        return None, None
        
    prediction_num = rf.predict(X_inference)[0]
    
    # Probabilities usually come out as [prob_0, prob_1]
    # We take the probability of the predicted class
    predicted_proba = rf.predict_proba(X_inference)[0]
    confidence = predicted_proba[int(prediction_num)]
    
    prediction_str = "UP" if prediction_num == 1 else "DOWN"
    
    # Log to Database
    log_prediction_to_db(ticker, prediction_str, confidence)
    
    # Return Feature Importances as well to power the "Under the Hood" view
    importances = list(zip(X_train.columns, rf.feature_importances_))
    importances.sort(key=lambda x: x[1], reverse=True)
    
    return {
        "prediction": prediction_str,
        "confidence": confidence,
        "importances": dict(importances)
    }
