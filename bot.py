import requests
import json
import zipfile
import io
import os
import time
import schedule
import random
import re
from airtable import Airtable
from deep_translator import GoogleTranslator
from bs4 import BeautifulSoup
from fake_useragent import UserAgent


try:
    import undetected_chromedriver as uc
    UNDETECTED_AVAILABLE = True
    print(" undetected-chromedriver загружен")
except ImportError as e:
    print(f" КРИТИЧНО: undetected-chromedriver не установлен или поврежден!")
    print(f"   Ошибка: {e}")
    UNDETECTED_AVAILABLE = False
except Exception as e:
    print(f"Ошибка при импорте undetected-chromedriver: {e}")
    UNDETECTED_AVAILABLE = False

# Инициализация
translator = GoogleTranslator(source='en', target='ru')
ua = UserAgent()

# Замените на ваши реальные значения
API_KEY = 'patIJXbhPWfMA1ynE.7c3c10fb6c7d0f7e2d02532323c09d0096c96a93cf2a93ef1e7970a9a1c04748'
BASE_ID = 'appxFjilnr0ZRUIah'


# Функция загрузки прокси из файла
def load_proxies_from_file(filename='proxies.txt'):
    proxies = []
    try:
        if not os.path.exists(filename):
            print(f"⚠️ Файл {filename} не найден. Создайте файл с прокси.")
            return proxies

        with open(filename, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()

                # Пропускаем пустые строки и комментарии
                if not line or line.startswith('#'):
                    continue

                # Проверяем, есть ли уже протокол
                has_protocol = line.startswith(('http://', 'https://', 'socks4://', 'socks5://'))

                # Если прокси без протокола, добавляем http://
                if not has_protocol:
                    original_line = line
                    line = f'http://{line}'
                    print(f"  Строка {line_num}: '{original_line}' -> '{line}'")

                proxies.append(line)

        print(f"✓ Загружено {len(proxies)} прокси из {filename}")

        # Выводим первые 3 прокси для проверки (скрываем пароли)
        if proxies:
            print("\nПримеры загруженных прокси:")
            for i, proxy in enumerate(proxies[:3], 1):
                # Скрываем пароль для безопасности
                if '@' in proxy:
                    protocol, rest = proxy.split('://', 1) if '://' in proxy else ('http', proxy)
                    if '@' in rest:
                        auth, server = rest.split('@', 1)
                        if ':' in auth:
                            username = auth.split(':')[0]
                            masked = f"{protocol}://{username}:****@{server}"
                        else:
                            masked = proxy
                    else:
                        masked = proxy
                else:
                    masked = proxy
                print(f"  {i}. {masked}")
            if len(proxies) > 3:
                print(f"  ... и ещё {len(proxies) - 3}")

        return proxies

    except Exception as e:
        print(f"❌ Ошибка чтения файла {filename}: {e}")
        return proxies


# Загружаем прокси из файла
print("\n" + "=" * 60)
print("📁 ЗАГРУЗКА ПРОКСИ")
print("=" * 60 + "\n")

PROXIES = load_proxies_from_file('proxies.txt')

# Если файл пустой или не найден
if not PROXIES:
    print("\n⚠️ ВНИМАНИЕ: Список прокси пуст!")
    print("\n📝 Создайте файл 'proxies.txt' в папке со скриптом")
    print("\nПоддерживаемые форматы (каждый прокси на новой строке):")
    print("  • http://username:password@ip:port")
    print("  • socks5://user:pass@ip:port")
    print("  • ip:port                          (автоматически добавится http://)")
    print("  • username:password@ip:port        (автоматически добавится http://)")
    print("\nПример файла proxies.txt:")
    print("  " + "-" * 50)
    print("  # Мои прокси")
    print("  http://user:pass@45.67.89.123:8080")
    print("  45.67.89.124:8080")
    print("  user2:pass2@45.67.89.125:3128")
    print("  " + "-" * 50)
    print("\n❓ Продолжить без прокси? Высокий риск блокировки!")

    response = input("\nВведите 'yes' для продолжения без прокси: ")
    if response.lower() != 'yes':
        print("\n✋ Добавьте прокси в файл proxies.txt и перезапустите скрипт.")
        exit(0)
else:
    print(f"\n✅ Прокси готовы к использованию\n")

# Настройки
BATCH_SIZE = 3
MIN_DELAY_BETWEEN_ITEMS = 5
MAX_DELAY_BETWEEN_ITEMS = 10
MIN_DELAY_BETWEEN_BATCHES = 60
MAX_DELAY_BETWEEN_BATCHES = 120


# Шаг 1: Скачивание и парсинг данных с GitHub
def download_github_repo():
    repo_url = "https://github.com/EXBO-Studio/stalcraft-database/archive/refs/heads/main.zip"
    try:
        response = requests.get(repo_url, timeout=30)
        if response.status_code != 200:
            print("Ошибка скачивания репозитория.")
            return None

        zip_file = zipfile.ZipFile(io.BytesIO(response.content))
        zip_file.extractall("stalcraft-database")
        print("✓ Репозиторий скачан")
        return "stalcraft-database/stalcraft-database-main"
    except Exception as e:
        print(f"Ошибка загрузки репозитория: {e}")
        return None


def parse_items_from_json(repo_path):
    items = []
    categories = ["other", "food"]
    base_path = os.path.join(repo_path, "global", "items")

    if not os.path.exists(base_path):
        print(f"Базовая папка {base_path} не найдена.")
        return items, categories

    for category in categories:
        folder_path = os.path.join(base_path, category)
        if not os.path.exists(folder_path):
            continue
        print(f"Обрабатывается категория: {category}")
        for file_name in os.listdir(folder_path):
            if file_name.endswith(".json"):
                file_path = os.path.join(folder_path, file_name)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        name_dict = data.get("name", {}).get("lines", {})
                        desc_dict = data.get("description", {}).get("lines", {})
                        name_en = name_dict.get("en", "Unknown")
                        name_ru = name_dict.get("ru", None)

                        if not name_ru and name_en != "Unknown":
                            try:
                                name_ru = translator.translate(name_en)
                                time.sleep(0.3)
                            except:
                                name_ru = name_en

                        item = {
                            "id": data.get("id"),
                            "name": name_en,
                            "name_ru": name_ru or "Неизвестно",
                            "category": category,
                            "description": desc_dict.get("en", "")
                        }
                        items.append(item)
                except Exception as e:
                    print(f"Ошибка парсинга {file_name}: {e}")

    print(f"✓ Спарсено {len(items)} предметов.")
    return sorted(items, key=lambda x: x["name"].lower()), categories


# Улучшенная инициализация драйвера с максимальной маскировкой
def init_driver_with_homepage(proxy=None):
    """Инициализирует драйвер с максимальной защитой от детекта"""
    try:
        options = uc.ChromeOptions()

        # Критично: НЕ используем headless - PowerTECH детектирует headless режим!
        # Вместо этого минимизируем окно
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")

        # Реалистичный User-Agent
        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        options.add_argument(f"user-agent={user_agent}")

        # Дополнительные опции для обхода
        options.add_argument("--disable-web-security")
        options.add_argument("--disable-features=IsolateOrigins,site-per-process")
        options.add_argument("--disable-site-isolation-trials")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")

        # Прокси с аутентификацией (если есть)
        if proxy:
            options.add_argument(f'--proxy-server={proxy}')

        # Инициализация с подавлением логов
        driver = uc.Chrome(
            options=options,
            version_main=None,
            use_subprocess=True,
            suppress_welcome=True
        )

        # Устанавливаем реалистичные размеры окна
        driver.set_window_size(1920, 1080)

        # Дополнительная маскировка через CDP
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['ru-RU', 'ru', 'en-US', 'en']});
                Object.defineProperty(navigator, 'platform', {get: () => 'Win32'});
                window.chrome = {runtime: {}, loadTimes: function(){}, csi: function(){}};
                Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});
                Object.defineProperty(navigator, 'deviceMemory', {get: () => 8});
            """
        })

        print(f"🌐 Заход на главную (прокси: {proxy if proxy else 'локальный IP'})...")
        driver.get("https://stalcraft-monitor.ru/")

        # Длительное ожидание для прохождения PowerTECH
        wait_time = random.uniform(15, 25)
        print(f"⏳ Ожидание {wait_time:.1f}с для прохождения антибота...")
        time.sleep(wait_time)

        # Реалистичные действия пользователя
        driver.execute_script("window.scrollTo(0, 300);")
        time.sleep(random.uniform(1, 2))
        driver.execute_script("window.scrollTo(0, 600);")
        time.sleep(random.uniform(1, 2))
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(random.uniform(0.5, 1))

        # Проверка прохождения антибота
        html = driver.page_source.lower()
        if any(keyword in html for keyword in ["powertech", "antibot", "checking your browser", "just a moment"]):
            print("⚠️ PowerTECH всё ещё активен. Ждём дополнительно...")
            time.sleep(random.uniform(15, 25))
            html = driver.page_source.lower()
            if any(keyword in html for keyword in ["powertech", "antibot"]):
                print("❌ Не удалось пройти PowerTECH")
                driver.quit()
                return None

        print("✓ Главная загружена, антибот пройден")
        return driver

    except Exception as e:
        print(f"❌ Ошибка инициализации: {e}")
        return None


# Парсинг цены для одного предмета
def parse_item_price(driver, item_id):
    """Парсит цену для одного предмета"""
    url = f"https://stalcraft-monitor.ru/item/{item_id}/auction"

    try:
        driver.get(url)

        # Ожидание загрузки
        wait_time = random.uniform(5, 8)
        time.sleep(wait_time)

        # Скролл для имитации просмотра
        driver.execute_script("window.scrollTo(0, 400);")
        time.sleep(random.uniform(0.5, 1))
        driver.execute_script("window.scrollTo(0, 800);")
        time.sleep(random.uniform(0.5, 1))

        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')

        # Проверка блокировки
        html_lower = html.lower()
        if any(keyword in html_lower for keyword in ["powertech", "antibot", "checking", "captcha", "access denied"]):
            print(f"⚠️ ID {item_id}: PowerTECH блокирует")
            return "Заблокировано"

        # Удаляем скрытые элементы
        for hidden in soup.find_all("div", style=lambda s: s and ("left:-9999" in s or "left: -9999" in s)):
            hidden.decompose()

        # Поиск лотов
        lots = soup.find_all("div", class_="item-auction-outer")
        if not lots:
            lots = soup.find_all("div", class_=re.compile(r"auction", re.I))

        if not lots:
            print(f"⚠️ ID {item_id}: Нет лотов")
            return "Нет лотов"

        unit_prices = []
        for lot in lots[:3]:
            # Количество
            quantity = 1
            qty_elem = lot.find("span", class_=re.compile(r"quantity", re.I))
            if qty_elem:
                match = re.search(r'(\d+)', qty_elem.get_text(strip=True))
                if match:
                    quantity = int(match.group(1))

            # Цена (ищем "Выкуп" или "Buyout")
            price_rows = lot.find_all("div", class_=re.compile(r"price", re.I))
            for pr in price_rows:
                label = pr.find("span", class_=re.compile(r"label", re.I))
                if label and any(kw in label.get_text(strip=True).lower() for kw in ["выкуп", "buyout"]):
                    value = pr.find("span", class_=re.compile(r"value", re.I))
                    if value:
                        price_text = value.get_text(strip=True).replace(' ', '').replace(',', '.').replace('₽',
                                                                                                           '').replace(
                            '\xa0', '')
                        try:
                            price = float(re.sub(r'[^\d.]', '', price_text))
                            unit_price = price / quantity if quantity > 0 else price
                            unit_prices.append(unit_price)
                            break
                        except:
                            continue

        if unit_prices:
            min_price = min(unit_prices)
            print(f"✓ ID {item_id}: {min_price:.2f}₽")
            return f"{min_price:.2f}"

        print(f"⚠️ ID {item_id}: Цена не найдена")
        return "Цена не найдена"

    except Exception as e:
        print(f"❌ ID {item_id}: {str(e)[:80]}")
        return f"Ошибка"


# Пакетное получение цен
def get_prices_batch(item_ids, proxy=None, retries=2):
    """Получает цены для батча предметов"""
    results = {}

    for attempt in range(retries + 1):
        driver = None
        try:
            print(f"\n{'=' * 60}")
            print(f"📦 Батч: {len(item_ids)} предметов (попытка {attempt + 1}/{retries + 1})")
            print(f"{'=' * 60}")

            driver = init_driver_with_homepage(proxy)
            if not driver:
                if attempt < retries:
                    wait = random.uniform(60, 120)
                    print(f"⏳ Повтор через {wait:.0f}с...")
                    time.sleep(wait)
                    continue
                return {item_id: "Ошибка инициализации" for item_id in item_ids}

            # Обрабатываем каждый предмет
            for idx, item_id in enumerate(item_ids, 1):
                print(f"\n[{idx}/{len(item_ids)}] Обработка ID: {item_id}")
                price = parse_item_price(driver, item_id)
                results[item_id] = price

                # Задержка между предметами
                if idx < len(item_ids):
                    wait = random.uniform(MIN_DELAY_BETWEEN_ITEMS, MAX_DELAY_BETWEEN_ITEMS)
                    print(f"⏳ Ожидание {wait:.1f}с перед следующим предметом...")
                    time.sleep(wait)

            print(f"\n✅ Батч обработан успешно")
            break

        except Exception as e:
            print(f"\n❌ Ошибка батча (попытка {attempt + 1}): {e}")
            if attempt < retries:
                wait = random.uniform(60, 120)
                print(f"⏳ Повтор через {wait:.0f}с...")
                time.sleep(wait)
                continue
            # Заполняем необработанные
            for item_id in item_ids:
                if item_id not in results:
                    results[item_id] = "Ошибка обработки"

        finally:
            if driver:
                try:
                    driver.quit()
                    print("🔒 Драйвер закрыт")
                except:
                    pass

    return results


# Создание таблиц в Airtable
def create_category_tables(categories):
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.get(f"https://api.airtable.com/v0/meta/bases/{BASE_ID}/tables", headers=headers, timeout=10)
        if response.status_code != 200:
            print(f"Ошибка доступа к Airtable: {response.text}")
            return {}

        existing_tables = {t["name"]: t["id"] for t in response.json().get("tables", [])}
        table_ids = {}

        for cat in categories:
            if cat in existing_tables:
                table_ids[cat] = existing_tables[cat]
                print(f"✓ Таблица '{cat}' найдена")
                continue

            payload = {
                "name": cat,
                "fields": [
                    {"name": "Name", "type": "singleLineText"},
                    {"name": "Name RU", "type": "singleLineText"},
                    {"name": "ID", "type": "singleLineText"},
                    {"name": "Category", "type": "singleLineText"},
                    {"name": "Description", "type": "multilineText"},
                    {"name": "Price Info", "type": "singleLineText"}
                ]
            }
            response = requests.post(f"https://api.airtable.com/v0/meta/bases/{BASE_ID}/tables", headers=headers,
                                     json=payload, timeout=10)
            if response.status_code == 200:
                table_ids[cat] = response.json()["id"]
                print(f"✓ Создана таблица '{cat}'")
            else:
                print(f"❌ Ошибка создания '{cat}': {response.text}")

        return table_ids
    except Exception as e:
        print(f"❌ Ошибка Airtable API: {e}")
        return {}


# Загрузка в Airtable
def initial_upload_to_airtable(items, table_ids):
    print(f"\n{'=' * 60}")
    print(f"🚀 НАЧАЛО ЗАГРУЗКИ: {len(items)} предметов")
    print(f"{'=' * 60}\n")

    items_by_cat = {cat: [] for cat in table_ids}
    for item in items:
        if item["category"] in items_by_cat:
            items_by_cat[item["category"]].append(item)

    total_batches = sum(
        len(cat_items) // BATCH_SIZE + (1 if len(cat_items) % BATCH_SIZE else 0) for cat_items in items_by_cat.values())
    current_batch_num = 0

    for cat, cat_items in items_by_cat.items():
        if not cat_items:
            continue

        airtable = Airtable(BASE_ID, cat, API_KEY)
        print(f"\n{'*' * 60}")
        print(f"📂 КАТЕГОРИЯ: {cat} ({len(cat_items)} предметов)")
        print(f"{'*' * 60}")

        for i in range(0, len(cat_items), BATCH_SIZE):
            current_batch_num += 1
            batch = cat_items[i:i + BATCH_SIZE]
            batch_ids = [item["id"] for item in batch]

            proxy = random.choice(PROXIES) if PROXIES else None

            print(f"\n🔄 Батч {current_batch_num}/{total_batches} категории '{cat}'")
            prices = get_prices_batch(batch_ids, proxy)

            # Запись в Airtable
            for item in batch:
                price = prices.get(item["id"], "Не обработано")
                record = {
                    "Name": item["name"],
                    "Name RU": item["name_ru"],
                    "ID": item["id"],
                    "Category": cat,
                    "Description": item["description"],
                    "Price Info": price
                }
                try:
                    existing = airtable.search('ID', item["id"])
                    if existing:
                        airtable.update(existing[0]['id'], record)
                    else:
                        airtable.insert(record)
                except Exception as e:
                    print(f"⚠️ Ошибка записи {item['name']}: {e}")

            # Задержка между батчами
            if current_batch_num < total_batches:
                wait = random.uniform(MIN_DELAY_BETWEEN_BATCHES, MAX_DELAY_BETWEEN_BATCHES)
                print(f"\n⏳ Пауза {wait:.0f}с перед следующим батчем...")
                time.sleep(wait)

    print(f"\n{'=' * 60}")
    print(f"✅ ЗАГРУЗКА ЗАВЕРШЕНА")
    print(f"{'=' * 60}\n")


# Обновление цен
def update_prices(items, table_ids):
    print(f"\n{'=' * 60}")
    print(f"🔄 ОБНОВЛЕНИЕ ЦЕН: {len(items)} предметов")
    print(f"{'=' * 60}\n")

    items_by_cat = {cat: [] for cat in table_ids}
    for item in items:
        if item["category"] in items_by_cat:
            items_by_cat[item["category"]].append(item)

    for cat, cat_items in items_by_cat.items():
        if not cat_items:
            continue

        airtable = Airtable(BASE_ID, cat, API_KEY)
        print(f"\n📂 Обновление '{cat}'")

        for i in range(0, len(cat_items), BATCH_SIZE):
            batch = cat_items[i:i + BATCH_SIZE]
            batch_ids = [item["id"] for item in batch]

            proxy = random.choice(PROXIES) if PROXIES else None
            prices = get_prices_batch(batch_ids, proxy)

            for item in batch:
                price = prices.get(item["id"], "Ошибка")
                try:
                    existing = airtable.search('ID', item["id"])
                    if existing:
                        airtable.update(existing[0]['id'], {"Price Info": price})
                except Exception as e:
                    print(f"⚠️ Ошибка обновления {item['name']}: {e}")

            if i + BATCH_SIZE < len(cat_items):
                wait = random.uniform(MIN_DELAY_BETWEEN_BATCHES, MAX_DELAY_BETWEEN_BATCHES)
                print(f"⏳ Пауза {wait:.0f}с...")
                time.sleep(wait)

    print(f"\n✅ ОБНОВЛЕНИЕ ЗАВЕРШЕНО\n")


# Основная функция
def main():
    print("\n" + "=" * 60)
    print("🤖 STALCRAFT MONITOR BOT")
    print("=" * 60 + "\n")

    if not PROXIES:
        print("⚠️ ВНИМАНИЕ: Прокси не настроены!")
        print("   Высокий риск блокировки IP!\n")
        response = input("Продолжить без прокси? (yes/no): ")
        if response.lower() != 'yes':
            print("Добавьте прокси в список PROXIES и перезапустите.")
            return

    repo_path = download_github_repo()
    if not repo_path:
        return

    items, categories = parse_items_from_json(repo_path)
    if not items:
        print("❌ Нет предметов для обработки")
        return

    table_ids = create_category_tables(categories)
    if not table_ids:
        print("❌ Не удалось создать/найти таблицы")
        return

    initial_upload_to_airtable(items, table_ids)

    print("\n⏰ Настроено ежечасное обновление цен")
    schedule.every(1).hours.do(update_prices, items=items, table_ids=table_ids)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()