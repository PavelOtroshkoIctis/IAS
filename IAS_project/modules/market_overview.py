import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from modules.moex_client import moex

def display_market_overview():
    if 'selected_stock' not in st.session_state:
        st.session_state.selected_stock = None
    if 'stock_data' not in st.session_state:
        st.session_state.stock_data = None
    if 'last_search_query' not in st.session_state:
        st.session_state.last_search_query = ""
    if 'chart_period' not in st.session_state:
        st.session_state.chart_period = "30 дней"
    
    st.title("📊 Обзор рынка")
    st.markdown("**Анализ акций Московской биржи**")
    current_time = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
    st.caption(f"Данные на: {current_time}")
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("🔄 Обновить данные", type="primary"):
            st.session_state.stock_data = None
            st.rerun()
    st.markdown("---")
    selected_stock_data = display_sidebar_search()
    if selected_stock_data:
        st.session_state.selected_stock = selected_stock_data.get('symbol')
        st.session_state.stock_data = selected_stock_data
    stock_data = st.session_state.stock_data
    if stock_data:
        display_stock_details(stock_data)
    if stock_data:
        display_price_chart(stock_data)
    else:
        display_welcome_message()
    display_footer()

def display_sidebar_search():
    with st.sidebar:
        st.markdown("## 🔍 Поиск акций")
        st.markdown("---")
        st.markdown("### 🚀 Популярные акции")
        popular_col1, popular_col2 = st.columns(2)
        popular_stocks = [
            ("SBER", "Сбербанк", "#1f77b4"),
            ("GAZP", "Газпром", "#ff7f0e"),
            ("LKOH", "Лукойл", "#2ca02c"),
            ("GMKN", "Норникель", "#d62728"),
            ("ROSN", "Роснефть", "#9467bd"),
            ("NVTK", "НОВАТЭК", "#8c564b"),
            ("TATN", "Татнефть", "#e377c2"),
            ("ALRS", "АЛРОСА", "#7f7f7f"),
        ]
        clicked_stock = None
        for idx, (symbol, name, color) in enumerate(popular_stocks):
            if idx % 2 == 0:
                with popular_col1:
                    if st.button(
                        f"**{symbol}**\n{name}",
                        use_container_width=True,
                        key=f"quick_{symbol}"
                    ):
                        clicked_stock = symbol
            else:
                with popular_col2:
                    if st.button(
                        f"**{symbol}**\n{name}",
                        use_container_width=True,
                        key=f"quick_{symbol}"
                    ):
                        clicked_stock = symbol
        st.markdown("---")
        st.markdown("### 📝 Поиск по тикеру/названию")
        search_query = st.text_input(
            "Введите запрос:",
            value=st.session_state.get('last_search_query', ''),
            placeholder="Например: SBER, Газпром",
            help="Поиск по российским акциям MOEX",
            key="sidebar_search"
        )
        if search_query != st.session_state.get('last_search_query'):
            st.session_state.last_search_query = search_query
        selected_stock_data = None
        if search_query and len(search_query.strip()) >= 2:
            with st.spinner(f"Ищем '{search_query}'..."):
                search_results = moex.search_stocks(search_query)
            if not search_results.empty:
                st.success(f"Найдено: {len(search_results)} акций")
                selected_stock_data = display_search_results(search_results)
            else:
                st.warning("Акции не найдены")
        elif search_query:
            st.info("Введите минимум 2 символа")
        if clicked_stock:
            with st.spinner(f"Загружаем {clicked_stock}..."):
                search_results = moex.search_stocks(clicked_stock)
                if not search_results.empty:
                    selected_stock_data = search_results.iloc[0].to_dict()
        st.markdown("---")
        current_stock = st.session_state.get('selected_stock')
        current_stock_data = st.session_state.get('stock_data')
        if current_stock:
            st.markdown(f"### ✅ Текущая акция:")
            st.markdown(f"**{current_stock}**")
            if current_stock_data:
                st.markdown(f"*{current_stock_data.get('name', '')}*")
            if st.button("❌ Сбросить выбор", use_container_width=True):
                st.session_state.selected_stock = None
                st.session_state.stock_data = None
                st.session_state.last_search_query = ""
                st.rerun()
        else:
            st.info("👈 Выберите акцию для анализа")
        return selected_stock_data

