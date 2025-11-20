"""
Клиенты для работы с биржами Hyperliquid и Aster
"""
import requests
import websocket
import json
import threading
import time
from typing import Dict, Callable, Optional
from datetime import datetime


class HyperliquidClient:
    """Клиент для работы с биржей Hyperliquid"""
    
    BASE_URL = "https://api.hyperliquid.xyz"
    WS_URL = "wss://api.hyperliquid.xyz/ws"
    
    def __init__(self):
        self.ws = None
        self.ws_thread = None
        self.price_callbacks: Dict[str, Callable] = {}
        self.running = False
        self._volume_cache: Dict[str, float] = {}
        self._volume_cache_time: Dict[str, datetime] = {}
    
    def get_all_markets(self) -> list:
        """Получает список всех доступных рынков"""
        try:
            response = requests.post(
                f"{self.BASE_URL}/info",
                json={"type": "allMids"},
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                # Hyperliquid возвращает словарь {symbol: price, ...}
                if isinstance(data, dict):
                    # Если есть вложенный 'data', берем его
                    if 'data' in data and isinstance(data['data'], dict):
                        return list(data['data'].keys())
                    # Иначе берем ключи самого словаря (это символы монет)
                    else:
                        return list(data.keys())
                elif isinstance(data, list):
                    return data
        except Exception as e:
            print(f"Error getting Hyperliquid markets: {e}")
        return []
    
    def get_all_prices(self) -> Dict[str, float]:
        """Получает все цены одним запросом (оптимизация для Hyperliquid)"""
        try:
            response = requests.post(
                f"{self.BASE_URL}/info",
                json={"type": "allMids"},
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                prices = {}
                if isinstance(data, dict):
                    # Hyperliquid возвращает словарь {symbol: price, ...}
                    if 'data' in data and isinstance(data['data'], dict):
                        prices = {k: float(v) for k, v in data['data'].items()}
                    else:
                        prices = {k: float(v) for k, v in data.items() if isinstance(v, (int, float, str))}
                return prices
        except Exception as e:
            print(f"Error getting Hyperliquid prices: {e}")
        return {}
    
    def get_ticker_price(self, symbol: str) -> Optional[float]:
        """Получает текущую цену тикера через REST API (deprecated - используйте get_all_prices)"""
        prices = self.get_all_prices()
        return prices.get(symbol)
    
    def get_24h_volume(self, symbol: str) -> Optional[float]:
        """Получает объем торгов за 24 часа"""
        # Проверяем кэш (обновляем раз в минуту)
        now = datetime.now()
        if (symbol in self._volume_cache and 
            symbol in self._volume_cache_time and
            (now - self._volume_cache_time[symbol]).total_seconds() < 60):
            return self._volume_cache[symbol]
        
        try:
            # Пробуем получить через metaAndAssetCtxs
            response = requests.post(
                f"{self.BASE_URL}/info",
                json={"type": "metaAndAssetCtxs"},
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                # Парсим структуру ответа Hyperliquid
                if isinstance(data, dict) and 'data' in data:
                    meta = data['data']
                    if isinstance(meta, list) and len(meta) > 0:
                        # Ищем наш символ в метаданных
                        for item in meta:
                            if isinstance(item, dict) and 'universe' in item:
                                universe = item['universe']
                                for asset in universe:
                                    if asset.get('name') == symbol:
                                        # Пробуем получить объем из контекста
                                        pass
                
                # Альтернативный способ - через 24h stats
                response2 = requests.post(
                    f"{self.BASE_URL}/info",
                    json={"type": "24hVolume"},
                    timeout=10
                )
                if response2.status_code == 200:
                    vol_data = response2.json()
                    if isinstance(vol_data, dict) and 'data' in vol_data:
                        volumes = vol_data['data']
                        if symbol in volumes:
                            volume = float(volumes[symbol])
                            self._volume_cache[symbol] = volume
                            self._volume_cache_time[symbol] = now
                            return volume
        except Exception as e:
            print(f"Error getting Hyperliquid volume: {e}")
        return None
    
    def start_websocket(self, symbols: list, on_price_update: Callable):
        """Запускает WebSocket для получения цен в реальном времени"""
        self.running = True
        self.price_callbacks = {symbol: on_price_update for symbol in symbols}
        
        def on_message(ws, message):
            try:
                data = json.loads(message)
                # Обрабатываем сообщения от Hyperliquid
                # Структура может отличаться, нужно адаптировать
                if 'data' in data:
                    for symbol, price in data['data'].items():
                        if symbol in self.price_callbacks:
                            self.price_callbacks[symbol](symbol, float(price))
            except Exception as e:
                print(f"Error processing Hyperliquid WS message: {e}")
        
        def on_error(ws, error):
            print(f"Hyperliquid WebSocket error: {error}")
        
        def on_close(ws, close_status_code, close_msg):
            print("Hyperliquid WebSocket closed")
            if self.running:
                time.sleep(5)
                self.start_websocket(symbols, on_price_update)
        
        def on_open(ws):
            # Подписываемся на обновления цен
            subscribe_msg = {
                "method": "subscribe",
                "subscription": {"type": "allMids"}
            }
            ws.send(json.dumps(subscribe_msg))
        
        self.ws = websocket.WebSocketApp(
            self.WS_URL,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open
        )
        
        self.ws_thread = threading.Thread(target=self.ws.run_forever)
        self.ws_thread.daemon = True
        self.ws_thread.start()
    
    def stop(self):
        """Останавливает WebSocket"""
        self.running = False
        if self.ws:
            self.ws.close()


class AsterClient:
    """Клиент для работы с биржей Aster"""
    
    # Aster API V3 endpoints (на основе документации)
    BASE_URL = "https://api.aster.xyz"  # Базовый URL, может потребоваться уточнение
    WS_URL = "wss://api.aster.xyz/ws"  # WebSocket URL
    
    def __init__(self, api_key: str = "", api_secret: str = ""):
        self.api_key = api_key
        self.api_secret = api_secret
        self.ws = None
        self.ws_thread = None
        self.price_callbacks: Dict[str, Callable] = {}
        self.running = False
        self._volume_cache: Dict[str, float] = {}
        self._volume_cache_time: Dict[str, datetime] = {}
    
    def _get_headers(self) -> Dict[str, str]:
        """Возвращает заголовки для запросов с API ключом"""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if self.api_key:
            headers["X-API-Key"] = self.api_key
            # Или может быть другой формат, например:
            # headers["Authorization"] = f"Bearer {self.api_key}"
            # headers["api-key"] = self.api_key
        return headers
    
    def get_all_markets(self) -> list:
        """Получает список всех доступных рынков"""
        try:
            # Пробуем разные варианты endpoints
            endpoints = [
                f"{self.BASE_URL}/v3/markets",
                f"{self.BASE_URL}/api/v3/markets",
                f"{self.BASE_URL}/markets"
            ]
            for endpoint in endpoints:
                try:
                    headers = self._get_headers()
                    response = requests.get(endpoint, headers=headers, timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        if isinstance(data, list):
                            return [market.get('symbol', market.get('name', '')) for market in data if market]
                        elif isinstance(data, dict):
                            if 'data' in data:
                                markets = data['data']
                                if isinstance(markets, list):
                                    return [m.get('symbol', m.get('name', '')) for m in markets if m]
                            elif 'markets' in data:
                                markets = data['markets']
                                if isinstance(markets, list):
                                    return [m.get('symbol', m.get('name', '')) for m in markets if m]
                except:
                    continue
        except Exception as e:
            print(f"Error getting Aster markets: {e}")
        return []
    
    def get_ticker_price(self, symbol: str) -> Optional[float]:
        """Получает текущую цену тикера через REST API"""
        try:
            # Пробуем разные варианты endpoints
            endpoints = [
                f"{self.BASE_URL}/v3/ticker/{symbol}",
                f"{self.BASE_URL}/api/v3/ticker/{symbol}",
                f"{self.BASE_URL}/ticker/{symbol}",
                f"{self.BASE_URL}/v3/markets/{symbol}/ticker",
            ]
            for endpoint in endpoints:
                try:
                    headers = self._get_headers()
                    response = requests.get(endpoint, headers=headers, timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        # Пробуем разные поля
                        for price_field in ['price', 'lastPrice', 'last', 'close', 'markPrice']:
                            if price_field in data:
                                return float(data[price_field])
                        # Если есть вложенная структура
                        if 'data' in data:
                            for price_field in ['price', 'lastPrice', 'last', 'close', 'markPrice']:
                                if price_field in data['data']:
                                    return float(data['data'][price_field])
                except:
                    continue
        except Exception as e:
            print(f"Error getting Aster price for {symbol}: {e}")
        return None
    
    def get_24h_volume(self, symbol: str) -> Optional[float]:
        """Получает объем торгов за 24 часа"""
        # Проверяем кэш
        now = datetime.now()
        if (symbol in self._volume_cache and 
            symbol in self._volume_cache_time and
            (now - self._volume_cache_time[symbol]).total_seconds() < 60):
            return self._volume_cache[symbol]
        
        try:
            endpoints = [
                f"{self.BASE_URL}/v3/ticker/{symbol}",
                f"{self.BASE_URL}/api/v3/ticker/{symbol}",
                f"{self.BASE_URL}/ticker/{symbol}",
            ]
            for endpoint in endpoints:
                try:
                    headers = self._get_headers()
                    response = requests.get(endpoint, headers=headers, timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        # Пробуем разные поля для объема
                        for vol_field in ['volume24h', 'volume', 'volume24', 'quoteVolume', 'quoteVolume24h']:
                            if vol_field in data:
                                volume = float(data[vol_field])
                                self._volume_cache[symbol] = volume
                                self._volume_cache_time[symbol] = now
                                return volume
                        if 'data' in data:
                            for vol_field in ['volume24h', 'volume', 'volume24', 'quoteVolume', 'quoteVolume24h']:
                                if vol_field in data['data']:
                                    volume = float(data['data'][vol_field])
                                    self._volume_cache[symbol] = volume
                                    self._volume_cache_time[symbol] = now
                                    return volume
                except:
                    continue
        except Exception as e:
            print(f"Error getting Aster volume: {e}")
        return None
    
    def start_websocket(self, symbols: list, on_price_update: Callable):
        """Запускает WebSocket для получения цен в реальном времени"""
        self.running = True
        self.price_callbacks = {symbol: on_price_update for symbol in symbols}
        
        def on_message(ws, message):
            try:
                data = json.loads(message)
                # Обрабатываем сообщения от Aster
                if 'symbol' in data and 'price' in data:
                    symbol = data['symbol']
                    if symbol in self.price_callbacks:
                        self.price_callbacks[symbol](symbol, float(data['price']))
            except Exception as e:
                print(f"Error processing Aster WS message: {e}")
        
        def on_error(ws, error):
            print(f"Aster WebSocket error: {error}")
        
        def on_close(ws, close_status_code, close_msg):
            print("Aster WebSocket closed")
            if self.running:
                time.sleep(5)
                self.start_websocket(symbols, on_price_update)
        
        def on_open(ws):
            # Подписываемся на обновления цен
            subscribe_msg = {
                "method": "subscribe",
                "symbols": symbols
            }
            ws.send(json.dumps(subscribe_msg))
        
        self.ws = websocket.WebSocketApp(
            self.WS_URL,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open
        )
        
        self.ws_thread = threading.Thread(target=self.ws.run_forever)
        self.ws_thread.daemon = True
        self.ws_thread.start()
    
    def stop(self):
        """Останавливает WebSocket"""
        self.running = False
        if self.ws:
            self.ws.close()

