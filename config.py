"""
Конфигурационный файл для Telegram-бота мониторинга сплешей
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Telegram настройки
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Настройки мониторинга
SPLASH_THRESHOLD = 10.0  # Процент изменения для уведомления (10%)
MONITORING_WINDOW_MINUTES = 20  # Окно мониторинга в минутах
UPDATE_INTERVAL_SECONDS = 60  # Интервал обновления цен в секундах

# Биржи Hyperliquid и Aster настройки
HYPERLIQUID_BASE_URL = "https://api.hyperliquid.xyz"
HYPERLIQUID_WS_URL = "wss://api.hyperliquid.xyz/ws"

ASTER_BASE_URL = "https://api.aster.xyz"  # Нужно уточнить реальный URL
ASTER_WS_URL = "wss://api.aster.xyz/ws"  # Нужно уточнить реальный URL

# API ключи для бирж
ASTER_API_KEY = os.getenv("ASTER_API_KEY", "")
ASTER_API_SECRET = os.getenv("ASTER_API_SECRET", "")  # Опционально, не требуется
HYPERLIQUID_API_KEY = os.getenv("HYPERLIQUID_API_KEY", "")  # Не требуется для публичных данных

# Выбор биржи для мониторинга
EXCHANGE = "hyperliquid"  # "hyperliquid" или "aster"

# Черный список монет (исключаются из мониторинга)
BLACKLISTED_COINS = {
    'LDO', 'ORDI', 'PENDLE', 'C98', 'COMP', 'ALGO',
    'MATIC', 'OGN', 'FET', 'QQQ', 'STX', 'GMT', 'MKR',
    'UNIBOT', 'RLB', 'HPOS', 'SNX', 'FTM', 'RNDR'
}

# Список монет для мониторинга (будет заполняться динамически из биржи)
# Можно также указать конкретные монеты, если нужно мониторить только их
SYMBOLS_TO_MONITOR = []  # Пустой список = мониторить все монеты с биржи (кроме черного списка)

# Для Hyperliquid символы обычно без USDT суффикса

