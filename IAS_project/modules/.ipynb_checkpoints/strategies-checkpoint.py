import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
from datetime import datetime
from modules.moex_client import moex

def display_strategies():
    st.title("🎯 Стратегии")
    current_time = datetime.now().strftime('%H:%M')
    st.caption(f"Обновлено: {current_time}")
    analysis_config = display_sidebar_config()
    if analysis_config:
        display_strategy_analysis(analysis_config)
    else:
        display_welcome_message()

def display_sidebar_config():
    config = {}
    with st.sidebar:
        st.markdown("## ⚙️ Настройки анализа")
        st.divider()
        st.markdown("### 🔍 Выбор акции")
        search = st.text_input("Введите тикер", placeholder="SBER, GAZP...")
        if search and len(search.strip()) >= 2:
            try:
                results = moex.search_stocks(search)
                if not results.empty:
                    options = results.apply(
                        lambda row: f"{row['symbol']} - {row['name']}", 
                        axis=1
                    ).tolist()
                    selected_option = st.selectbox(
                        "Выберите акцию:",
                        options=options,
                        key="sidebar_stock_select"
                    )
                    if selected_option:
                        selected_symbol = selected_option.split(" - ")[0]
                        selected_stock = results[results['symbol'] == selected_symbol].iloc[0]
                        config['stock'] = {
                            'symbol': selected_symbol,
                            'name': selected_stock['name']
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
            except:
                pass
        elif search:
            st.info("Введите минимум 2 символа")
        st.divider()
        if config.get('stock'):
            st.markdown("### 🎯 Выбор стратегии")
            strategies = {
                "sma": {
                    "name": "Скользящие средние",
                    "desc": "Пересечение быстрой и медленной SMA"
                },
                "rsi": {
                    "name": "RSI",
                    "desc": "Индекс относительной силы"
                },
                "bb": {
                    "name": "Ленты Боллинджера",
                    "desc": "Каналы волатильности"
                },
                "macd": {
                    "name": "MACD",
                    "desc": "Схождение/расхождение средних"
                }
            }
            selected_strategy = st.selectbox(
                "Стратегия",
                list(strategies.keys()),
                format_func=lambda x: strategies[x]['name'],
                key="sidebar_strategy_select"
            )
            if selected_strategy:
                config['strategy'] = {
                    'key': selected_strategy,
                    'name': strategies[selected_strategy]['name'],
                    'desc': strategies[selected_strategy]['desc']
                }
            st.divider()
            st.markdown("### 📅 Период анализа")
            period_options = {
                "1 месяц": 30,
                "3 месяца": 90,
                "6 месяцев": 180,
                "1 год": 365,
                "2 года": 730
            }
            selected_period = st.selectbox(
                "Период",
                list(period_options.keys()),
                index=2,
                key="sidebar_period_select"
            )
            config['period'] = {
                'name': selected_period,
                'days': period_options[selected_period]
            }
            st.divider()
            st.markdown("### ⚙️ Параметры стратегии")
            params = {}
            if selected_strategy == "sma":
                params['fast_period'] = st.slider("Быстрая SMA", 5, 50, 20)
                params['slow_period'] = st.slider("Медленная SMA", 10, 200, 50)
            elif selected_strategy == "rsi":
                params['rsi_period'] = st.slider("Период RSI", 5, 30, 14)
                params['oversold_level'] = st.slider("Уровень перепроданности", 10, 40, 30)
                params['overbought_level'] = st.slider("Уровень перекупленности", 60, 90, 70)
            elif selected_strategy == "bb":
                params['period'] = st.slider("Период", 10, 50, 20)
                params['std_dev'] = st.slider("Стандартное отклонение", 1.0, 3.0, 2.0)
            elif selected_strategy == "macd":
                params['fast_period'] = st.slider("Быстрая EMA", 5, 20, 12)
                params['slow_period'] = st.slider("Медленная EMA", 15, 40, 26)
                params['signal_period'] = st.slider("Сигнальная", 5, 15, 9)
            config['params'] = params
            st.divider()
            if st.button("📊 Проанализировать", type="primary", use_container_width=True):
                config['run_analysis'] = True
        else:
            st.info("Выберите акцию для анализа")
    return config if config.get('run_analysis', False) else None

def display_welcome_message():
    st.info("Выберите акцию и стратегию для анализа в боковой панели слева.")

def display_strategy_analysis(config):
    stock = config['stock']
    strategy = config['strategy']
    period = config['period']
    params = config['params']
    st.subheader(f"{stock['symbol']} - {stock['name']}")
    st.markdown(f"**Стратегия:** {strategy['name']} • **Период:** {period['name']}")
    with st.spinner(f"Загрузка данных за {period['name']}..."):
        history = moex.get_historical_prices(stock['symbol'], period['days'])
    if not history.empty:
        signals = apply_strategy(history, strategy['key'], params)
        st.markdown("### 📊 График стратегии")
        fig = create_strategy_chart(history, signals, strategy['key'])
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("### 📈 Статистика")
        display_strategy_statistics(history, signals, strategy['key'])
        st.markdown("### 🎯 Текущий сигнал")
        display_current_signal(history, signals)
        st.markdown("### ⚡ Действия")
        col_btn1, col_btn2, col_btn3 = st.columns(3)
        with col_btn1:
            if st.button("🧪 Тестировать стратегию", type="primary", use_container_width=True):
                st.session_state['backtest_stock'] = stock['symbol']
                st.session_state['backtest_strategy'] = strategy['key']
                st.session_state['backtest_params'] = params
                st.session_state['backtest_period'] = period['name']
                st.rerun()
        with col_btn2:
            if st.button("🔄 Обновить анализ", use_container_width=True):
                st.rerun()
        with col_btn3:
            if st.button("📋 Детальная статистика", type="secondary", use_container_width=True):
                with st.expander("📊 Детальная статистика", expanded=True):
                    display_detailed_stats(history, signals)
    else:
        st.info("Нет данных для анализа")

def apply_strategy(df: pd.DataFrame, strategy_key: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    if strategy_key in ["sma", "sma_crossover"]:
        fast = params.get('fast_period', 20)
        slow = params.get('slow_period', 50)
        df['SMA_fast'] = df['CLOSE'].rolling(window=fast).mean()
        df['SMA_slow'] = df['CLOSE'].rolling(window=slow).mean()
        df['signal'] = 0
        df.loc[(df['SMA_fast'] > df['SMA_slow']) & 
               (df['SMA_fast'].shift(1) <= df['SMA_slow'].shift(1)), 'signal'] = 1
        df.loc[(df['SMA_fast'] < df['SMA_slow']) & 
               (df['SMA_fast'].shift(1) >= df['SMA_slow'].shift(1)), 'signal'] = -1
    elif strategy_key in ["rsi", "rsi_oversold"]:
        period = params.get('rsi_period', 14)
        oversold = params.get('oversold_level', 30)
        overbought = params.get('overbought_level', 70)
        delta = df['CLOSE'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        df['signal'] = 0
        df.loc[df['RSI'] < oversold, 'signal'] = 1
        df.loc[df['RSI'] > overbought, 'signal'] = -1
    elif strategy_key in ["bb", "bollinger_bands"]:
        period = params.get('period', 20)
        std_dev = params.get('std_dev', 2.0)
        df['SMA'] = df['CLOSE'].rolling(window=period).mean()
        df['std'] = df['CLOSE'].rolling(window=period).std()
        df['BB_upper'] = df['SMA'] + (df['std'] * std_dev)
        df['BB_lower'] = df['SMA'] - (df['std'] * std_dev)
        df['signal'] = 0
        df.loc[df['CLOSE'] < df['BB_lower'], 'signal'] = 1
        df.loc[df['CLOSE'] > df['BB_upper'], 'signal'] = -1
    elif strategy_key in ["macd", "macd_crossover"]:
        fast = params.get('fast_period', 12)
        slow = params.get('slow_period', 26)
        signal = params.get('signal_period', 9)
        ema_fast = df['CLOSE'].ewm(span=fast, adjust=False).mean()
        ema_slow = df['CLOSE'].ewm(span=slow, adjust=False).mean()
        df['MACD'] = ema_fast - ema_slow
        df['MACD_signal'] = df['MACD'].ewm(span=signal, adjust=False).mean()
        df['signal'] = 0
        df.loc[(df['MACD'] > df['MACD_signal']) & 
               (df['MACD'].shift(1) <= df['MACD_signal'].shift(1)), 'signal'] = 1
        df.loc[(df['MACD'] < df['MACD_signal']) & 
               (df['MACD'].shift(1) >= df['MACD_signal'].shift(1)), 'signal'] = -1
    else:
        df['signal'] = 0
    df['signal'] = df['signal'].fillna(0)
    df['signal'] = df['signal'].astype(int)
    return df

def create_strategy_chart(df, signals, strategy):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['TRADEDATE'],
        y=df['CLOSE'],
        mode='lines',
        name='Цена',
        line=dict(color='#1f77b4', width=2)
    ))
    if strategy == "sma":
        fig.add_trace(go.Scatter(
            x=signals['TRADEDATE'],
            y=signals['SMA_fast'],
            mode='lines',
            name='Быстрая SMA',
            line=dict(color='orange', width=1)
        ))
        fig.add_trace(go.Scatter(
            x=signals['TRADEDATE'],
            y=signals['SMA_slow'],
            mode='lines',
            name='Медленная SMA',
            line=dict(color='red', width=1)
        ))
    elif strategy == "bb":
        fig.add_trace(go.Scatter(
            x=signals['TRADEDATE'],
            y=signals['BB_upper'],
            mode='lines',
            name='Верхняя лента',
            line=dict(color='gray', width=1)
        ))
        fig.add_trace(go.Scatter(
            x=signals['TRADEDATE'],
            y=signals['BB_lower'],
            mode='lines',
            name='Нижняя лента',
            line=dict(color='gray', width=1),
            fill='tonexty'
        ))
    buy_signals = signals[signals['signal'] == 1]
    sell_signals = signals[signals['signal'] == -1]
    if not buy_signals.empty:
        fig.add_trace(go.Scatter(
            x=buy_signals['TRADEDATE'],
            y=buy_signals['CLOSE'],
            mode='markers',
            name='Сигнал покупки',
            marker=dict(symbol='triangle-up', size=10, color='green')
        ))
    if not sell_signals.empty:
        fig.add_trace(go.Scatter(
            x=sell_signals['TRADEDATE'],
            y=sell_signals['CLOSE'],
            mode='markers',
            name='Сигнал продажи',
            marker=dict(symbol='triangle-down', size=10, color='red')
        ))
    fig.update_layout(
        height=400,
        template='plotly_white',
        showlegend=True,
        hovermode='x',
        xaxis_title='Дата',
        yaxis_title='Цена, ₽'
    )
    return fig

def display_strategy_statistics(df, signals, strategy):
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if len(df) > 1:
            start_price = df['CLOSE'].iloc[0]
            end_price = df['CLOSE'].iloc[-1]
            period_change = end_price - start_price
            period_change_percent = (period_change / start_price * 100) if start_price > 0 else 0
            st.metric(
                "Изменение цены",
                f"{period_change:+.2f} ₽",
                f"{period_change_percent:+.1f}%"
            )
    with col2:
        if len(df) > 1:
            volatility = df['CLOSE'].pct_change().std() * 100
            st.metric("Волатильность", f"{volatility:.1f}%")
    with col3:
        buy_signals = len(signals[signals['signal'] == 1])
        sell_signals = len(signals[signals['signal'] == -1])
        total_signals = buy_signals + sell_signals
        st.metric("Всего сигналов", total_signals)
    with col4:
        if total_signals > 0:
            buy_percent = (buy_signals / total_signals) * 100
            st.metric("Сигналов покупки", buy_signals, f"{buy_percent:.0f}%")

def display_current_signal(df, signals):
    if signals.empty:
        return
    latest = signals.iloc[-1]
    current_signal = "Удержание"
    color = "gray"
    explanation = ""
    if 'signal' in latest:
        if latest['signal'] == 1:
            current_signal = "ПОКУПКА"
            color = "green"
            explanation = "Сигнал на покупку"
        elif latest['signal'] == -1:
            current_signal = "ПРОДАЖА"
            color = "red"
            explanation = "Сигнал на продажу"
    col_signal1, col_signal2 = st.columns([1, 2])
    with col_signal1:
        st.markdown(f"""
        <div style='background-color: {color}; color: white; padding: 20px; 
                    border-radius: 10px; text-align: center;'>
            <h2>{current_signal}</h2>
            <p style='margin: 0; font-size: 12px; opacity: 0.9;'>{explanation}</p>
        </div>
        """, unsafe_allow_html=True)
    with col_signal2:
        latest_price = df['CLOSE'].iloc[-1]
        price_change = df['CLOSE'].iloc[-1] - df['CLOSE'].iloc[-2] if len(df) > 1 else 0
        col_price1, col_price2 = st.columns(2)
        with col_price1:
            st.metric("Текущая цена", f"{latest_price:.2f} ₽")
        with col_price2:
            st.metric("Изменение", f"{price_change:+.2f} ₽")

def display_detailed_stats(df, signals):
    if len(df) > 1:
        start_date = df['TRADEDATE'].iloc[0].strftime('%d.%m.%Y')
        end_date = df['TRADEDATE'].iloc[-1].strftime('%d.%m.%Y')
        days_count = len(df)
        start_price = df['CLOSE'].iloc[0]
        end_price = df['CLOSE'].iloc[-1]
        max_price = df['CLOSE'].max()
        min_price = df['CLOSE'].min()
        avg_price = df['CLOSE'].mean()
        returns = df['CLOSE'].pct_change()
        daily_volatility = returns.std() * 100
        annual_volatility = returns.std() * np.sqrt(252) * 100
        buy_signals = len(signals[signals['signal'] == 1])
        sell_signals = len(signals[signals['signal'] == -1])
        total_signals = buy_signals + sell_signals
        stats_data = {
            "Показатель": [
                "Период", "Дней в данных",
                "Начальная цена", "Конечная цена", 
                "Максимум", "Минимум", "Средняя",
                "Дневная волатильность", "Годовая волатильность",
                "Сигналов покупки", "Сигналов продажи", "Всего сигналов"
            ],
            "Значение": [
                f"{start_date} - {end_date}", f"{days_count}",
                f"{start_price:.2f} ₽", f"{end_price:.2f} ₽",
                f"{max_price:.2f} ₽", f"{min_price:.2f} ₽", f"{avg_price:.2f} ₽",
                f"{daily_volatility:.2f}%", f"{annual_volatility:.1f}%",
                f"{buy_signals}", f"{sell_signals}", f"{total_signals}"
            ]
        }
        stats_df = pd.DataFrame(stats_data)
        st.dataframe(stats_df, use_container_width=True, hide_index=True)