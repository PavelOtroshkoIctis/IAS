import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
import numpy as np
import json
from modules.moex_client import moex
from database.models import init_database
from database.portfolio_repository import PortfolioRepository

class PortfolioManager:
    def __init__(self):
        Session = init_database()
        self.session = Session()
        self.repository = PortfolioRepository(self.session)
        self.user = self.repository.get_or_create_user(
            username="default_user",
            email="user@example.com"
        )
        self.portfolio = self._get_default_portfolio()
    
    def _get_default_portfolio(self):
        portfolios = self.repository.get_user_portfolios(self.user.id)
        if portfolios:
            default_portfolio = next(
                (p for p in portfolios if p.is_default), 
                portfolios[0]
            )
            return default_portfolio
        return None
    
    def add_position(self, symbol: str, quantity: int, price: float) -> bool:
        if not self.portfolio:
            return False
        try:
            position = self.repository.add_position(
                self.portfolio.id, symbol, quantity, price
            )
            self.repository.add_transaction(
                portfolio_id=self.portfolio.id,
                transaction_type='BUY',
                symbol=symbol,
                quantity=quantity,
                price=price,
                notes=f"Покупка {quantity} акций {symbol}"
            )
            self._update_security_metadata(symbol)
            self.repository.create_portfolio_snapshot(self.portfolio.id)
            return True
        except Exception as e:
            st.error(f"Ошибка при добавлении позиции: {e}")
            return False
    
    def remove_position(self, symbol: str, quantity: int = None) -> bool:
        if not self.portfolio:
            return False
        try:
            position = next(
                (p for p in self.repository.get_portfolio_positions(self.portfolio.id) 
                 if p.symbol == symbol), 
                None
            )
            if not position:
                return False
            current_price = self.get_current_price(symbol)
            success = self.repository.remove_position(
                self.portfolio.id, symbol, quantity
            )
            if success:
                sell_quantity = quantity if quantity else position.quantity
                self.repository.add_transaction(
                    portfolio_id=self.portfolio.id,
                    transaction_type='SELL',
                    symbol=symbol,
                    quantity=sell_quantity,
                    price=current_price,
                    notes=f"Продажа {sell_quantity} акций {symbol}"
                )
                self.repository.create_portfolio_snapshot(self.portfolio.id)
            return success
        except Exception as e:
            st.error(f"Ошибка при удалении позиции: {e}")
            return False
    
    def _update_security_metadata(self, symbol: str):
        try:
            stock_info = moex.get_stock_info(symbol)
            if stock_info:
                self.repository.update_security_metadata(
                    symbol=symbol,
                    name=stock_info.get('name', symbol),
                    sector=stock_info.get('sector', None)
                )
        except:
            pass
    
    def get_current_price(self, symbol: str) -> float:
        try:
            stock_info = moex.get_stock_info(symbol)
            if stock_info and 'last_price' in stock_info:
                return stock_info['last_price']
        except:
            pass
        demo_prices = {
            'SBER': 300.50, 'GAZP': 165.80, 'LKOH': 7520.00,
            'GMKN': 18650.00, 'ROSN': 590.40, 'NVTK': 1800.00,
            'MTSS': 300.00, 'TATN': 700.00, 'ALRS': 200.00,
            'YNDX': 3000.00, 'TCSG': 2900.00, 'MOEX': 180.00,
            'MGNT': 8500.00, 'FIVE': 2500.00, 'OZON': 1500.00
        }
        return demo_prices.get(symbol, 100.00)
    
    def get_portfolio_summary(self) -> dict:
        if not self.portfolio:
            return {}
        return self.repository.get_portfolio_summary(self.portfolio.id)
    
    def update_all_prices(self):
        if not self.portfolio:
            return
        positions = self.repository.get_portfolio_positions(self.portfolio.id)
        for position in positions:
            current_price = self.get_current_price(position.symbol)
            self.repository.update_position_price(
                self.portfolio.id, position.symbol, current_price
            )
        self.repository.create_portfolio_snapshot(self.portfolio.id)

portfolio_manager = PortfolioManager()

def display_portfolio():
    st.title("💼 Портфель")
    current_time = datetime.now().strftime('%H:%M')
    st.caption(f"Обновлено: {current_time}")
    tab1, tab2, tab3 = st.tabs(["📊 Обзор", "➕ Добавить", "📈 Аналитика"])
    with tab1:
        display_portfolio_overview()
    with tab2:
        display_add_position()
    with tab3:
        display_portfolio_analytics()

