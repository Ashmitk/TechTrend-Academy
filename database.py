from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Date
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "techtrend_db")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class StockHistory(Base):
    __tablename__ = "stock_history"

    Ticker = Column(String(10), primary_key=True)
    Date = Column(DateTime, primary_key=True)
    Open = Column(Float)
    High = Column(Float)
    Low = Column(Float)
    Close = Column(Float)
    Volume = Column(Float)
    RSI = Column(Float, nullable=True)
    SMA_50 = Column(Float, nullable=True)
    Lagged_Return = Column(Float, nullable=True)
    Target = Column(Integer, nullable=True) # 1 (Up) or 0 (Down)

class PredictionLog(Base):
    __tablename__ = "prediction_logs"

    Log_ID = Column(Integer, primary_key=True, autoincrement=True)
    Prediction_Date = Column(Date)
    Ticker = Column(String(10))
    Prediction = Column(String(10)) # "UP" or "DOWN"
    Confidence = Column(Float)
