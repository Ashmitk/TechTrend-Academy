def explain_prediction(prediction, confidence, current_price, sma_50, rsi):
    """
    Translates model metrics into human-readable text.
    """
    # Convert confidence from a 0-1 float to a percentage out of 100
    conf_pct = confidence * 100
    
    # 1. Uncertainty check
    if conf_pct < 60:
        return "Coin Flip. The AI is unsure. Market signals are mixed, suggesting a volatile or sideways market day. Proceed with caution."

    # 2. Strong Bullish / Bearish Trends
    if prediction == "UP" and current_price > sma_50:
        return "The Trend is your Friend. The stock is trading above its 50-day average, signaling strong buyer confidence. Momentum favors the upside."
        
    if prediction == "DOWN" and current_price < sma_50:
        return "Falling Knife. The stock is trading below its 50-day average. The broader trend is currently dominated by sellers."

    # 3. Mean Reversion Contexts
    if prediction == "DOWN" and rsi > 70:
        return "Gravity Pull. The stock is 'Overbought' (RSI > 70). Historically, prices often snap back down after rising this quickly. Buyers may be exhausted."

    if prediction == "UP" and rsi < 30:
        return "Oversold Bounce. The stock is 'Oversold' (RSI < 30). The recent sell-off may be overextended, presenting a potential rebound opportunity."
        
    # Catch-all
    direction = "positive" if prediction == "UP" else "negative"
    return f"Data-Driven Forecast. The Random Forest model has found an overlapping pattern of {direction} indicators from volume and momentum."

def get_feature_importance_explanation(importances):
    """
    Returns a brief explanation of the top feature the model used.
    """
    if not importances:
        return ""
        
    # Sort importances by value
    sorted_features = sorted(importances.items(), key=lambda x: x[1], reverse=True)
    top_feature = sorted_features[0][0]
    
    match top_feature:
        case 'Volume':
            return "Today, trading volume (the number of shares traded) was the single biggest factor influencing the prediction."
        case 'RSI':
            return "Today, RSI (identifying overbought/oversold conditions) was the most crucial metric for the AI."
        case 'SMA_50':
            return "Today, the medium-term 50-day moving average was the anchor for the AI's decision."
        case 'Lagged_Return':
            return "Today, the immediate prior day's price momentum had the heaviest weight on the model's guess."
        case _:
            return "The model balanced multiple technical indicators equally to arrive at this forecast."