def display_portfolio_overview():
    summary = portfolio_manager.get_portfolio_summary()
    if not summary:
        st.info("Портфель не найден")
        return
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "Общая стоимость",
            f"{summary['total_current']:,.0f} ₽",
            delta=f"{summary['total_pnl_percent']:+.1f}%"
        )
    with col2:
        st.metric("Количество позиций", f"{summary['positions_count']}")
    with col3:
        st.metric(
            "Средняя доходность",
            f"{summary['total_pnl_percent']:+.1f}%"
        )
    st.divider()
    if summary['positions']:
        positions_df = pd.DataFrame(summary['positions'])
        display_df = positions_df[[
            'symbol', 'quantity', 'avg_price', 'current_price',
            'current_value', 'pnl', 'pnl_percent', 'weight'
        ]]
        display_df.columns = [
            'Тикер', 'Кол-во', 'Ср. цена', 'Тек. цена',
            'Стоимость', 'P&L (₽)', 'P&L (%)', 'Вес %'
        ]
        st.dataframe(
            display_df.style.format({
                'Ср. цена': '{:,.2f} ₽',
                'Тек. цена': '{:,.2f} ₽',
                'Стоимость': '{:,.0f} ₽',
                'P&L (₽)': '{:+,.0f} ₽',
                'P&L (%)': '{:+.2f}%',
                'Вес %': '{:.1f}%'
            }),
            use_container_width=True
        )
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button("🔄 Обновить цены", use_container_width=True):
                portfolio_manager.update_all_prices()
                st.rerun()
        with col_btn2:
            if st.button("🗑️ Очистить портфель", type="secondary", use_container_width=True):
                for position in summary['positions']:
                    portfolio_manager.remove_position(position['symbol'])
                st.success("Портфель очищен!")
                st.rerun()
    else:
        st.info("Портфель пуст. Добавьте акции для начала.")
    st.divider()
    if portfolio_manager.portfolio:
        transactions = portfolio_manager.repository.get_portfolio_transactions(
            portfolio_manager.portfolio.id, limit=10
        )
        if transactions:
            st.subheader("📋 Последние операции")
            for trans in transactions:
                col_date, col_info = st.columns([2, 3])
                with col_date:
                    st.text(trans.transaction_date.strftime('%d.%m %H:%M'))
                with col_info:
                    if trans.transaction_type == 'BUY':
                        st.markdown(f"**Куплено** {trans.quantity} {trans.symbol} за {trans.price:.2f} ₽")
                    else:
                        st.markdown(f"**Продано** {trans.quantity} {trans.symbol} за {trans.price:.2f} ₽")

def display_add_position():
    st.subheader("Добавить акцию в портфель")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### Поиск акции")
        search = st.text_input("Введите тикер", placeholder="SBER, GAZP, LKOH...")
        if search and len(search.strip()) >= 2:
            try:
                results = moex.search_stocks(search)
                if not results.empty:
                    selected = st.selectbox(
                        "Выберите акцию",
                        results['symbol'].tolist(),
                        format_func=lambda x: f"{x} - {results[results['symbol']==x]['name'].iloc[0]}"
                    )
                    if selected:
                        st.session_state['selected_stock'] = selected
                        stock_info = moex.get_stock_info(selected)
                        if stock_info:
                            st.info(f"""
                            **{stock_info.get('name', selected)}**
                            
                            Цена: {stock_info.get('last_price', 0):.2f} ₽
                            Изменение: {stock_info.get('change', 0):+.2f} ₽
                            """)
                else:
                    st.info("Акция не найдена. Попробуйте другой тикер.")
            except:
                pass
        elif search:
            st.info("Введите минимум 2 символа")
    with col2:
        st.markdown("### Параметры покупки")
        selected_symbol = st.session_state.get('selected_stock')
        if selected_symbol:
            current_price = portfolio_manager.get_current_price(selected_symbol)
            st.markdown(f"**{selected_symbol}**")
            st.markdown(f"Текущая цена: **{current_price:.2f} ₽**")
            quantity = st.number_input("Количество акций", min_value=1, value=10)
            buy_price = st.number_input("Цена покупки за акцию", min_value=0.01, 
                                      value=float(current_price), format="%.2f")
            total_cost = quantity * buy_price
            st.metric(
                "Стоимость покупки",
                f"{total_cost:,.0f} ₽"
            )
            if st.button("Купить", type="primary", use_container_width=True):
                if portfolio_manager.add_position(selected_symbol, quantity, buy_price):
                    st.success(f"✅ Куплено {quantity} акций {selected_symbol} на сумму {total_cost:,.0f} ₽")
                    if 'selected_stock' in st.session_state:
                        del st.session_state['selected_stock']
                    st.rerun()
                else:
                    st.error("❌ Ошибка при покупке")
        else:
            st.info("👈 Выберите акцию для покупки")
            st.markdown("### 🚀 Популярные акции")
            quick_stocks = [
                ("SBER", "Сбербанк", 300.50),
                ("GAZP", "Газпром", 165.80),
                ("LKOH", "Лукойл", 7520.00),
                ("GMKN", "Норникель", 18650.00)
            ]
            cols = st.columns(len(quick_stocks))
            for idx, (symbol, name, price) in enumerate(quick_stocks):
                with cols[idx]:
                    if st.button(f"{symbol}", use_container_width=True):
                        st.session_state['selected_stock'] = symbol
                        st.rerun()
                    st.caption(f"{name}")