def display_search_results(results_df: pd.DataFrame):
    if results_df.empty:
        return None
    results_df = results_df.head(10)
    selected_option = None
    for idx, row in results_df.iterrows():
        col_left, col_right = st.columns([3, 1])
        with col_left:
            display_text = f"**{row['symbol']}** - {row['name']}"
            if st.button(
                display_text,
                key=f"search_result_{row['symbol']}_{idx}",
                use_container_width=True
            ):
                selected_option = row['symbol']
        with col_right:
            change = row.get('change_percent', 0)
            change_color = "#0a9c47" if change > 0 else "#dc3545" if change < 0 else "gray"
            change_text = f"{change:+.1f}%"
            st.markdown(f"<span style='color: {change_color}'>{change_text}</span>", 
                       unsafe_allow_html=True)
    if selected_option:
        selected_data = results_df[results_df['symbol'] == selected_option].iloc[0]
        return selected_data.to_dict()
    return None

def display_welcome_message():
    st.markdown("## 👋 Добро пожаловать в Обзор рынка!")
    st.info("Выберите акцию для анализа в боковой панели слева.")

def display_stock_details(stock_data: dict):
    st.subheader(f"📈 {stock_data['name']} ({stock_data['symbol']})")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        price_color = "green" if stock_data.get('change', 0) > 0 else "red" if stock_data.get('change', 0) < 0 else "gray"
        price = stock_data.get('price', 0)
        st.markdown(f"<h3 style='color: {price_color}'>{price:,.2f} ₽</h3>", unsafe_allow_html=True)
        st.caption("Текущая цена")
    with col2:
        change_value = stock_data.get('change', 0)
        change_prefix = "+" if change_value > 0 else ""
        change_color = "#0a9c47" if change_value > 0 else "#dc3545" if change_value < 0 else "gray"
        st.markdown(f"<h4 style='color: {change_color}'>{change_prefix}{change_value:+,.2f} ₽</h4>", unsafe_allow_html=True)
        st.caption("Изменение")
    with col3:
        change_percent = stock_data.get('change_percent', 0)
        percent_color = "#0a9c47" if change_percent > 0 else "#dc3545" if change_percent < 0 else "gray"
        st.markdown(f"<h4 style='color: {percent_color}'>{change_percent:+.2f}%</h4>", unsafe_allow_html=True)
        st.caption("Изменение %")
    with col4:
        open_price = stock_data.get('open', 0)
        st.metric(
            label="Цена открытия",
            value=f"{open_price:,.2f} ₽"
        )
    col5, col6, col7 = st.columns(3)
    with col5:
        prev_close = stock_data.get('prev_close', 0)
        st.metric("Предыдущее закрытие", f"{prev_close:,.2f} ₽")
    with col6:
        intraday_change = stock_data.get('intraday_change', 0)
        intraday_percent = stock_data.get('intraday_change_percent', 0)
        st.metric(
            "Изменение от открытия",
            f"{intraday_change:+,.2f} ₽",
            f"{intraday_percent:+.2f}%"
        )
    with col7:
        date_str = stock_data.get('date', 'Н/Д')
        st.metric("Дата данных", date_str)
    st.markdown("---")

