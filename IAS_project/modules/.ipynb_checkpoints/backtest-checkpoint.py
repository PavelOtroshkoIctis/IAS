import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

from modules.moex_client import moex
from modules.strategies import apply_strategy

def display_backtest():
    st.title("🧪 Бэк-тест стратегий")
    st.markdown("**Тестирование торговых стратегий на исторических данных**")
    current_time = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
    st.caption(f"Данные на: {current_time}")
    st.markdown("---")
    backtest_config = display_sidebar_config()
    if backtest_config:
        run_backtest(backtest_config)
    else:
        display_welcome_message()
    display_footer()

def display_sidebar_config():
    config = {}
    with st.sidebar:
        st.markdown("## ⚙️ Настройки бэк-теста")
        st.divider()
        st.markdown("### 📈 Выбор акции")
        search_query = st.text_input(
            "Введите тикер или название:",
            placeholder="Например: SBER, GAZP, LKOH",
            key="backtest_stock_search"
        )
        if search_query and len(search_query.strip()) >= 2:
            with st.spinner(f"Поиск акций..."):
                search_results = moex.search_stocks(search_query)
            if not search_results.empty:
                options = search_results.apply(
                    lambda row: f"{row['symbol']} - {row['name']}", axis=1
                ).tolist()
                selected_option = st.selectbox(
                    "Выберите акцию для тестирования:",
                    options=options,
                    key="backtest_stock_select"
                )
                if selected_option:
                    selected_symbol = selected_option.split(" - ")[0]
                    selected_stock = search_results[
                        search_results['symbol'] == selected_symbol
                    ].iloc[0].to_dict()
                    config['stock'] = {
                        'symbol': selected_symbol,
                        'name': selected_stock['name'],
                        'full_name': selected_stock['name']
                    }
                    try:
                        stock_info = moex.get_stock_info(selected_symbol)
                        if stock_info:
                            st.info(f"""
                            **{selected_symbol}**
                            Цена: {stock_info.get('last_price', 0):.2f} ₽
                            Изменение: {stock_info.get('change', 0):+.2f} ₽
                            """)
                    except:
                        pass
            else:
                st.warning("Акции не найдены")
        elif search_query:
            st.info("Введите минимум 2 символа")
        st.divider()
        if config.get('stock'):
            st.markdown("### 🎯 Выбор стратегии")
            strategies = {
                "sma_crossover": {
                    "name": "Скользящие средние (SMA)",
                    "description": "Покупка при пересечении быстрой SMA медленной снизу вверх"
                },
                "rsi_oversold": {
                    "name": "RSI Перепроданность",
                    "description": "Покупка при RSI ниже 30 (перепроданность)"
                },
                "bollinger_bands": {
                    "name": "Ленты Боллинджера",
                    "description": "Покупка при касании нижней ленты"
                },
                "macd_crossover": {
                    "name": "MACD Пересечение",
                    "description": "Покупка при пересечении MACD сигнальной линии"
                }
            }
            selected_strategy_key = st.selectbox(
                "Выберите стратегию:",
                list(strategies.keys()),
                format_func=lambda x: strategies[x]['name'],
                key="backtest_strategy_select"
            )
            if selected_strategy_key:
                config['strategy'] = strategies[selected_strategy_key]
                config['strategy_key'] = selected_strategy_key
                st.caption(strategies[selected_strategy_key]['description'])
            st.divider()
            st.markdown("### ⚙️ Параметры стратегии")
            params = {}
            if selected_strategy_key == "sma_crossover":
                params['fast_period'] = st.slider("Быстрая SMA", 5, 50, 20)
                params['slow_period'] = st.slider("Медленная SMA", 10, 200, 50)
            elif selected_strategy_key == "rsi_oversold":
                params['rsi_period'] = st.slider("Период RSI", 5, 30, 14)
                params['oversold_level'] = st.slider("Уровень перепроданности", 10, 40, 30)
                params['overbought_level'] = st.slider("Уровень перекупленности", 60, 90, 70)
            elif selected_strategy_key == "bollinger_bands":
                params['period'] = st.slider("Период", 10, 50, 20)
                params['std_dev'] = st.slider("Стандартное отклонение", 1.0, 3.0, 2.0)
            elif selected_strategy_key == "macd_crossover":
                params['fast_period'] = st.slider("Быстрая EMA", 5, 20, 12)
                params['slow_period'] = st.slider("Медленная EMA", 15, 40, 26)
                params['signal_period'] = st.slider("Сигнальная", 5, 15, 9)
            config['strategy']['params'] = params
            st.divider()
            st.markdown("### 📅 Параметры тестирования")
            period_options = {
                "3 месяца": 90,
                "6 месяцев": 180,
                "1 год": 365,
                "2 года": 730,
                "3 года": 1095
            }
            selected_period = st.selectbox(
                "Период тестирования:",
                list(period_options.keys()),
                index=2
            )
            config['period_days'] = period_options[selected_period]
            config['period_name'] = selected_period
            initial_capital = st.number_input(
                "Начальный капитал (₽):",
                min_value=10000,
                max_value=10000000,
                value=1000000,
                step=10000,
                format="%d"
            )
            config['initial_capital'] = initial_capital
            commission = st.slider(
                "Комиссия (% за сделку):",
                min_value=0.0,
                max_value=1.0,
                value=0.05,
                step=0.01,
                format="%.2f%%"
            )
            config['commission'] = commission / 100
            position_type = st.radio(
                "Размер позиции:",
                ["Фиксированная сумма", "Весь капитал"],
                horizontal=True
            )
            if position_type == "Фиксированная сумма":
                position_size = st.number_input(
                    "Сумма на сделку (₽):",
                    min_value=10000,
                    max_value=1000000,
                    value=100000,
                    step=10000
                )
                config['position_size'] = position_size
                config['position_type'] = "fixed"
            else:
                config['position_type'] = "all"
            st.divider()
            if st.button("🚀 Запустить бэк-тест", type="primary", use_container_width=True):
                config['run_test'] = True
        else:
            st.info("Выберите акцию для тестирования")
    return config if config.get('run_test', False) else None

