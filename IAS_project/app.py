import streamlit as st

st.set_page_config(
    page_title="ФинСтудия",
    page_icon="📈",
    layout="wide"
)

from modules.market_overview import display_market_overview
from modules.strategies import display_strategies
from modules.backtest import display_backtest
from modules.portfolio import display_portfolio

def main():
    
    if 'current_dashboard' not in st.session_state:
        st.session_state.current_dashboard = "overview"
    
    st.markdown("""
    <style>
    .nav-container {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 15px 20px;
        border-radius: 10px;
        margin-bottom: 25px;
    }
    .stButton > button {
        width: 100%;
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    }
    </style>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="nav-container">', unsafe_allow_html=True)
    
    nav_col1, nav_col2, nav_col3, nav_col4 = st.columns(4)
    
    with nav_col1:
        if st.button("📈 Обзор рынка", 
                    type="primary" if st.session_state.current_dashboard == "overview" else "secondary",
                    use_container_width=True,
                    key="nav_overview"):
            st.session_state.current_dashboard = "overview"
            st.rerun()
    
    with nav_col2:
        if st.button("💼 Портфель", 
                    type="primary" if st.session_state.current_dashboard == "portfolio" else "secondary",
                    use_container_width=True,
                    key="nav_portfolio"):
            st.session_state.current_dashboard = "portfolio"
            st.rerun()
    
    with nav_col3:
        if st.button("🎯 Стратегии", 
                    type="primary" if st.session_state.current_dashboard == "strategies" else "secondary",
                    use_container_width=True,
                    key="nav_strategies"):
            st.session_state.current_dashboard = "strategies"
            st.rerun()
    
    with nav_col4:
        if st.button("🧪 Бэк-тест", 
                    type="primary" if st.session_state.current_dashboard == "backtest" else "secondary",
                    use_container_width=True,
                    key="nav_backtest"):
            st.session_state.current_dashboard = "backtest"
            st.rerun()
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    if st.session_state.current_dashboard == "overview":
        display_market_overview()
    
    elif st.session_state.current_dashboard == "portfolio":
        display_portfolio()
    
    elif st.session_state.current_dashboard == "strategies":
        display_strategies()
    
    elif st.session_state.current_dashboard == "backtest":
        display_backtest()
    
    st.markdown("---")
    st.caption("Авторы: Отрошко Павел Витальевич, Сычев Даниил Вадимович, Баландин Денис Вячеславович, Волошин Никита Олегович")

if __name__ == "__main__":
    main()