def display_price_chart(stock_data: dict):
    st.subheader("📊 График цен")
    period_key = f"chart_period_{stock_data['symbol']}"
    if period_key not in st.session_state:
        st.session_state[period_key] = "30 дней"
    period = st.radio(
        "Период графика:",
        ["7 дней", "30 дней", "90 дней", "180 дней", "1 год"],
        index=["7 дней", "30 дней", "90 дней", "180 дней", "1 год"].index(
            st.session_state[period_key]
        ),
        horizontal=True,
        key=f"period_selector_{stock_data['symbol']}"
    )
    if period != st.session_state[period_key]:
        st.session_state[period_key] = period
    days_map = {
        "7 дней": 7,
        "30 дней": 30,
        "90 дней": 90,
        "180 дней": 180,
        "1 год": 365
    }
    days = days_map[period]
    with st.spinner(f"Загрузка данных за {period}..."):
        history_df = moex.get_historical_prices(stock_data['symbol'], days)
    if not history_df.empty:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=history_df['TRADEDATE'],
            y=history_df['CLOSE'],
            mode='lines',
            name='Цена закрытия',
            line=dict(color='#1f77b4', width=2),
            hovertemplate='Дата: %{x|%d.%m.%Y}<br>Цена: %{y:.2f} ₽<extra></extra>'
        ))
        if len(history_df) >= 20:
            fig.add_trace(go.Scatter(
                x=history_df['TRADEDATE'],
                y=history_df['CLOSE'].rolling(window=20).mean(),
                mode='lines',
                name='MA(20)',
                line=dict(color='orange', width=1, dash='dash'),
                opacity=0.7
            ))
        fig.update_layout(
            title=f"{stock_data['symbol']} - {stock_data['name']} ({period})",
            xaxis_title='Дата',
            yaxis_title='Цена, ₽',
            hovermode='x unified',
            template='plotly_white',
            height=500,
            showlegend=True,
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig, use_container_width=True)
        display_period_statistics(history_df, stock_data)
    else:
        st.error(f"❌ Нет исторических данных для {stock_data['symbol']}")
        st.info(f"""
        **Что можно сделать:**
        - Выбрать меньший период (7 или 30 дней)
        - Нажать "Обновить данные"
        - Проверить интернет-соединение
        """)
    st.markdown("---")

def display_period_statistics(history_df: pd.DataFrame, current_data: dict):
    if history_df.empty:
        return
    start_price = history_df['CLOSE'].iloc[0]
    end_price = history_df['CLOSE'].iloc[-1]
    period_change = end_price - start_price
    period_change_percent = (period_change / start_price * 100) if start_price > 0 else 0
    min_price = history_df['CLOSE'].min()
    max_price = history_df['CLOSE'].max()
    avg_price = history_df['CLOSE'].mean()
    std_price = history_df['CLOSE'].std()
    st.subheader("📈 Статистика за период")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(
            "Начальная цена",
            f"{start_price:,.2f} ₽"
        )
    with col2:
        st.metric(
            "Изменение за период",
            f"{period_change:+,.2f} ₽",
            f"{period_change_percent:+.2f}%"
        )
    with col3:
        st.metric(
            "Минимум",
            f"{min_price:,.2f} ₽"
        )
    with col4:
        st.metric(
            "Максимум",
            f"{max_price:,.2f} ₽"
        )
    col5, col6, col7, col8 = st.columns(4)
    with col5:
        st.metric(
            "Средняя цена",
            f"{avg_price:,.2f} ₽"
        )
    with col6:
        days_count = len(history_df)
        st.metric(
            "Торговых дней",
            days_count
        )
    with col7:
        volatility_percent = (std_price / avg_price * 100) if avg_price > 0 else 0
        st.metric(
            "Волатильность",
            f"{volatility_percent:.1f}%"
        )
    with col8:
        current_change = current_data.get('change_percent', 0)
        change_color = "normal" if current_change == 0 else "inverse"
        st.metric(
            "Изменение сегодня",
            f"{current_data.get('change', 0):+,.2f} ₽",
            f"{current_change:+.2f}%",
            delta_color=change_color
        )

def display_footer():
    st.caption("")