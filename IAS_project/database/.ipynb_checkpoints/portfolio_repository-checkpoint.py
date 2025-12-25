from sqlalchemy.orm import Session
from sqlalchemy import and_, desc, func
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import pandas as pd
import streamlit as st

from .models import (
    User, Portfolio, Position, Transaction, 
    SecurityMetadata, PortfolioSnapshot
)


class PortfolioRepository:
    def __init__(self, session: Session):
        self.session = session
    
    def get_or_create_user(self, username: str, email: str = None) -> User:
        user = self.session.query(User).filter_by(username=username).first()
        
        if not user:
            user = User(username=username, email=email)
            self.session.add(user)
            self.session.commit()
            self.create_default_portfolio(user.id)
        
        return user
    
    def create_default_portfolio(self, user_id: int) -> Portfolio:
        portfolio = Portfolio(
            user_id=user_id,
            name="Мой портфель",
            description="Основной портфель",
            is_default=True
        )
        
        self.session.add(portfolio)
        self.session.commit()
        return portfolio
    
    def get_user_portfolios(self, user_id: int) -> List[Portfolio]:
        return self.session.query(Portfolio).filter_by(user_id=user_id).all()
    
    def get_portfolio_by_id(self, portfolio_id: int) -> Optional[Portfolio]:
        return self.session.query(Portfolio).get(portfolio_id)
    
    def create_portfolio(self, user_id: int, name: str, 
                        description: str = None) -> Portfolio:
        portfolio = Portfolio(
            user_id=user_id,
            name=name,
            description=description,
            is_default=False
        )
        
        self.session.add(portfolio)
        self.session.commit()
        return portfolio
    
    def delete_portfolio(self, portfolio_id: int) -> bool:
        portfolio = self.get_portfolio_by_id(portfolio_id)
        if portfolio:
            self.session.delete(portfolio)
            self.session.commit()
            return True
        return False
    
    def add_position(self, portfolio_id: int, symbol: str, 
                    quantity: int, price: float) -> Position:
        existing_position = self.session.query(Position).filter_by(
            portfolio_id=portfolio_id, 
            symbol=symbol
        ).first()
        
        if existing_position:
            total_cost = (existing_position.quantity * existing_position.avg_price) + (quantity * price)
            total_quantity = existing_position.quantity + quantity
            existing_position.avg_price = total_cost / total_quantity
            existing_position.quantity = total_quantity
            existing_position.last_updated = datetime.now()
            position = existing_position
        else:
            position = Position(
                portfolio_id=portfolio_id,
                symbol=symbol,
                quantity=quantity,
                avg_price=price,
                added_date=datetime.now(),
                last_updated=datetime.now()
            )
            self.session.add(position)
        
        portfolio = self.get_portfolio_by_id(portfolio_id)
        if portfolio:
            portfolio.updated_at = datetime.now()
        
        self.session.commit()
        return position
    
    def remove_position(self, portfolio_id: int, symbol: str, 
                       quantity: int = None) -> bool:
        position = self.session.query(Position).filter_by(
            portfolio_id=portfolio_id, 
            symbol=symbol
        ).first()
        
        if not position:
            return False
        
        if quantity is None or quantity >= position.quantity:
            self.session.delete(position)
        else:
            position.quantity -= quantity
            position.last_updated = datetime.now()
        
        portfolio = self.get_portfolio_by_id(portfolio_id)
        if portfolio:
            portfolio.updated_at = datetime.now()
        
        self.session.commit()
        return True
    
    def update_position_price(self, portfolio_id: int, symbol: str, 
                            current_price: float) -> bool:
        position = self.session.query(Position).filter_by(
            portfolio_id=portfolio_id, 
            symbol=symbol
        ).first()
        
        if position:
            position.current_price = current_price
            position.last_updated = datetime.now()
            self.session.commit()
            return True
        return False
    
    def get_portfolio_positions(self, portfolio_id: int) -> List[Position]:
        return self.session.query(Position).filter_by(
            portfolio_id=portfolio_id
        ).all()
    
    def add_transaction(self, portfolio_id: int, transaction_type: str, 
                       symbol: str, quantity: int, price: float, 
                       notes: str = None) -> Transaction:
        transaction = Transaction(
            portfolio_id=portfolio_id,
            transaction_type=transaction_type,
            symbol=symbol,
            quantity=quantity,
            price=price,
            total_amount=quantity * price,
            transaction_date=datetime.now(),
            notes=notes
        )
        
        self.session.add(transaction)
        self.session.commit()
        return transaction
    
    def get_portfolio_transactions(self, portfolio_id: int, 
                                 limit: int = 100) -> List[Transaction]:
        return self.session.query(Transaction).filter_by(
            portfolio_id=portfolio_id
        ).order_by(desc(Transaction.transaction_date)).limit(limit).all()
    
    def get_transactions_by_symbol(self, portfolio_id: int, 
                                 symbol: str) -> List[Transaction]:
        return self.session.query(Transaction).filter_by(
            portfolio_id=portfolio_id,
            symbol=symbol
        ).order_by(desc(Transaction.transaction_date)).all()
    
    def get_portfolio_summary(self, portfolio_id: int) -> Dict:
        portfolio = self.get_portfolio_by_id(portfolio_id)
        if not portfolio:
            return {}
        
        positions = self.get_portfolio_positions(portfolio_id)
        
        total_invested = 0
        total_current = 0
        positions_data = []
        
        for position in positions:
            current_price = position.current_price or self.get_current_price(position.symbol)
            invested_value = position.quantity * position.avg_price
            current_value = position.quantity * current_price
            pnl = current_value - invested_value
            pnl_percent = (pnl / invested_value * 100) if invested_value > 0 else 0
            
            positions_data.append({
                'symbol': position.symbol,
                'quantity': position.quantity,
                'avg_price': position.avg_price,
                'current_price': current_price,
                'invested_value': invested_value,
                'current_value': current_value,
                'pnl': pnl,
                'pnl_percent': pnl_percent
            })
            
            total_invested += invested_value
            total_current += current_value
        
        for pos in positions_data:
            pos['weight'] = (pos['current_value'] / total_current * 100) if total_current > 0 else 0
        
        total_pnl = total_current - total_invested
        total_pnl_percent = (total_pnl / total_invested * 100) if total_invested > 0 else 0
        
        return {
            'portfolio': portfolio,
            'positions': positions_data,
            'total_invested': total_invested,
            'total_current': total_current,
            'stocks_value': total_current,
            'total_pnl': total_pnl,
            'total_pnl_percent': total_pnl_percent,
            'positions_count': len(positions)
        }
    
    def calculate_portfolio_allocation(self, portfolio_id: int) -> List[Dict]:
        summary = self.get_portfolio_summary(portfolio_id)
        
        allocation = []
        total_value = summary['total_current']
        
        for position in summary['positions']:
            weight = (position['current_value'] / total_value * 100) if total_value > 0 else 0
            allocation.append({
                'symbol': position['symbol'],
                'value': position['current_value'],
                'weight': weight
            })
        
        return sorted(allocation, key=lambda x: x['weight'], reverse=True)
    
    def get_portfolio_performance(self, portfolio_id: int, 
                                days: int = 30) -> List[Dict]:
        snapshots = self.session.query(PortfolioSnapshot).filter_by(
            portfolio_id=portfolio_id
        ).filter(
            PortfolioSnapshot.snapshot_date >= datetime.now() - timedelta(days=days)
        ).order_by(PortfolioSnapshot.snapshot_date).all()
        
        performance = []
        for snapshot in snapshots:
            performance.append({
                'date': snapshot.snapshot_date,
                'total_value': snapshot.total_value,
                'stocks_value': snapshot.stocks_value,
                'total_pnl': snapshot.total_pnl,
                'total_pnl_percent': snapshot.total_pnl_percent
            })
        
        return performance
    
    def create_portfolio_snapshot(self, portfolio_id: int) -> PortfolioSnapshot:
        summary = self.get_portfolio_summary(portfolio_id)
        
        snapshot = PortfolioSnapshot(
            portfolio_id=portfolio_id,
            total_value=summary['total_current'],
            stocks_value=summary['stocks_value'],
            total_pnl=summary['total_pnl'],
            total_pnl_percent=summary['total_pnl_percent']
        )
        
        self.session.add(snapshot)
        self.session.commit()
        return snapshot
    
    def update_security_metadata(self, symbol: str, name: str, 
                               sector: str = None, industry: str = None) -> SecurityMetadata:
        metadata = self.session.query(SecurityMetadata).filter_by(symbol=symbol).first()
        
        if metadata:
            metadata.name = name
            metadata.sector = sector
            metadata.industry = industry
            metadata.last_updated = datetime.now()
        else:
            metadata = SecurityMetadata(
                symbol=symbol,
                name=name,
                sector=sector,
                industry=industry
            )
            self.session.add(metadata)
        
        self.session.commit()
        return metadata
    
    def get_security_metadata(self, symbol: str) -> Optional[SecurityMetadata]:
        return self.session.query(SecurityMetadata).filter_by(symbol=symbol).first()
    
    def get_current_price(self, symbol: str) -> float:
        demo_prices = {
            'SBER': 300.50, 'GAZP': 165.80, 'LKOH': 7520.00,
            'GMKN': 18650.00, 'ROSN': 590.40, 'NVTK': 1800.00,
            'MTSS': 300.00, 'TATN': 700.00, 'ALRS': 200.00,
            'YNDX': 3000.00, 'TCSG': 2900.00, 'MOEX': 180.00,
            'MGNT': 8500.00, 'FIVE': 2500.00, 'OZON': 1500.00
        }
        return demo_prices.get(symbol, 100.00)
    
    def export_portfolio_to_csv(self, portfolio_id: int) -> str:
        import io
        
        summary = self.get_portfolio_summary(portfolio_id)
        positions_df = pd.DataFrame(summary['positions'])
        
        output = io.StringIO()
        positions_df.to_csv(output, index=False)
        
        return output.getvalue()
    
    def backup_portfolio(self, portfolio_id: int) -> Dict:
        portfolio = self.get_portfolio_by_id(portfolio_id)
        if not portfolio:
            return {}
        
        positions = self.get_portfolio_positions(portfolio_id)
        transactions = self.get_portfolio_transactions(portfolio_id, limit=1000)
        
        backup_data = {
            'portfolio': {
                'id': portfolio.id,
                'name': portfolio.name,
                'description': portfolio.description,
                'created_at': portfolio.created_at.isoformat(),
                'updated_at': portfolio.updated_at.isoformat()
            },
            'positions': [
                {
                    'symbol': p.symbol,
                    'quantity': p.quantity,
                    'avg_price': p.avg_price,
                    'added_date': p.added_date.isoformat(),
                    'last_updated': p.last_updated.isoformat()
                }
                for p in positions
            ],
            'transactions': [
                {
                    'transaction_type': t.transaction_type,
                    'symbol': t.symbol,
                    'quantity': t.quantity,
                    'price': t.price,
                    'total_amount': t.total_amount,
                    'transaction_date': t.transaction_date.isoformat(),
                    'notes': t.notes
                }
                for t in transactions
            ],
            'backup_date': datetime.now().isoformat()
        }
        
        return backup_data