def display_welcome_message():
    st.info("Выберите акцию и настройте параметры бэк-теста в боковой панели слева.")

def run_backtest(config: dict):
    st.subheader("📊 Результаты бэк-теста")
    st.markdown(f"**Акция:** {config['stock']['name']} ({config['stock']['symbol']})")
    st.markdown(f"**Стратегия:** {config['strategy']['name']} • **Период:** {config['period_name']}")
    with st.spinner(f"Запуск теста для {config['stock']['symbol']}..."):
        history_df = moex.get_historical_prices(
            config['stock']['symbol'], 
            config['period_days']
        )
        if history_df.empty:
            st.error("Не удалось загрузить исторические данные")
            return
        signals_df = apply_strategy(
            history_df, 
            config['strategy_key'], 
            config['strategy']['params']
        )
        results = simulate_trading(
            signals_df, 
            config['initial_capital'],
            config['commission'],
            config.get('position_size', 0),
            config.get('position_type', 'fixed')
        )
        display_backtest_results(results, config)

def simulate_trading(df: pd.DataFrame, initial_capital: float, 
                    commission: float, position_size: float, 
                    position_type: str) -> dict:
    if df.empty or 'signal' not in df.columns:
        return {}
    results_df = df.copy()
    capital = initial_capital
    position = 0
    entry_price = 0
    trades = []
    capital_history = []
    dates_history = []
    for i in range(len(results_df)):
        current_date = results_df.iloc[i]['TRADEDATE']
        current_price = results_df.iloc[i]['CLOSE']
        signal = results_df.iloc[i]['signal']
        if position == 0:
            if signal == 1:
                if position_type == 'all':
                    trade_amount = capital
                else:
                    trade_amount = min(position_size, capital)
                if trade_amount > 0:
                    position = 1
                    entry_price = current_price
                    shares = trade_amount / entry_price
                    commission_cost = trade_amount * commission
                    capital -= (trade_amount + commission_cost)
                    trades.append({
                        'entry_date': current_date,
                        'entry_price': entry_price,
                        'type': 'BUY',
                        'shares': shares,
                        'amount': trade_amount,
                        'commission': commission_cost
                    })
        elif position == 1:
            if signal == -1:
                trade = trades[-1]
                exit_price = current_price
                exit_amount = trade['shares'] * exit_price
                commission_cost = exit_amount * commission
                capital += (exit_amount - commission_cost)
                pnl = exit_amount - trade['amount'] - trade['commission'] - commission_cost
                pnl_percent = (pnl / trade['amount']) * 100
                trade.update({
                    'exit_date': current_date,
                    'exit_price': exit_price,
                    'exit_amount': exit_amount,
                    'exit_commission': commission_cost,
                    'pnl': pnl,
                    'pnl_percent': pnl_percent,
                    'status': 'CLOSED'
                })
                position = 0
        if position == 1:
            current_trade = trades[-1]
            current_value = current_trade['shares'] * current_price
            total_capital = capital + current_value
        else:
            total_capital = capital
        capital_history.append(total_capital)
        dates_history.append(current_date)
    if position == 1 and trades:
        last_price = results_df.iloc[-1]['CLOSE']
        trade = trades[-1]
        exit_amount = trade['shares'] * last_price
        commission_cost = exit_amount * commission
        capital += (exit_amount - commission_cost)
        pnl = exit_amount - trade['amount'] - trade['commission'] - commission_cost
        pnl_percent = (pnl / trade['amount']) * 100
        trade.update({
            'exit_date': results_df.iloc[-1]['TRADEDATE'],
            'exit_price': last_price,
            'exit_amount': exit_amount,
            'exit_commission': commission_cost,
            'pnl': pnl,
            'pnl_percent': pnl_percent,
            'status': 'CLOSED_END'
        })
        total_capital = capital
        capital_history[-1] = total_capital
    equity_curve = pd.DataFrame({
        'date': dates_history,
        'capital': capital_history
    })
    trades_df = pd.DataFrame(trades) if trades else pd.DataFrame()
    metrics = calculate_metrics(equity_curve, trades_df, initial_capital)
    return {
        'equity_curve': equity_curve,
        'trades': trades_df,
        'metrics': metrics,
        'initial_capital': initial_capital,
        'final_capital': capital_history[-1] if capital_history else initial_capital
    }

