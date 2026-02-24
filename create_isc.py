from icalendar import Calendar, Event, vRecur
from datetime import datetime
import pytz
from tkinter import Tk, filedialog

def get_path(wildcard, title):
    root = Tk()
    root.withdraw()
    filename = filedialog.askopenfilename(
        title=title,
        filetypes=[(title, wildcard)]
    )
    root.destroy()
    return filename

def text_to_ics(input_file, output_file):
    cal = Calendar()
    cal.add('prodid', '-//Birthday-pet Calendar//mxm.dk//')
    cal.add('version', '2.0')
    timezone = pytz.timezone('Asia/Yekaterinburg')  # UTC+5

    with open(input_file, 'r', encoding='utf-8') as file:
        for line_num, line in enumerate(file, 1):
            line = line.strip()
            if not line or line.startswith(';'):
                continue

            try:
                parts = line.split(maxsplit=1)
                if len(parts) < 2:
                    print(f"Строка {line_num}: некорректный формат. Пропускаю.")
                    continue

                date_str, event_name = parts
                date_parts = date_str.split('/')

                if len(date_parts) == 2:
                    day, month = map(int, date_parts)
                    year = datetime.now().year
                elif len(date_parts) == 3:
                    day, month, year = map(int, date_parts)
                else:
                    print(f"Строка {line_num}: некорректный формат даты '{date_str}'. Пропускаю.")
                    continue

                # Создаём события на 8:00–20:00 в локальном времени
                start_local = timezone.localize(datetime(year, month, day, 8, 0, 0))
                end_local = timezone.localize(datetime(year, month, day, 20, 0, 0))

                # Конвертируем в UTC
                start_utc = start_local.astimezone(pytz.UTC)
                end_utc = end_local.astimezone(pytz.UTC)

                event = Event()
                event.add('summary', f"{event_name} ({date_str})")
                event.add('dtstart', start_utc)
                event.add('dtend', end_utc)
                event.add('dtstamp', datetime.now(pytz.UTC))
                event.add('rrule', vRecur({'FREQ': 'YEARLY'}))
                
                cal.add_component(event)
            except Exception as e:
                print(f"Строка {line_num}: ошибка '{e}'. Пропускаю.")

    with open(output_file, 'wb') as f:
        f.write(cal.to_ical())

    print(f"✓ Календарь сохранён в {output_file}")

def main():
    input_file = get_path('*.txt', 'Выберите файл событий (*.txt)')
    if not input_file:
        print("Файл не выбран")
        return
    
    output_file = input_file.replace(".txt", ".ics")
    text_to_ics(input_file, output_file)

if __name__ == "__main__":
    main()