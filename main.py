import time
import undetected_chromedriver as uc
import requests
import sqlite3
import traceback
from bs4 import BeautifulSoup
from urllib.parse import quote
from TOKEN import TOKEN

BASE_URL = f"https://api.telegram.org/bot{TOKEN}"

def send_telegram(chat_id, message):
    url = f"{BASE_URL}/sendMessage"
    payload = {'chat_id': chat_id, 'text': message}
    try:
        requests.get(url, params=payload)
    except Exception as e:
        print(f"Failed to send message: {e}")

def scrape_amazon(product_name):
    options = uc.ChromeOptions()
    options.add_argument('--headless')
    driver = uc.Chrome(options=options)
    
    results = []
    try:
        url = f'https://www.amazon.in/s?k={quote(product_name)}'
        driver.get(url)
        time.sleep(5) 
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        listings = soup.find_all('div', {'data-component-type': 's-search-result'})
        
        for item in listings[:10]:
            name_tag = item.select_one('h2 span')
            price_tag = item.select_one('.a-price-whole')
            
            if name_tag and price_tag:
                name = name_tag.text.strip()
                price_str = price_tag.text.replace(',', '').strip()
                results.append((name, price_str))
    finally:
        driver.quit()
    return results

def Telegram_bot():
    print("Bot is running...")
    last_update_id = 0
    
    conn = sqlite3.connect('Telegram.db', check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute("""CREATE TABLE IF NOT EXISTS Products(
                       Name TEXT,
                       Price INTEGER,
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       timestamp DATETIME DEFAULT (datetime('now','localtime')))""")
    conn.commit()

    while True:
        try:
            url = f"{BASE_URL}/getUpdates?offset={last_update_id + 1}"
            response = requests.get(url).json()
            
            for update in response.get('result', []):
                last_update_id = update['update_id']
                message_data = update.get('message', {})
                text = message_data.get('text', '')
                chat_id = message_data.get('chat', {}).get('id')

                if not text or not chat_id:
                    continue

                if text.startswith("/price"):
                    search_term = text.replace('/price', '').strip()
                    send_telegram(chat_id, f"🔍 Searching Amazon for: {search_term}...")
                    
                    found_items = scrape_amazon(search_term)
                    
                    if found_items:
                        report = f"✅ Top results for '{search_term}':\n\n"
                        for name, price in found_items:
                            cursor.execute('INSERT INTO Products(Name, Price) VALUES(?,?)', (name, price))
                            report += f"• {name}\n💰 Price: ₹{price}\n\n"
                        
                        conn.commit()
                        send_telegram(chat_id, report)
                    else:
                        send_telegram(chat_id, "❌ No products found.")

                elif text.startswith('/history'):
                    search_term = text.replace('/history', '').strip()
                    cursor.execute("""SELECT Name, Price FROM Products 
                                      WHERE Name LIKE ? 
                                      ORDER BY timestamp DESC LIMIT 5""", (f'%{search_term}%',))
                    rows = cursor.fetchall()
                    
                    if rows:
                        history_rep = f"📜 History for '{search_term}':\n\n"
                        for r_name, r_price in rows:
                            history_rep += f"• {r_name}: ₹{r_price}\n"
                        send_telegram(chat_id, history_rep)
                    else:
                        send_telegram(chat_id, "📭 No history found for that item.")

        except Exception:
            traceback.print_exc()
        
        time.sleep(3) 

if __name__ == "__main__":
    Telegram_bot()