def calculate_metrics(equity_curve: pd.DataFrame, trades_df: pd.DataFrame, 
                     initial_capital: float) -> dict:
    if equity_curve.empty:
        return {}
    initial = equity_curve['capital'].iloc[0]
    final = equity_curve['capital'].iloc[-1]
    total_return = ((final - initial) / initial) * 100
    days = (equity_curve['date'].iloc[-1] - equity_curve['date'].iloc[0]).days
    annual_return = ((1 + total_return/100) ** (365/days) - 1) * 100 if days > 0 else 0
    equity_curve['peak'] = equity_curve['capital'].expanding().max()
    equity_curve['drawdown'] = (equity_curve['capital'] - equity_curve['peak']) / equity_curve['peak'] * 100
    max_drawdown = equity_curve['drawdown'].min()
    equity_curve['daily_return'] = equity_curve['capital'].pct_change() * 100
    volatility = equity_curve['daily_return'].std() * np.sqrt(252)
    risk_free_rate = 8.0
    sharpe_ratio = (annual_return - risk_free_rate) / volatility if volatility > 0 else 0
    negative_returns = equity_curve[equity_curve['daily_return'] < 0]['daily_return']
    downside_deviation = negative_returns.std() * np.sqrt(252) if len(negative_returns) > 0 else 0
    sortino_ratio = (annual_return - risk_free_rate) / downside_deviation if downside_deviation > 0 else 0
    if not trades_df.empty:
        profitable_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] < 0]
        total_trades = len(trades_df)
        win_rate = (len(profitable_trades) / total_trades * 100) if total_trades > 0 else 0
        avg_profit = profitable_trades['pnl'].mean() if len(profitable_trades) > 0 else 0
        avg_loss = abs(losing_trades['pnl'].mean()) if len(losing_trades) > 0 else 0
        profit_factor = (profitable_trades['pnl'].sum() / abs(losing_trades['pnl'].sum())) if len(losing_trades) > 0 and losing_trades['pnl'].sum() < 0 else float('inf')
        largest_win = trades_df['pnl'].max() if not trades_df.empty else 0
        largest_loss = trades_df['pnl'].min() if not trades_df.empty else 0
        avg_trade = trades_df['pnl'].mean() if not trades_df.empty else 0
    else:
        total_trades = 0
        win_rate = 0
        avg_profit = 0
        avg_loss = 0
        profit_factor = 0
        largest_win = 0
        largest_loss = 0
        avg_trade = 0
    calmar_ratio = annual_return / abs(max_drawdown) if max_drawdown < 0 else 0
    return {
        'total_return': round(total_return, 2),
        'annual_return': round(annual_return, 2),
        'max_drawdown': round(max_drawdown, 2),
        'volatility': round(volatility, 2),
        'sharpe_ratio': round(sharpe_ratio, 2),
        'sortino_ratio': round(sortino_ratio, 2),
        'calmar_ratio': round(calmar_ratio, 2),
        'total_trades': total_trades,
        'win_rate': round(win_rate, 2),
        'avg_profit': round(avg_profit, 2),
        'avg_loss': round(avg_loss, 2),
        'profit_factor': round(profit_factor, 2) if profit_factor != float('inf') else '∞',
        'largest_win': round(largest_win, 2),
        'largest_loss': round(largest_loss, 2),
        'avg_trade': round(avg_trade, 2)
    }

