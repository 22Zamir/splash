"""
Основной файл Telegram-бота для мониторинга сплешей цен
"""
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List
from telegram import Bot
from telegram.error import TelegramError

import config
from price_tracker import PriceTracker
from exchange_client import HyperliquidClient, AsterClient
from logger import Logger


class SplashMonitorBot:
    """Telegram-бот для мониторинга сплешей цен"""
    
    def __init__(self):
        self.bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
        self.chat_id = config.TELEGRAM_CHAT_ID
        self.tracker = PriceTracker(window_minutes=config.MONITORING_WINDOW_MINUTES)
        
        # Выбираем клиент биржи
        if config.EXCHANGE.lower() == "hyperliquid":
            self.exchange_client = HyperliquidClient()
        elif config.EXCHANGE.lower() == "aster":
            # Передаем API ключи, если они указаны
            self.exchange_client = AsterClient(
                api_key=config.ASTER_API_KEY,
                api_secret=config.ASTER_API_SECRET
            )
            if config.ASTER_API_KEY:
                Logger.info(f"Aster API Key: используется (первые 8 символов: {config.ASTER_API_KEY[:8]}...)")
            else:
                Logger.warning("Aster API Key: не указан")
        else:
            raise ValueError(f"Unknown exchange: {config.EXCHANGE}")
        
        self.notified_splashes: Dict[str, datetime] = {}  # Для предотвращения дубликатов
        self.running = False
        self.stats = {
            'prices_checked': 0,
            'splashes_detected': 0,
            'notifications_sent': 0,
            'errors': 0,
            'start_time': datetime.now()
        }
    
    def format_splash_message(self, symbol: str, splash_data: Dict, exchange: str) -> str:
        """Форматирует красивое сообщение о сплеше"""
        change = splash_data['change_percent']
        change_sign = "📈" if change >= 0 else "📉"
        change_emoji = "🚀" if abs(change) >= 15 else "⚡" if abs(change) >= 12 else "💥"
        
        # Получаем дополнительные данные
        current_price = splash_data['new_price']
        min_price = splash_data['min_price']
        max_price = splash_data['max_price']
        time_elapsed = splash_data['time_elapsed_minutes']
        
        # Получаем объем за 24ч
        volume_24h = self.exchange_client.get_24h_volume(symbol)
        if volume_24h:
            if volume_24h >= 1000000:
                volume_str = f"${volume_24h/1000000:.2f}M"
            elif volume_24h >= 1000:
                volume_str = f"${volume_24h/1000:.2f}k"
            else:
                volume_str = f"${volume_24h:.2f}"
        else:
            volume_str = "N/A"
        
        # Текущее время в UTC+3
        now_utc3 = datetime.now() + timedelta(hours=3)
        time_str = now_utc3.strftime("%H:%M:%S UTC+3")
        date_str = now_utc3.strftime("%d.%m.%Y")
        
        # Форматируем цену в зависимости от размера
        def format_price(price):
            if price >= 1000:
                return f"${price:,.2f}"
            elif price >= 1:
                return f"${price:.4f}"
            elif price >= 0.01:
                return f"${price:.5f}"
            else:
                return f"${price:.8f}"
        
        # Красивое сообщение
        message = f"{change_emoji} <b>${symbol}</b> {change_sign}\n\n"
        message += f"<b>Изменение:</b> <code>{change_sign} {abs(change):.2f}%</code>\n\n"
        message += f"📊 <b>Цены:</b>\n"
        message += f"   • MAX: <code>{format_price(max_price)}</code>\n"
        message += f"   • MIN: <code>{format_price(min_price)}</code>\n"
        message += f"   • Текущая: <code>{format_price(current_price)}</code>\n\n"
        message += f"⏱️ <b>Окно:</b> {time_elapsed:.1f} мин\n"
        message += f"🌊 <b>Объем 24ч:</b> {volume_str}\n\n"
        message += f"🕓 <i>{date_str} {time_str}</i>"
        
        return message
    
    async def send_notification(self, message: str, symbol: str = ""):
        """Отправляет уведомление в Telegram"""
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode='HTML'
            )
            self.stats['notifications_sent'] += 1
            Logger.splash(f"Уведомление отправлено: ${symbol}")
        except TelegramError as e:
            self.stats['errors'] += 1
            Logger.error(f"Ошибка отправки в Telegram: {e}")
    
    async def send_startup_message(self):
        """Отправляет сообщение о запуске бота"""
        try:
            from datetime import datetime
            now_utc3 = datetime.now() + timedelta(hours=3)
            time_str = now_utc3.strftime("%H:%M:%S UTC+3")
            date_str = now_utc3.strftime("%d.%m.%Y")
            
            message = "🤖 <b>Бот запущен и начал мониторинг!</b>\n\n"
            message += f"📊 <b>Биржа:</b> <code>{config.EXCHANGE.upper()}</code>\n"
            message += f"📈 <b>Монет для мониторинга:</b> <code>{len(config.SYMBOLS_TO_MONITOR)}</code>\n"
            message += f"🚫 <b>Исключено (черный список):</b> <code>{len(config.BLACKLISTED_COINS)}</code> монет\n"
            message += f"🎯 <b>Порог сплеша:</b> <code>±{config.SPLASH_THRESHOLD}%</code>\n"
            message += f"⏱️ <b>Окно мониторинга:</b> <code>{config.MONITORING_WINDOW_MINUTES}</code> минут\n"
            message += f"🔄 <b>Интервал обновления:</b> <code>{config.UPDATE_INTERVAL_SECONDS}</code> сек\n\n"
            
            if len(config.SYMBOLS_TO_MONITOR) <= 15:
                message += f"📋 <b>Монеты:</b> <code>{', '.join(config.SYMBOLS_TO_MONITOR)}</code>"
            else:
                message += f"📋 <b>Монеты (примеры):</b> <code>{', '.join(config.SYMBOLS_TO_MONITOR[:15])}</code>"
                message += f"\n<i>и еще {len(config.SYMBOLS_TO_MONITOR) - 15} монет</i>"
            
            message += f"\n\n🕓 <i>{date_str} {time_str}</i>\n"
            message += "\n✅ <b>Бот будет уведомлять о сплешах цен!</b>"
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode='HTML'
            )
            Logger.success("Стартовое сообщение отправлено в Telegram")
        except TelegramError as e:
            Logger.warning(f"Не удалось отправить стартовое сообщение: {e}")
        except Exception as e:
            Logger.warning(f"Ошибка при отправке стартового сообщения: {e}")
    
    def on_price_update(self, symbol: str, price: float):
        """Обработчик обновления цены"""
        self.stats['prices_checked'] += 1
        
        # Обновляем трекер
        self.tracker.update_price(symbol, price)
        
        # Проверяем на сплеш
        splash_data = self.tracker.check_splash(
            symbol, 
            threshold=config.SPLASH_THRESHOLD
        )
        
        if splash_data:
            self.stats['splashes_detected'] += 1
            # Проверяем, не отправляли ли мы уже уведомление недавно (защита от спама)
            now = datetime.now()
            last_notification = self.notified_splashes.get(symbol)
            
            if last_notification is None or (now - last_notification).total_seconds() > 300:  # 5 минут
                # Форматируем и отправляем сообщение
                message = self.format_splash_message(symbol, splash_data, config.EXCHANGE)
                
                # Отправляем асинхронно через event loop
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        asyncio.create_task(self.send_notification(message, symbol))
                    else:
                        loop.run_until_complete(self.send_notification(message, symbol))
                except RuntimeError:
                    # Если нет event loop, создаем новый
                    asyncio.run(self.send_notification(message, symbol))
                
                # Записываем время уведомления
                self.notified_splashes[symbol] = now
    
    def start_polling_mode(self):
        """Режим опроса через REST API с оптимизацией"""
        self.running = True
        Logger.info(f"Запуск polling режима для {config.EXCHANGE.upper()}")
        
        async def polling_loop():
            # Отправляем стартовое сообщение
            await self.send_startup_message()
            
            # Используем батчинг для Hyperliquid
            is_hyperliquid = isinstance(self.exchange_client, HyperliquidClient)
            
            while self.running:
                try:
                    if is_hyperliquid:
                        # Получаем все цены одним запросом (оптимизация!)
                        all_prices = self.exchange_client.get_all_prices()
                        if all_prices:
                            # Обновляем цены для всех отслеживаемых монет
                            updated_count = 0
                            for symbol in config.SYMBOLS_TO_MONITOR:
                                if symbol in all_prices:
                                    price = all_prices[symbol]
                                    self.on_price_update(symbol, price)
                                    updated_count += 1
                            if updated_count > 0:
                                Logger.debug(f"Обновлено цен: {updated_count}/{len(config.SYMBOLS_TO_MONITOR)}")
                        else:
                            Logger.warning("Не удалось получить цены с биржи")
                    else:
                        # Для других бирж делаем запросы последовательно
                        for symbol in config.SYMBOLS_TO_MONITOR:
                            try:
                                price = self.exchange_client.get_ticker_price(symbol)
                                if price:
                                    self.on_price_update(symbol, price)
                            except Exception as e:
                                self.stats['errors'] += 1
                                Logger.debug(f"Ошибка получения цены для {symbol}: {e}")
                            await asyncio.sleep(0.1)  # Небольшая задержка
                    
                    # Периодически выводим статистику
                    if self.stats['prices_checked'] % 100 == 0 and self.stats['prices_checked'] > 0:
                        self._print_stats()
                    
                except Exception as e:
                    self.stats['errors'] += 1
                    Logger.error(f"Ошибка в polling цикле: {e}")
                
                # Ждем до следующего обновления
                await asyncio.sleep(config.UPDATE_INTERVAL_SECONDS)
        
        try:
            asyncio.run(polling_loop())
        except KeyboardInterrupt:
            Logger.info("Остановка бота...")
            self.stop()
    
    def _print_stats(self):
        """Выводит статистику работы"""
        uptime = (datetime.now() - self.stats['start_time']).total_seconds() / 60
        Logger.info(f"Статистика: проверено {self.stats['prices_checked']} цен, "
                   f"сплешей: {self.stats['splashes_detected']}, "
                   f"уведомлений: {self.stats['notifications_sent']}, "
                   f"ошибок: {self.stats['errors']}, "
                   f"время работы: {uptime:.1f} мин")
    
    def start_websocket_mode(self):
        """Режим WebSocket для получения цен в реальном времени"""
        Logger.info(f"Запуск WebSocket режима для {config.EXCHANGE.upper()}...")
        self.running = True
        
        # Запускаем WebSocket в отдельном потоке
        self.exchange_client.start_websocket(
            symbols=config.SYMBOLS_TO_MONITOR,
            on_price_update=self.on_price_update
        )
        
        # Также запускаем периодический опрос для дополнительных данных (fallback)
        async def periodic_update():
            # Отправляем стартовое сообщение
            await self.send_startup_message()
            
            # Даем WebSocket время на подключение
            await asyncio.sleep(5)
            
            while self.running:
                # Периодически проверяем цены через REST API как fallback
                for symbol in config.SYMBOLS_TO_MONITOR:
                    try:
                        price = self.exchange_client.get_ticker_price(symbol)
                        if price:
                            self.on_price_update(symbol, price)
                    except Exception as e:
                        self.stats['errors'] += 1
                        Logger.debug(f"Ошибка в periodic update для {symbol}: {e}")
                    await asyncio.sleep(1)
                
                await asyncio.sleep(config.UPDATE_INTERVAL_SECONDS)
        
        # Запускаем event loop
        try:
            asyncio.run(periodic_update())
        except KeyboardInterrupt:
            Logger.info("Остановка бота...")
            self.stop()
    
    def stop(self):
        """Останавливает бота"""
        self.running = False
        self.exchange_client.stop()
        # Выводим финальную статистику
        uptime = (datetime.now() - self.stats['start_time']).total_seconds() / 60
        Logger.info("=" * 50)
        Logger.info("ФИНАЛЬНАЯ СТАТИСТИКА:")
        Logger.info(f"  Время работы: {uptime:.1f} минут")
        Logger.info(f"  Проверено цен: {self.stats['prices_checked']}")
        Logger.info(f"  Обнаружено сплешей: {self.stats['splashes_detected']}")
        Logger.info(f"  Отправлено уведомлений: {self.stats['notifications_sent']}")
        Logger.info(f"  Ошибок: {self.stats['errors']}")
        Logger.success("Бот остановлен")


