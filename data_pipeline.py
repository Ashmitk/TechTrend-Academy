import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np
import logging
from database import engine, SessionLocal, StockHistory
from sqlalchemy import text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def calculate_rsi(data, window=14):
    """Calculate Relative Strength Index."""
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    
    # Handle division by zero
    rs = gain / loss.replace(0, np.nan)
    rs = rs.fillna(0) # Instead of infinity
    
    rsi = 100 - (100 / (1 + rs))
    return rsi

def engineer_features(df):
    """Add technical indicators to the raw dataframe."""
    df = df.copy()
    
    # Calculate RSI (14-day)
    df['RSI'] = calculate_rsi(df, window=14)
    
    # Calculate SMA (50-day)
    df['SMA_50'] = df['Close'].rolling(window=50).mean()
    
    # Calculate Lagged Return
    df['Lagged_Return'] = df['Close'].pct_change().shift(1)
    
    # Calculate Target (1 if Tomorrow's Close > Today's Close else 0)
    # Target describes the day AFTER the current row
    df['Target'] = (df['Close'].shift(-1) > df['Close']).astype(int)
    # The last row(s) won't have a future target, set it to NaN or None (for inference)
    df.loc[df.index[-1], 'Target'] = np.nan
    
    return df

def df_to_db(df, ticker):
    """Upserts stock dataframe into MySQL."""
    logger.info(f"Writing {len(df)} rows to database for {ticker}...")
    
    # Prepare DataFrame for insertion
    df_insert = df.copy()
    df_insert['Ticker'] = ticker
    df_insert.reset_index(inplace=True)
    df_insert.rename(columns={'index': 'Date'}, inplace=True)
    
    # Filter columns to match Schema
    columns = ['Ticker', 'Date', 'Open', 'High', 'Low', 'Close', 'Volume', 'RSI', 'SMA_50', 'Lagged_Return', 'Target']
    df_insert = df_insert[columns]
    
    # Convert Target NaN to None for SQL
    df_insert['Target'] = df_insert['Target'].replace({np.nan: None})
    
    # Insert Data using session
    with SessionLocal() as session:
        for _, row in df_insert.iterrows():
            # Create a dictionary of the row
            row_dict = row.to_dict()
            
            # Simple Upsert strategy for MySQL using raw SQL for simplicity
            sql = text("""
                INSERT INTO stock_history (Ticker, Date, Open, High, Low, Close, Volume, RSI, SMA_50, Lagged_Return, Target)
                VALUES (:Ticker, :Date, :Open, :High, :Low, :Close, :Volume, :RSI, :SMA_50, :Lagged_Return, :Target)
                ON DUPLICATE KEY UPDATE 
                Open=VALUES(Open), High=VALUES(High), Low=VALUES(Low), Close=VALUES(Close), 
                Volume=VALUES(Volume), RSI=VALUES(RSI), SMA_50=VALUES(SMA_50), 
                Lagged_Return=VALUES(Lagged_Return), Target=VALUES(Target)
            """)
            session.execute(sql, row_dict)
        session.commit()
    logger.info("Upsert complete.")

def check_cache_freshness(ticker):
    """Check if the latest record in DB is fresh enough (up to yesterday)."""
    with SessionLocal() as session:
        latest = session.query(StockHistory).filter(StockHistory.Ticker == ticker).order_by(StockHistory.Date.desc()).first()
        
        if not latest:
            return False, None
            
        # Check if the latest date's date is >= yesterday
        # Note: Markets don't open on weekends, but for simplicity, we check if it's within last 3 days
        cutoff = datetime.now() - timedelta(days=3)
        if latest.Date >= cutoff:
            return True, latest.Date
            
        return False, latest.Date

def fetch_stock_data(ticker, force_api=False):
    """
    Cache-first mechanism to load data.
    Returns: DataFrame of features.
    """
    is_fresh, last_date = check_cache_freshness(ticker)
    
    if is_fresh and not force_api:
        logger.info(f"[{ticker}] Cache Hit. Loading from database...")
        # Load from DB
        df = pd.read_sql(f"SELECT * FROM stock_history WHERE Ticker = '{ticker}' ORDER BY Date ASC", con=engine)
        if len(df) > 0:
            df.set_index('Date', inplace=True)
            return df
            
    logger.info(f"[{ticker}] Cache Miss/Stale (Last: {last_date}). Fetching from YFinance...")
    # Fetch 2 years of daily data from Yahoo Finance
    stock = yf.Ticker(ticker)
    df_raw = stock.history(period="2y")
    
    if df_raw.empty:
        logger.error(f"Failed to fetch data for {ticker}.")
        return None
        
    df_raw.index = df_raw.index.tz_localize(None) # Remove tz for MySQL DateTime compatibility
    
    # Feature Engineering
    df_features = engineer_features(df_raw)
    
    # Upsert to DB
    df_to_db(df_features, ticker)
    
    # Read back from DB to ensure schema alignment (optional, but guarantees consistency)
    df_final = pd.read_sql(f"SELECT * FROM stock_history WHERE Ticker = '{ticker}' ORDER BY Date ASC", con=engine)
    if len(df_final) > 0:
        df_final.set_index('Date', inplace=True)
        return df_final
    
    return df_features