def display_backtest_results(results: dict, config: dict):
    if not results:
        st.error("Не удалось выполнить бэк-тест")
        return
    st.subheader("📈 Кривая капитала")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=results['equity_curve']['date'],
        y=results['equity_curve']['capital'],
        mode='lines',
        name='Капитал',
        line=dict(color='#1f77b4', width=3),
        hovertemplate='Дата: %{x|%d.%m.%Y}<br>Капитал: %{y:,.0f} ₽<extra></extra>'
    ))
    fig.add_hline(
        y=config['initial_capital'],
        line_dash="dash",
        line_color="gray",
        opacity=0.5,
        annotation_text=f"Начальный капитал: {config['initial_capital']:,.0f} ₽",
        annotation_position="bottom right"
    )
    if not results['trades'].empty:
        buy_dates = results['trades']['entry_date']
        sell_dates = results['trades']['exit_date']
        buy_capital = []
        for date in buy_dates:
            capital_value = results['equity_curve'][
                results['equity_curve']['date'] == date
            ]['capital'].values
            if len(capital_value) > 0:
                buy_capital.append(capital_value[0])
        sell_capital = []
        for date in sell_dates:
            capital_value = results['equity_curve'][
                results['equity_curve']['date'] == date
            ]['capital'].values
            if len(capital_value) > 0:
                sell_capital.append(capital_value[0])
        if buy_capital:
            fig.add_trace(go.Scatter(
                x=buy_dates,
                y=buy_capital,
                mode='markers',
                name='Покупки',
                marker=dict(
                    symbol='triangle-up',
                    size=12,
                    color='green',
                    line=dict(width=2, color='white')
                )
            ))
        if sell_capital:
            fig.add_trace(go.Scatter(
                x=sell_dates,
                y=sell_capital,
                mode='markers',
                name='Продажи',
                marker=dict(
                    symbol='triangle-down',
                    size=12,
                    color='red',
                    line=dict(width=2, color='white')
                )
            ))
    fig.update_layout(
        title='Динамика капитала',
        xaxis_title='Дата',
        yaxis_title='Капитал, ₽',
        hovermode='x unified',
        template='plotly_white',
        height=500,
        showlegend=True
    )
    st.plotly_chart(fig, use_container_width=True)
    st.subheader("📊 Ключевые метрики")
    metrics = results['metrics']
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(
            "Начальный капитал",
            f"{config['initial_capital']:,.0f} ₽"
        )
    with col2:
        st.metric(
            "Финальный капитал",
            f"{results['final_capital']:,.0f} ₽",
            delta=f"{metrics['total_return']:+.1f}%"
        )
    with col3:
        st.metric(
            "Общая доходность",
            f"{metrics['total_return']:+.1f}%"
        )
    with col4:
        st.metric(
            "Годовая доходность",
            f"{metrics['annual_return']:+.1f}%"
        )
    col5, col6, col7, col8 = st.columns(4)
    with col5:
        st.metric(
            "Макс. просадка",
            f"{metrics['max_drawdown']:.1f}%"
        )
    with col6:
        st.metric(
            "Коэф. Шарпа",
            f"{metrics['sharpe_ratio']:.2f}"
        )
    with col7:
        st.metric(
            "Коэф. Сортино",
            f"{metrics['sortino_ratio']:.2f}"
        )
    with col8:
        st.metric(
            "Всего сделок",
            f"{metrics['total_trades']}"
        )
    if metrics['total_trades'] > 0:
        st.subheader("💼 Статистика сделок")
        col9, col10, col11, col12 = st.columns(4)
        with col9:
            st.metric(
                "Win Rate",
                f"{metrics['win_rate']:.1f}%"
            )
        with col10:
            st.metric(
                "Профит-фактор",
                f"{metrics['profit_factor']}"
            )
        with col11:
            st.metric(
                "Ср. прибыль",
                f"{metrics['avg_profit']:,.0f} ₽"
            )
        with col12:
            st.metric(
                "Ср. убыток",
                f"{metrics['avg_loss']:,.0f} ₽"
            )
    if not results['trades'].empty:
        st.subheader("📋 История сделок")
        trades_display = results['trades'].copy()
        trades_display['#'] = range(1, len(trades_display) + 1)
        trades_display = trades_display[[
            '#', 'entry_date', 'exit_date', 'entry_price', 
            'exit_price', 'pnl', 'pnl_percent', 'status'
        ]]
        trades_display.columns = [
            '№', 'Дата покупки', 'Дата продажи', 'Цена входа',
            'Цена выхода', 'P&L (₽)', 'P&L (%)', 'Статус'
        ]
        trades_display['Дата покупки'] = trades_display['Дата покупки'].dt.strftime('%d.%m.%Y')
        trades_display['Дата продажи'] = trades_display['Дата продажи'].dt.strftime('%d.%m.%Y')
        def color_pnl(val):
            if val > 0:
                return 'color: #0a9c47; font-weight: bold;'
            elif val < 0:
                return 'color: #dc3545; font-weight: bold;'
            return ''
        st.dataframe(
            trades_display.style.format({
                'Цена входа': '{:,.2f} ₽',
                'Цена выхода': '{:,.2f} ₽',
                'P&L (₽)': '{:+,.0f} ₽',
                'P&L (%)': '{:+.2f}%'
            }).applymap(
                color_pnl,
                subset=['P&L (₽)', 'P&L (%)']
            ),
            hide_index=True,
            use_container_width=True,
            height=400
        )
    with st.expander("📈 Детальный анализ", expanded=False):
        st.markdown(f"""
        ### Анализ стратегии: {config['strategy']['name']}
        **Акция:** {config['stock']['name']} ({config['stock']['symbol']})
        **Период тестирования:** {config['period_name']}
        **Комиссия:** {config['commission']*100:.2f}% за сделку
        
        ### 📊 Интерпретация метрик:
        
        **✅ Хорошие показатели:**
        - **Доходность > 15% годовых** - стратегия прибыльна
        - **Коэф. Шарпа > 1.0** - хорошее соотношение доходности к риску
        - **Коэф. Сортино > 1.0** - низкий downside risk
        - **Профит-фактор > 1.5** - прибыль значительно превышает убытки
        - **Win Rate > 55%** - больше прибыльных сделок
        
        **⚠️ Требуют внимания:**
        - **Макс. просадка < -20%** - высокий риск
        - **Коэф. Шарпа < 0.5** - плохое соотношение риск/доходность
        - **Профит-фактор < 1.2** - низкая эффективность
        - **Win Rate < 45%** - много убыточных сделок
        """)
        if st.button("🔄 Запустить новый тест", type="secondary", use_container_width=True):
            st.rerun()

def display_footer():
    st.caption("")