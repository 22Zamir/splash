"""
Модуль для отслеживания цен монет за 20-минутное окно
"""
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import deque
import threading


class PricePoint:
    """Точка данных о цене"""
    def __init__(self, price: float, timestamp: datetime):
        self.price = price
        self.timestamp = timestamp


class PriceTracker:
    """Отслеживает цены монет за заданное временное окно"""
    
    def __init__(self, window_minutes: int = 20):
        self.window_minutes = window_minutes
        self.price_history: Dict[str, deque] = {}  # symbol -> deque of PricePoint
        self.lock = threading.Lock()
    
    def update_price(self, symbol: str, price: float, timestamp: Optional[datetime] = None):
        """Обновляет цену для символа"""
        if timestamp is None:
            timestamp = datetime.now()
        
        with self.lock:
            if symbol not in self.price_history:
                self.price_history[symbol] = deque()
            
            # Добавляем новую точку
            self.price_history[symbol].append(PricePoint(price, timestamp))
            
            # Удаляем старые точки (старше окна мониторинга)
            cutoff_time = timestamp - timedelta(minutes=self.window_minutes)
            while (self.price_history[symbol] and 
                   self.price_history[symbol][0].timestamp < cutoff_time):
                self.price_history[symbol].popleft()
    
    def get_price_change(self, symbol: str) -> Optional[Dict]:
        """
        Возвращает изменение цены за окно мониторинга
        Returns: {
            'change_percent': float,
            'old_price': float,
            'new_price': float,
            'min_price': float,
            'max_price': float,
            'time_elapsed_minutes': float
        } or None
        """
        with self.lock:
            if symbol not in self.price_history or len(self.price_history[symbol]) < 2:
                return None
            
            history = self.price_history[symbol]
            oldest = history[0]
            newest = history[-1]
            
            prices = [point.price for point in history]
            min_price = min(prices)
            max_price = max(prices)
            
            time_elapsed = (newest.timestamp - oldest.timestamp).total_seconds() / 60
            
            if oldest.price == 0:
                return None
            
            change_percent = ((newest.price - oldest.price) / oldest.price) * 100
            
            return {
                'change_percent': change_percent,
                'old_price': oldest.price,
                'new_price': newest.price,
                'min_price': min_price,
                'max_price': max_price,
                'time_elapsed_minutes': time_elapsed,
                'last_update': newest.timestamp
            }
    
    def check_splash(self, symbol: str, threshold: float = 10.0) -> Optional[Dict]:
        """
        Проверяет, произошел ли сплеш (изменение >= threshold%)
        Returns: данные о сплеше или None
        """
        change_data = self.get_price_change(symbol)
        if change_data is None:
            return None
        
        if abs(change_data['change_percent']) >= threshold:
            return change_data
        
        return None
    
    def get_all_symbols(self) -> List[str]:
        """Возвращает список всех отслеживаемых символов"""
        with self.lock:
            return list(self.price_history.keys())

