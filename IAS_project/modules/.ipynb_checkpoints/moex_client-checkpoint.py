import asyncio
import aiohttp
import aiomoex
import pandas as pd
from datetime import datetime, timedelta
import logging
import nest_asyncio

nest_asyncio.apply()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AsyncMOEXClient:
    def __init__(self):
        self.session = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()
    
    async def get_all_stocks_list(self) -> pd.DataFrame:
        try:
            securities = await aiomoex.get_board_securities(
                self.session,
                board='TQBR'
            )
            df = pd.DataFrame(securities)
            if not df.empty:
                columns_to_keep = ['SECID', 'SHORTNAME', 'SECNAME', 'LOTSIZE']
                available_columns = [col for col in columns_to_keep if col in df.columns]
                df = df[available_columns]
                if 'SECTYPE' in df.columns:
                    df = df[df['SECTYPE'] == '1']
            return df if not df.empty else pd.DataFrame()
        except Exception as e:
            logger.error(f"Ошибка при получении списка акций: {e}")
            return pd.DataFrame()
    
    async def search_stocks(self, query: str) -> pd.DataFrame:
        try:
            all_stocks = await self.get_all_stocks_list()
            if all_stocks.empty:
                return pd.DataFrame()
            query_lower = query.lower().strip()
            if len(query_lower) < 2:
                return pd.DataFrame()
            mask = (
                all_stocks['SECID'].str.lower().str.contains(query_lower) |
                all_stocks['SHORTNAME'].str.lower().str.contains(query_lower)
            )
            results = all_stocks[mask].head(30)
            if not results.empty:
                symbols = results['SECID'].tolist()
                price_tasks = [self._get_stock_with_change(symbol) for symbol in symbols[:20]]
                price_results = await asyncio.gather(*price_tasks, return_exceptions=True)
                data_with_prices = []
                for result in price_results:
                    if isinstance(result, Exception):
                        continue
                    if result:
                        data_with_prices.append(result)
                return pd.DataFrame(data_with_prices) if data_with_prices else pd.DataFrame()
            return pd.DataFrame()
        except Exception as e:
            logger.error(f"Ошибка при поиске акций: {e}")
            return pd.DataFrame()
    
    async def _get_stock_with_change(self, symbol: str):
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)
            history = await aiomoex.get_board_history(
                self.session,
                symbol,
                start=start_date.strftime('%Y-%m-%d'),
                end=end_date.strftime('%Y-%m-%d'),
                columns=('TRADEDATE', 'CLOSE', 'OPEN'),
                board='TQBR'
            )
            if not history or len(history) < 2:
                return None
            df = pd.DataFrame(history)
            df['TRADEDATE'] = pd.to_datetime(df['TRADEDATE'])
            df = df.sort_values('TRADEDATE', ascending=True)
            last_day = df.iloc[-1]
            prev_day = df.iloc[-2] if len(df) >= 2 else None
            current_price = last_day['CLOSE']
            today_open = last_day['OPEN']
            prev_close = prev_day['CLOSE'] if prev_day is not None else today_open
            change_from_prev = current_price - prev_close
            change_percent_from_prev = (change_from_prev / prev_close * 100) if prev_close > 0 else 0
            change_from_open = current_price - today_open
            change_percent_from_open = (change_from_open / today_open * 100) if today_open > 0 else 0
            name = await self._get_stock_name(symbol)
            return {
                'symbol': symbol,
                'name': name,
                'price': round(current_price, 2),
                'open': round(today_open, 2),
                'prev_close': round(prev_close, 2),
                'change': round(change_from_prev, 2),
                'change_percent': round(change_percent_from_prev, 2),
                'intraday_change': round(change_from_open, 2),
                'intraday_change_percent': round(change_percent_from_open, 2),
                'date': last_day['TRADEDATE'].strftime('%Y-%m-%d'),
                'time': datetime.now().strftime('%H:%M:%S')
            }
        except Exception as e:
            logger.error(f"Ошибка для {symbol}: {e}")
            return None
    
    async def _get_stock_name(self, symbol: str) -> str:
        try:
            securities = await aiomoex.get_board_securities(self.session)
            for security in securities:
                if security.get('SECID') == symbol:
                    return security.get('SHORTNAME', symbol)
            return symbol
        except:
            return symbol
    
    async def get_historical_prices(self, symbol: str, days: int = 30) -> pd.DataFrame:
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            history = await aiomoex.get_board_history(
                self.session,
                symbol,
                start=start_date.strftime('%Y-%m-%d'),
                end=end_date.strftime('%Y-%m-%d'),
                columns=('TRADEDATE', 'CLOSE'),
                board='TQBR'
            )
            if not history:
                return pd.DataFrame()
            df = pd.DataFrame(history)
            df['TRADEDATE'] = pd.to_datetime(df['TRADEDATE'])
            df = df.sort_values('TRADEDATE')
            return df
        except Exception as e:
            logger.error(f"Ошибка получения истории для {symbol}: {e}")
            return pd.DataFrame()

class MOEXClient:
    def __init__(self):
        self.async_client = AsyncMOEXClient()
    
    def search_stocks(self, query: str) -> pd.DataFrame:
        async def _fetch():
            async with self.async_client as client:
                return await client.search_stocks(query)
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(_fetch())
            loop.close()
            return result
        except Exception as e:
            logger.error(f"Ошибка при поиске: {e}")
            return pd.DataFrame()
    
    def get_historical_prices(self, symbol: str, days: int = 30) -> pd.DataFrame:
        async def _fetch():
            async with self.async_client as client:
                return await client.get_historical_prices(symbol, days)
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(_fetch())
            loop.close()
            return result
        except Exception as e:
            logger.error(f"Ошибка: {e}")
            return pd.DataFrame()

moex = MOEXClient()