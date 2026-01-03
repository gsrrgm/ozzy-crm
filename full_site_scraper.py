import json
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

def scrape_dynacoat_final():
    options = Options()
    # Маскування бота
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    # URL розділу з грунтами
    url = "https://farby.com.ua/materials/dynacoat_laki"
    
    try:
        driver.get(url)
        print("Очікування завантаження товарів...")

        # Чекаємо появи контейнера з назвами
        wait = WebDriverWait(driver, 15)
        wait.until(EC.presence_of_element_located((By.CLASS_NAME, "page__shop_table_name")))
        
        # Прокрутка для підвантаження всіх елементів
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)

        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Шукаємо всі блоки з назвами за вказаним вами класом
        name_containers = soup.find_all('div', class_='page__shop_table_name')
        
        print(f"Знайдено потенційних товарів: {len(name_containers)}")

        all_fixtures = []
        pk = 500

        for container in name_containers:
            # Витягуємо текст із посилання всередині тегу span
            link = container.find('a')
            if not link:
                continue
                
            full_name = link.get_text(strip=True)
            
            # Якщо назва порожня або надто коротка — пропускаємо
            if not full_name or len(full_name) < 3:
                continue

            all_fixtures.append({
                "model": "storage.material",  # Змінено на storage
                "pk": pk,
                "fields": {
                    "name": full_name,
                    "article": f"DYN-GR-{pk}",
                    "brand": 1,      # Dynacoat (згідно з вашим full_catalog.json)
                    "category": 2,   # Автоемалі та матеріали (згідно з вашим full_catalog.json)
                    "unit": "шт",
                    "min_limit": "1.00"
                }
            })
            pk += 1

        # Збереження у файл
        output_file = 'dynacoat_grunti_storage.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_fixtures, f, ensure_ascii=False, indent=4)
        
        print(f"Успішно! Створено файл {output_file} з {len(all_fixtures)} товарами.")
        print("Тепер ви можете запустити: python manage.py loaddata dynacoat_grunti_storage.json")

    except Exception as e:
        print(f"Сталася помилка: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    scrape_dynacoat_final()