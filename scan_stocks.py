import pandas as pd
import requests
import time
from datetime import date, timedelta
import os

# --- הגדרות מרכזיות (שנה לפי הצורך) ---
# הדבק כאן את מפתח ה-API שלך מ-Polygon
YOUR_API_KEY = "up5lJopsWTD6jVCJjF0RTMBqC4AHYUex" 

# שם קובץ הטיקרים שלך (חייב להיות באותה תיקייה)
TICKERS_FILE = 'tickers.txt'

# שמות קבצי הפלט
ALL_DATA_FILE = 'all_stock_data.csv'
EVENTS_FILE = 'high_gain_events.csv'

# סף האחוזים לחיפוש אירועים
PERCENTAGE_THRESHOLD = 20.0

# כל כמה טיקרים לשמור את הנתונים לקובץ (מונע אובדן מידע)
SAVE_INTERVAL = 50

def run_full_scan():
    """
    Main function to run the entire scanning process.
    """
    # 1. טעינת רשימת הטיקרים מקובץ ה-TXT
    try:
        with open(TICKERS_FILE, 'r') as f:
            # קורא כל שורה, מנקה רווחים, ומתעלם משורות ריקות
            tickers = [line.strip() for line in f if line.strip()]
        print(f"Successfully loaded {len(tickers)} tickers from '{TICKERS_FILE}'.")
    except FileNotFoundError:
        print(f"FATAL ERROR: The ticker file '{TICKERS_FILE}' was not found.")
        print("Please create it and add your tickers, one per line.")
        return

    # 2. הגדרת טווח התאריכים (שנה אחורה מהיום)
    end_date = date.today()
    start_date = end_date - timedelta(days=365)
    
    # 3. רשימות לאיסוף הנתונים באופן זמני בזיכרון
    all_daily_records = []
    found_events = []
    
    print("Starting the scan... This will take several hours.")
    
    # 4. הלולאה הראשית: מעבר על כל טיקר ברשימה
    for i, ticker in enumerate(tickers):
        print(f"Scanning ticker {i+1}/{len(tickers)}: {ticker}")
        
        try:
            # בניית כתובת ה-API
            url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start_date}/{end_date}?adjusted=true&sort=asc&apiKey={YOUR_API_KEY}"
            
            response = requests.get(url)
            response.raise_for_status() # יזרוק שגיאה אם הבקשה נכשלה (כמו מפתח לא נכון)
            
            data = response.json()
            
            if 'results' in data and data['results']:
                daily_data = data['results']
                
                # מעבר על כל יום מסחר שקיבלנו עבור הטיקר הנוכחי
                for day in daily_data:
                    open_price = day.get('o')
                    close_price = day.get('c')
                    event_date = time.strftime('%Y-%m-%d', time.localtime(day.get('t') / 1000))
                    
                    # א. שמירת כל המידע הגולמי
                    full_record = {
                        'ticker': ticker,
                        'date': event_date,
                        'open': open_price,
                        'high': day.get('h'),
                        'low': day.get('l'),
                        'close': close_price,
                        'volume': day.get('v')
                    }
                    all_daily_records.append(full_record)
                    
                    # ב. בדיקה אם היום עומד בקריטריון של 20%
                    if open_price and close_price and open_price > 0:
                        daily_change = ((close_price - open_price) / open_price) * 100
                        
                        if daily_change >= PERCENTAGE_THRESHOLD:
                            event_record = {
                                'Ticker': ticker,
                                'Date': event_date,
                                'Percentage_Change': round(daily_change, 2),
                                'Volume': day.get('v')
                            }
                            print(f"  ---> EVENT FOUND: {ticker} on {event_date} with +{event_record['Percentage_Change']}%")
                            found_events.append(event_record)
            
            # המתנה של 13 שניות בין קריאה לקריאה כדי לעמוד במגבלת ה-API של 5 בדקה
            time.sleep(13)

        except requests.exceptions.HTTPError as http_err:
            print(f"  HTTP Error for {ticker}: {http_err} - Skipping.")
            time.sleep(13)
        except Exception as e:
            print(f"  An unexpected error occurred for {ticker}: {e} - Skipping.")
            time.sleep(13)

        # 5. שמירת הנתונים שנאספו באופן תקופתי
        if (i + 1) % SAVE_INTERVAL == 0 or (i + 1) == len(tickers):
            print(f"\n--- Reached interval: Saving collected data to files ---")
            
            # שמירת המידע הגולמי
            if all_daily_records:
                df_all = pd.DataFrame(all_daily_records)
                # אם הקובץ לא קיים, צור אותו עם כותרות. אם הוא קיים, הוסף לו מידע בלי כותרות.
                df_all.to_csv(ALL_DATA_FILE, mode='a', header=not os.path.exists(ALL_DATA_FILE), index=False)
                print(f"Saved {len(all_daily_records)} daily records to '{ALL_DATA_FILE}'.")
                all_daily_records.clear() # ניקוי הזיכרון

            # שמירת האירועים שנמצאו
            if found_events:
                df_events = pd.DataFrame(found_events)
                df_events.to_csv(EVENTS_FILE, mode='a', header=not os.path.exists(EVENTS_FILE), index=False)
                print(f"Saved {len(found_events)} new events to '{EVENTS_FILE}'.")
                found_events.clear() # ניקוי הזיכרון
            
            print("--- Save complete, resuming scan ---\n")

    print("\n\nSCANNING PROCESS FINISHED SUCCESSFULLY!")

if __name__ == '__main__':
    run_full_scan()