def main():
    """Главная функция"""
    bot = SplashMonitorBot()
    
    # Проверяем настройки
    if not config.TELEGRAM_BOT_TOKEN:
        Logger.error("TELEGRAM_BOT_TOKEN не установлен в .env файле")
        Logger.warning("Создайте .env файл с токеном Telegram бота")
        return
    
    if not config.TELEGRAM_CHAT_ID:
        Logger.error("TELEGRAM_CHAT_ID не установлен в .env файле")
        Logger.warning("Создайте .env файл с ID Telegram чата")
        return
    
    # Получаем список всех монет с биржи, если список пустой
    if not config.SYMBOLS_TO_MONITOR:
        Logger.info(f"Получение списка всех монет с биржи {config.EXCHANGE.upper()}...")
        try:
            all_markets = bot.exchange_client.get_all_markets()
            if all_markets:
                # Фильтруем монеты: исключаем черный список
                filtered_markets = [
                    symbol for symbol in all_markets 
                    if symbol.upper() not in config.BLACKLISTED_COINS
                ]
                # Обновляем список монет для мониторинга
                config.SYMBOLS_TO_MONITOR = filtered_markets
                Logger.success(f"Получено {len(all_markets)} монет, после фильтрации: {len(filtered_markets)}")
                Logger.info(f"Исключено из мониторинга: {len(all_markets) - len(filtered_markets)} монет (черный список)")
            else:
                Logger.error("Не удалось получить список монет с биржи")
                Logger.warning("Используем пустой список - бот не будет мониторить цены")
                return
        except Exception as e:
            Logger.error(f"Ошибка при получении списка монет: {e}")
            return
    
    Logger.success(f"🚀 Запуск Splash Monitor Bot для {config.EXCHANGE.upper()}")
    Logger.info(f"📊 Мониторинг: {len(config.SYMBOLS_TO_MONITOR)} монет")
    if len(config.SYMBOLS_TO_MONITOR) <= 20:
        Logger.debug(f"Монеты: {', '.join(config.SYMBOLS_TO_MONITOR)}")
    else:
        Logger.debug(f"Монеты (первые 20): {', '.join(config.SYMBOLS_TO_MONITOR[:20])}...")
    Logger.info(f"🚫 Черный список: {len(config.BLACKLISTED_COINS)} монет")
    Logger.info(f"🎯 Порог сплеша: ±{config.SPLASH_THRESHOLD}% за {config.MONITORING_WINDOW_MINUTES} минут")
    Logger.info(f"🔄 Интервал обновления: {config.UPDATE_INTERVAL_SECONDS} сек")
    
    # По умолчанию используем polling mode (более надежный)
    # Можно раскомментировать для попытки WebSocket
    use_websocket = False  # Измените на True для использования WebSocket
    
    if use_websocket:
        try:
            bot.start_websocket_mode()
        except Exception as e:
            Logger.error(f"WebSocket не удался: {e}")
            Logger.info("Переключение на polling режим...")
            bot.start_polling_mode()
    else:
        bot.start_polling_mode()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBot stopped by user")
    except Exception as e:
        print(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()

