from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, Boolean, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from sqlalchemy.schema import CreateSchema
from datetime import datetime
import os

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=True)
    created_at = Column(DateTime, default=func.now())
    is_active = Column(Boolean, default=True)
    portfolios = relationship("Portfolio", back_populates="user", cascade="all, delete-orphan")

class Portfolio(Base):
    __tablename__ = 'portfolios'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, default="Мой портфель")
    description = Column(Text, nullable=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    is_default = Column(Boolean, default=False)
    user = relationship("User", back_populates="portfolios")
    positions = relationship("Position", back_populates="portfolio", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="portfolio", cascade="all, delete-orphan")

class Position(Base):
    __tablename__ = 'positions'
    id = Column(Integer, primary_key=True)
    portfolio_id = Column(Integer, ForeignKey('portfolios.id'), nullable=False)
    symbol = Column(String(20), nullable=False)
    quantity = Column(Integer, nullable=False)
    avg_price = Column(Float, nullable=False)
    current_price = Column(Float, nullable=True)
    sector = Column(String(50), nullable=True)
    added_date = Column(DateTime, default=func.now())
    last_updated = Column(DateTime, default=func.now(), onupdate=func.now())
    __table_args__ = (Index('idx_portfolio_symbol', 'portfolio_id', 'symbol'),)
    portfolio = relationship("Portfolio", back_populates="positions")

class Transaction(Base):
    __tablename__ = 'transactions'
    id = Column(Integer, primary_key=True)
    portfolio_id = Column(Integer, ForeignKey('portfolios.id'), nullable=False)
    transaction_type = Column(String(10), nullable=False)
    symbol = Column(String(20), nullable=False)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    total_amount = Column(Float, nullable=False)
    transaction_date = Column(DateTime, default=func.now())
    notes = Column(Text, nullable=True)
    __table_args__ = (
        Index('idx_transaction_date', 'transaction_date'),
        Index('idx_portfolio_date', 'portfolio_id', 'transaction_date'),
    )
    portfolio = relationship("Portfolio", back_populates="transactions")

class SecurityMetadata(Base):
    __tablename__ = 'security_metadata'
    symbol = Column(String(20), primary_key=True)
    name = Column(String(200), nullable=False)
    sector = Column(String(100), nullable=True)
    industry = Column(String(200), nullable=True)
    country = Column(String(50), nullable=True, default="Russia")
    currency = Column(String(10), nullable=False, default="RUB")
    last_updated = Column(DateTime, default=func.now(), onupdate=func.now())
    market_cap = Column(Float, nullable=True)
    pe_ratio = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    beta = Column(Float, nullable=True)

class PortfolioSnapshot(Base):
    __tablename__ = 'portfolio_snapshots'
    id = Column(Integer, primary_key=True)
    portfolio_id = Column(Integer, ForeignKey('portfolios.id'), nullable=False)
    snapshot_date = Column(DateTime, default=func.now())
    total_value = Column(Float, nullable=False)
    stocks_value = Column(Float, nullable=False)
    total_pnl = Column(Float, nullable=False)
    total_pnl_percent = Column(Float, nullable=False)
    portfolio = relationship("Portfolio")

def init_database(connection_string=None):
    if connection_string is None:
        db_host = os.getenv('DB_HOST', 'localhost')
        db_port = os.getenv('DB_PORT', '5433')
        db_name = os.getenv('DB_NAME', 'portfolio_db')
        db_user = os.getenv('DB_USER', 'postgres')
        db_password = os.getenv('DB_PASSWORD', 'ICTIS')
        connection_string = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    
    engine = create_engine(connection_string)
    
    try:
        from sqlalchemy import inspect
        inspector = inspect(engine)
        tables_exist = 'portfolio_snapshots' in inspector.get_table_names()
        
        if tables_exist:
            columns = inspector.get_columns('portfolio_snapshots')
            has_cash_value = any(col['name'] == 'cash_value' for col in columns)
            
            if has_cash_value:
                st.warning("Обнаружена старая схема базы данных. Нужна миграция...")
                migrate_database_schema(engine)
        else:
            Base.metadata.create_all(engine)
    except Exception as e:
        st.warning(f"Ошибка проверки схемы: {e}. Создаем таблицы заново...")
        Base.metadata.create_all(engine)
    
    Session = sessionmaker(bind=engine)
    return Session

def migrate_database_schema(engine):
    from sqlalchemy import text
    
    with engine.begin() as conn:
        try:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS portfolio_snapshots_new (
                    id SERIAL PRIMARY KEY,
                    portfolio_id INTEGER NOT NULL REFERENCES portfolios(id),
                    snapshot_date TIMESTAMP DEFAULT NOW(),
                    total_value FLOAT NOT NULL,
                    stocks_value FLOAT NOT NULL,
                    total_pnl FLOAT NOT NULL,
                    total_pnl_percent FLOAT NOT NULL
                )
            """))
            
            conn.execute(text("""
                INSERT INTO portfolio_snapshots_new 
                (id, portfolio_id, snapshot_date, total_value, stocks_value, total_pnl, total_pnl_percent)
                SELECT id, portfolio_id, snapshot_date, total_value, 
                       COALESCE(stocks_value, total_value - COALESCE(cash_value, 0)),
                       total_pnl, total_pnl_percent
                FROM portfolio_snapshots
            """))
            
            conn.execute(text("DROP TABLE portfolio_snapshots"))
            conn.execute(text("ALTER TABLE portfolio_snapshots_new RENAME TO portfolio_snapshots"))
            
            conn.execute(text("""
                SELECT setval('portfolio_snapshots_id_seq', 
                (SELECT MAX(id) FROM portfolio_snapshots))
            """))
            
            st.success("Миграция базы данных выполнена успешно!")
            
        except Exception as e:
            st.error(f"Ошибка миграции: {e}")
            Base.metadata.drop_all(engine)
            Base.metadata.create_all(engine)