def display_portfolio_analytics():
    summary = portfolio_manager.get_portfolio_summary()
    if summary and summary['positions']:
        st.subheader("📊 Распределение активов")
        positions_data = summary['positions']
        labels = [pos['symbol'] for pos in positions_data]
        values = [pos['current_value'] for pos in positions_data]
        colors = px.colors.qualitative.Set3
        fig = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            hole=0.3,
            marker=dict(colors=colors),
            textinfo='label+percent',
            textposition='auto'
        )])
        fig.update_layout(
            height=400,
            showlegend=True
        )
        st.plotly_chart(fig, use_container_width=True)
        st.subheader("📈 Вклад в доходность")
        symbols = [pos['symbol'] for pos in positions_data]
        pnl_values = [pos['pnl'] for pos in positions_data]
        pnl_percent = [pos['pnl_percent'] for pos in positions_data]
        fig_bar = go.Figure()
        fig_bar.add_trace(go.Bar(
            x=symbols,
            y=pnl_values,
            name='P&L (₽)',
            marker_color=np.where(np.array(pnl_values) >= 0, '#0a9c47', '#dc3545'),
            text=[f"{val:+,.0f} ₽" for val in pnl_values],
            textposition='auto'
        ))
        fig_bar.update_layout(
            title='Прибыль/убыток по позициям',
            xaxis_title='Акция',
            yaxis_title='P&L, ₽',
            height=400
        )
        st.plotly_chart(fig_bar, use_container_width=True)
        st.subheader("🏢 Анализ по секторам")
        sector_data = {}
        for pos in positions_data:
            metadata = portfolio_manager.repository.get_security_metadata(pos['symbol'])
            sector = metadata.sector if metadata else 'Неизвестно'
            if sector not in sector_data:
                sector_data[sector] = {
                    'value': 0,
                    'pnl': 0,
                    'count': 0
                }
            sector_data[sector]['value'] += pos['current_value']
            sector_data[sector]['pnl'] += pos['pnl']
            sector_data[sector]['count'] += 1
        if sector_data:
            sector_df = pd.DataFrame([
                {
                    'Сектор': sector,
                    'Стоимость': data['value'],
                    'P&L': data['pnl'],
                    'Позиций': data['count']
                }
                for sector, data in sector_data.items()
            ])
            sector_df['Доля'] = (sector_df['Стоимость'] / summary['total_current'] * 100).round(1)
            sector_df['Доходность %'] = (sector_df['P&L'] / (sector_df['Стоимость'] - sector_df['P&L']) * 100).round(1)
            st.dataframe(
                sector_df.style.format({
                    'Стоимость': '{:,.0f} ₽',
                    'P&L': '{:+,.0f} ₽',
                    'Доля': '{:.1f}%',
                    'Доходность %': '{:+.1f}%'
                }),
                use_container_width=True
            )
        st.subheader("📅 История портфеля")
        performance = portfolio_manager.repository.get_portfolio_performance(
            portfolio_manager.portfolio.id, days=30
        )
        if performance:
            perf_df = pd.DataFrame(performance)
            fig_line = go.Figure()
            fig_line.add_trace(go.Scatter(
                x=perf_df['date'],
                y=perf_df['total_value'],
                mode='lines',
                name='Стоимость портфеля',
                line=dict(color='#1f77b4', width=2)
            ))
            fig_line.update_layout(
                title='Динамика стоимости портфеля',
                xaxis_title='Дата',
                yaxis_title='Стоимость, ₽',
                height=400
            )
            st.plotly_chart(fig_line, use_container_width=True)
        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            if st.button("📥 Экспорт в CSV", use_container_width=True):
                csv_data = portfolio_manager.repository.export_portfolio_to_csv(
                    portfolio_manager.portfolio.id
                )
                st.download_button(
                    label="Скачать CSV",
                    data=csv_data,
                    file_name=f"portfolio_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
        with col_exp2:
            if st.button("📤 Резервная копия", use_container_width=True):
                backup = portfolio_manager.repository.backup_portfolio(
                    portfolio_manager.portfolio.id
                )
                json_data = json.dumps(backup, indent=2, ensure_ascii=False)
                st.download_button(
                    label="Скачать JSON",
                    data=json_data,
                    file_name=f"portfolio_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )
    else:
        st.info("Добавьте акции в портфель для анализа")
        with st.expander("ℹ️ Что можно анализировать?"):
            st.markdown("""
            ### 📊 После добавления акций вы сможете:
            
            1. **Распределение активов** - круговой график состава портфеля
            2. **Вклад в доходность** - какая акция приносит больше прибыли
            3. **Анализ по секторам** - распределение по отраслям экономики
            4. **История портфеля** - динамика стоимости за 30 дней
            5. **Экспорт данных** - скачать портфель в CSV или JSON
            """)