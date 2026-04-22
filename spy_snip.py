import os
import sqlite3
import time
import telebot
import undetected_chromedriver as uc
from bs4 import BeautifulSoup
from dotenv import load_dotenv # <-- НОВАЯ БИБЛИОТЕКА

# Загружаем секреты из файла .env
load_dotenv()

# === НАСТРОЙКИ ===
API_TOKEN = os.getenv('API_TOKEN')
MY_CHAT_ID = os.getenv('MY_CHAT_ID')
URL = "https://www.avito.ru/all/avtomobili/s_probegom-ASgBAGICAUSGFMjmAQ"

bot = telebot.TeleBot(API_TOKEN)


# === НАСТРОЙКА ПАПОК И БАЗЫ ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

DB_PATH = os.path.join(DATA_DIR, 'sniper_base.db')


def setup_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Создаем таблицу. avito_id должен быть уникальным!
    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS seen_ads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            avito_id TEXT UNIQUE
        )
        '''
    )
    conn.commit()
    return conn, cursor


def run_sniper():
    conn, cursor = setup_db()
    driver = uc.Chrome()

    try:
        while True:
            try:
                print(f"\n[{time.strftime('%H:%M:%S')}] Проверяем объявления...")
                driver.get(URL)
                time.sleep(5)

                soup = BeautifulSoup(driver.page_source, 'html.parser')
                items = soup.find_all('div', attrs={'data-marker': 'item'})
                new_ads_count = 0

                for item in items:
                    avito_id = item.get('data-item-id')
                    if not avito_id:
                        continue

                    cursor.execute("SELECT id FROM seen_ads WHERE avito_id = ?", (avito_id,))
                    if cursor.fetchone() is None:
                        new_ads_count += 1

                        title_elem = item.find(attrs={'data-marker': 'item-title'})
                        price_elem = item.find(attrs={'data-marker': 'item-price'})
                        seller_elem = item.find(attrs={'data-marker': 'item-line'})

                        title = title_elem.text.strip() if title_elem else "Без названия"
                        price = price_elem.text.replace('\xa0', ' ').strip() if price_elem else "Цена не указана"
                        link = "https://www.avito.ru" + title_elem.get('href') if title_elem and title_elem.has_attr('href') else ""
                        seller = seller_elem.text.strip() if seller_elem else "Информация скрыта"

                        # === ОБНОВЛЕННОЕ СООБЩЕНИЕ ДЛЯ ТЕЛЕГРАМА ===
                        msg = (
                            f"🚨 **НОВОЕ ОБЪЯВЛЕНИЕ!**\n\n"
                            f"🛠 {title}\n"
                            f"💰 {price}\n"
                            f"👤 Продавец: {seller}\n"
                            f"🔗 {link}"
                        )

                        try:
                            bot.send_message(MY_CHAT_ID, msg)
                        except Exception as e:
                            print(f"Ошибка отправки в ТГ: {e}")

                        cursor.execute("INSERT INTO seen_ads (avito_id) VALUES (?)", (avito_id,))
                        conn.commit()

                if new_ads_count == 0:
                    print("Новых объявлений пока нет.")
                else:
                    print(f"🔥 Найдено и записано в базу: {new_ads_count}")

                print("💤 Ушел в засаду на 5 минут...")
                time.sleep(300)

            except KeyboardInterrupt:
                print("\n🛑 Снайпер снят с позиции вручную (Ctrl+C).")
                break  # Вырываемся из бесконечного цикла, чтобы выключить бота
            except Exception as e:
                print(f"\n⚠️ Ошибка связи или парсинга: {e}")
                print("🔄 Ничего страшного, ждем 30 секунд и пробуем снова...")
                time.sleep(30)  # Бот спит 30 секунд и цикл начинается заново!

    finally:
        driver.quit()
        conn.close()


if __name__ == "__main__":
    run_sniper()