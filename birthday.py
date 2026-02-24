import os
import datetime
import random
import subprocess
import sys
import json
import re
try:
    import create_isc
except ImportError:
    create_isc = None
    print("⚠️  Модуль create_isc недоступен. Экспорт .ics отключён.")

from tkinter import (
    Tk, Frame, Scrollbar, Text, VERTICAL, RIGHT, Y, LEFT, BOTH, END,
    TOP, BOTTOM, X, Canvas, Menu, filedialog, messagebox, IntVar, Toplevel, Button, Scale, Label
)
from datetime import date, timedelta

# === КОНФИГУРАЦИЯ ===
CONFIG_PATH = os.path.expanduser("~/.birthday_pet_config.json")
DEFAULT_DAYS_RANGE = 7

def load_config():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {"days_range": DEFAULT_DAYS_RANGE}

def save_config(config):
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
    except Exception as e:
        print(f"Ошибка сохранения конфига: {e}")

config = load_config()
DAYS_RANGE = config.get("days_range", DEFAULT_DAYS_RANGE)

# === ИНИЦИАЛИЗАЦИЯ ===
today = date.today()
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BIRTHDAY_DIR = os.path.join(SCRIPT_DIR, "Birthday")
OTHER_DIR = os.path.join(SCRIPT_DIR, "Other")
APHORISM_DIR = os.path.join(SCRIPT_DIR, "Aphorism")

# === ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ===
def is_valid_color(color):
    if not color or not isinstance(color, str):
        return False
    color = color.strip()
    if color.startswith('#'):
        return len(color) in (4, 7) and all(c in '0123456789ABCDEFabcdef' for c in color[1:])
    basic_colors = {
        'white', 'black', 'red', 'green', 'blue', 'yellow', 'cyan', 'magenta',
        'darkred', 'darkgreen', 'darkblue', 'darkorange', 'darkviolet', 'darkgray',
        'lightblue', 'lightgreen', 'lightyellow', 'orange', 'purple', 'brown',
        'gray', 'pink', 'gold', 'silver', 'lime', 'teal', 'navy', 'maroon'
    }
    return color.lower() in basic_colors

def parse_date_string(raw_date_str):
    clean_str = re.sub(r'^[А-Яа-я]{2}', '', raw_date_str.strip())
    parts = clean_str.split('/')
    if len(parts) < 2 or not parts[0].strip() or not parts[1].strip():
        return None, None, False
    
    try:
        day = int(parts[0].strip())
        month = int(parts[1].strip())
        if not (1 <= month <= 12):
            return None, None, False
        
        max_days = [31, 29 if today.year % 4 == 0 and (today.year % 100 != 0 or today.year % 400 == 0) else 28, 31, 30, 31, 30,
                    31, 31, 30, 31, 30, 31][month - 1]
        if not (1 <= day <= max_days):
            return None, None, False
        
        if len(parts) >= 3 and parts[2].strip():
            year_str = parts[2].strip()
            year_str = re.split(r'\s|[^0-9\-]', year_str)[0]
            if not year_str or not year_str.replace('-', '').isdigit():
                return None, None, False
            year = int(year_str)
            if year <= 0 or year > 9999:
                return None, None, False
            if year < 100:
                current_century = today.year // 100 * 100
                if today.year % 100 >= 50:
                    year = current_century + year if year < 50 else current_century - 100 + year
                else:
                    year = current_century + year if year < 70 else current_century - 100 + year
            date_obj = date(year, month, day)
            return date_obj, year, False
        else:
            # Для повторяющихся событий сохраняем "заглушку" года = 1900
            date_obj = date(1900, month, day)
            return date_obj, None, True
    except (ValueError, IndexError, TypeError):
        return None, None, False

def read_files(directory):
    all_dates = []
    today_date = date.today()
    
    if not os.path.exists(directory):
        return all_dates
    
    for filename in os.listdir(directory):
        if not filename.endswith(".txt"):
            continue
            
        filepath = os.path.join(directory, filename)
        headers = {"ОПИСАНИЕ": "", "СОБЫТИЕ": "", "ЦВЕТ": "", "ЦВЕТ_ИМЕНИ": ""}
        current_color = ""
        current_name_color = ""
        
        try:
            with open(filepath, "r", encoding="utf-8") as file:
                lines = file.readlines()
        except UnicodeDecodeError:
            try:
                with open(filepath, "r", encoding="windows-1251") as file:
                    lines = file.readlines()
            except Exception:
                continue
        
        for line in lines:
            stripped = line.strip()
            if not stripped.startswith(";"):
                break
            if ":" in stripped:
                try:
                    key, value = stripped[1:].split(":", 1)
                    key = key.strip().upper()
                    if key in headers:
                        headers[key] = value.strip()
                except ValueError:
                    continue
        
        current_color = headers.get("ЦВЕТ", "").strip()
        current_name_color = headers.get("ЦВЕТ_ИМЕНИ", "").strip()
        event_type_default = headers.get("СОБЫТИЕ", "").strip() or "Событие"
        
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith(";"):
                if stripped.startswith("; ЦВЕТ:"):
                    try:
                        current_color = stripped.split(":", 1)[1].strip()
                    except IndexError:
                        pass
                elif stripped.startswith("; ЦВЕТ_ИМЕНИ:"):
                    try:
                        current_name_color = stripped.split(":", 1)[1].strip()
                    except IndexError:
                        pass
                continue
            
            parts = stripped.split(maxsplit=1)
            if len(parts) < 2:
                continue
            
            date_str, name = parts
            date_obj, year, is_recurring = parse_date_string(date_str)
            if date_obj is None:
                continue
            
            age = None
            if year is not None and not is_recurring:
                age = today_date.year - year
                if (today_date.month, today_date.day) < (date_obj.month, date_obj.day):
                    age -= 1
            
            event_type = event_type_default
            all_dates.append((
                date_obj, name.strip(), age, event_type, 
                current_color, current_name_color, is_recurring, year
            ))
    
    return all_dates

def filter_dates_by_range(dates, days_back, days_forward):
    today_date = date.today()
    result = []
    
    for item in dates:
        date_obj, name, age, event_type, color, name_color, is_recurring, original_year = item
        try:
            if is_recurring or (original_year and date_obj.year < today_date.year):
                comparison_date = date(today_date.year, date_obj.month, date_obj.day)
            else:
                comparison_date = date_obj
            
            days_diff = (comparison_date - today_date).days
            
            if is_recurring or (original_year and date_obj.year < today_date.year):
                if days_diff < -180:
                    days_diff += 365
                elif days_diff > 180:
                    days_diff -= 365
            
            if -days_back <= days_diff <= days_forward:
                result.append((
                    date_obj, name, age, event_type, 
                    color, name_color, days_diff, is_recurring, original_year
                ))
        except (ValueError, OverflowError):
            continue
    
    past_events = [e for e in result if e[6] < 0]
    today_events = [e for e in result if e[6] == 0]
    future_events = [e for e in result if e[6] > 0]
    
    past_events.sort(key=lambda x: x[6])  # -3, -2, -1
    future_events.sort(key=lambda x: x[6])  # 1, 2, 3
    
    return past_events + today_events + future_events

def read_aphorisms(directory):
    aphorisms = []
    if not os.path.exists(directory):
        return aphorisms
    
    for filename in os.listdir(directory):
        if not filename.endswith(".txt"):
            continue
            
        filepath = os.path.join(directory, filename)
        try:
            with open(filepath, "r", encoding="utf-8") as file:
                lines = file.readlines()
        except UnicodeDecodeError:
            try:
                with open(filepath, "r", encoding="windows-1251") as file:
                    lines = file.readlines()
            except Exception:
                continue
        
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith(";"):
                aphorisms.append(stripped)
    
    return aphorisms

def open_file_in_editor(filepath):
    try:
        if sys.platform.startswith('win'):
            os.startfile(filepath)
        elif sys.platform == 'darwin':
            subprocess.call(('open', filepath))
        else:
            subprocess.call(['xdg-open', filepath])
    except Exception as e:
        messagebox.showerror("Ошибка", f"Не удалось открыть файл: {e}")

def create_gui(birthday_data, other_data, aphorisms):
    root = Tk()
    root.title("Birthday-pet")
    root.geometry("1024x800")
    
    global days_range_var, status_label, birthday_text, other_text
    days_range_var = IntVar(value=DAYS_RANGE)
    
    menubar = Menu(root)
    root.config(menu=menubar)
    
    file_menu = Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Файл", menu=file_menu)
    
    settings_menu = Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Настройки", menu=settings_menu)
    
    # === ФРЕЙМЫ С ЗАГОЛОВКАМИ ===
    birthday_frame = Frame(root, bd=2, relief="groove")
    birthday_frame.pack(fill=BOTH, expand=True, padx=5, pady=(5, 2))
    Label(birthday_frame, text="🎂 Дни рождения", font=("Arial", 11, "bold"), fg="darkred", anchor="w").pack(fill=X, padx=5, pady=(5, 0))
    
    other_frame = Frame(root, bd=2, relief="groove")
    other_frame.pack(fill=BOTH, expand=True, padx=5, pady=(2, 2))
    Label(other_frame, text="🎉 Другие события", font=("Arial", 11, "bold"), fg="darkblue", anchor="w").pack(fill=X, padx=5, pady=(5, 0))
    
    # === ТЕКСТОВЫЕ ВИДЖЕТЫ ===
    birthday_text = Text(birthday_frame, wrap="word", width=80, height=10, font=("Arial", 10), bg="#FFF8E1")
    birthday_scrollbar = Scrollbar(birthday_frame, orient=VERTICAL, command=birthday_text.yview)
    birthday_text.configure(yscrollcommand=birthday_scrollbar.set)
    
    other_text = Text(other_frame, wrap="word", width=80, height=10, font=("Arial", 10), bg="#E3F2FD")
    other_scrollbar = Scrollbar(other_frame, orient=VERTICAL, command=other_text.yview)
    other_text.configure(yscrollcommand=other_scrollbar.set)
    
    birthday_scrollbar.pack(side=RIGHT, fill=Y)
    birthday_text.pack(side=LEFT, fill=BOTH, expand=True, padx=5, pady=5)
    
    other_scrollbar.pack(side=RIGHT, fill=Y)
    other_text.pack(side=LEFT, fill=BOTH, expand=True, padx=5, pady=5)
    
    # === СТАТУС-БАР ===
    status_frame = Frame(root, bg="#e0e0e0", height=25)
    status_frame.pack(side=BOTTOM, fill=X, padx=5, pady=(0, 2))
    status_label = Label(
        status_frame, 
        text="", 
        font=("Arial", 9), 
        bg="#e0e0e0", 
        fg="#424242",
        anchor="w"
    )
    status_label.pack(fill=X, padx=5)
    
    # === БЕГУЩАЯ СТРОКА ===
    ticker_frame = Frame(root, bg="black")
    ticker_frame.pack(side=BOTTOM, fill=X, padx=5, pady=2)
    canvas = Canvas(ticker_frame, bg="black", height=30, highlightthickness=0)
    canvas.pack(fill=X)
    text_id = canvas.create_text(1024, 15, text="", fill="white", font=("Arial", 12), anchor="w")
    
    # === НАСТРОЙКИ ===
    def apply_days_range():
        global DAYS_RANGE
        DAYS_RANGE = days_range_var.get()
        config["days_range"] = DAYS_RANGE
        save_config(config)
        update_interface()
    
    def show_settings_dialog():
        dialog = Toplevel(root)
        dialog.title("Настройки")
        dialog.geometry("350x180")
        dialog.transient(root)
        dialog.grab_set()
        
        Label(dialog, text="Диапазон отображения событий:", font=("Arial", 10, "bold")).pack(pady=(10, 5))
        Label(dialog, text="Количество дней назад/вперёд:").pack()
        
        scale = Scale(
            dialog, 
            from_=1, 
            to=60,
            orient="horizontal", 
            variable=days_range_var,
            length=300,
            font=("Arial", 9)
        )
        scale.pack(pady=5)
        
        Button(dialog, text="Применить", command=lambda: [apply_days_range(), dialog.destroy()],
               font=("Arial", 10), bg="#4CAF50", fg="white", padx=10, pady=5).pack(pady=10)
    
    # === ГОРЯЧИЕ КЛАВИШИ ===
    def increase_range(event=None):
        new_val = min(days_range_var.get() + 1, 60)
        days_range_var.set(new_val)
        apply_days_range()
        return "break"
    
    def decrease_range(event=None):
        new_val = max(days_range_var.get() - 1, 1)
        days_range_var.set(new_val)
        apply_days_range()
        return "break"
    
    root.bind("<Control-equal>", increase_range)
    root.bind("<Control-plus>", increase_range)
    root.bind("<Control-minus>", decrease_range)
    root.bind("<Control-KP_Add>", increase_range)
    root.bind("<Control-KP_Subtract>", decrease_range)
    
    # === ФУНКЦИИ ОБНОВЛЕНИЯ ===
    def update_interface():
        new_birthday = read_files(BIRTHDAY_DIR)
        new_other = read_files(OTHER_DIR)
        new_aphorisms = read_aphorisms(APHORISM_DIR)
        
        birthday_text.config(state="normal")
        birthday_text.delete(1.0, END)
        other_text.config(state="normal")
        other_text.delete(1.0, END)
        
        filtered_bd = filter_dates_by_range(new_birthday, DAYS_RANGE, DAYS_RANGE)
        _update_text_widget(birthday_text, filtered_bd, "лет", "Дни рождения")
        
        filtered_ot = filter_dates_by_range(new_other, DAYS_RANGE, DAYS_RANGE)
        _update_text_widget(other_text, filtered_ot, "лет", "Другие события")
        
        today_bd = sum(1 for e in filtered_bd if e[6] == 0)
        today_ot = sum(1 for e in filtered_ot if e[6] == 0)
        total_bd = len(filtered_bd)
        total_ot = len(filtered_ot)
        status_label.config(text=f"🎂 ДР сегодня: {today_bd} | 🎉 Событий сегодня: {today_ot} | Диапазон: ±{DAYS_RANGE} дн. | Всего: {total_bd} ДР + {total_ot} событий")
        
        if new_aphorisms:
            canvas.itemconfig(text_id, text=random.choice(new_aphorisms))
        else:
            canvas.itemconfig(text_id, text="Нет афоризмов")
    
    def _update_text_widget(widget, events, age_word, section_name):
        today_date = date.today()
        widget.tag_configure("header", font=("Arial", 10, "bold"))
        widget.tag_configure("today", foreground="dark green", font=("Arial", 11, "bold"), background="#C8E6C9")
        widget.tag_configure("empty", font=("Arial", 10, "italic"), foreground="#757575")
        widget.tag_configure("debug", font=("Arial", 8), foreground="#9E9E9E")
        widget.tag_configure("name", font=("Arial", 10, "bold"))
        
        if not events:
            widget.insert(END, f"🕗 Нет событий в диапазоне ±{DAYS_RANGE} дней\n", "empty")
            widget.insert(END, f"💡 Совет: увеличьте диапазон (Ctrl +) или проверьте файлы в папке {section_name}\n", "debug")
            widget.config(state="disabled")
            return
        
        events_by_day = {}
        for item in events:
            date_obj, name, age, event_type, color, name_color, days_diff, is_recurring, original_year = item
            if days_diff not in events_by_day:
                events_by_day[days_diff] = []
            events_by_day[days_diff].append(item)
        
        past_days = sorted([d for d in events_by_day.keys() if d < 0])
        today_events = events_by_day.get(0, [])
        future_days = sorted([d for d in events_by_day.keys() if d > 0])
        
        # --- Прошедшие (самые давние сверху: 3 дня назад → 2 дня назад → Вчера) ---
        for days_diff in past_days:
            events_list = events_by_day[days_diff]
            header = "Вчера" if days_diff == -1 else f"{abs(days_diff)} дн. назад"
            widget.insert(END, f"\n{header}:\n", "header")
            
            for item in events_list:
                date_obj, name, age, event_type, color, name_color, days_diff, is_recurring, original_year = item
                event_type = event_type.strip() or "Событие"
                
                # === КЛЮЧЕВОЕ ИЗМЕНЕНИЕ: без года → без возраста ===
                if original_year is not None:
                    # Событие с годом — показываем полную дату и возраст
                    date_str = date_obj.strftime('%d/%m/%Y')
                    age_text = f" ({age} {age_word})" if age is not None else ""
                else:
                    # Повторяющееся событие — только день/месяц, без года и возраста
                    date_str = date_obj.strftime('%d/%m')
                    age_text = ""
                
                prefix = f"• {event_type}: {date_str} - "
                widget.insert(END, prefix)
                
                name_tags = ["name"]
                if name_color and is_valid_color(name_color):
                    tag_name = f"name_color_{name_color.replace('#', 'h').replace(' ', '_')}"
                    if tag_name not in widget.tag_names():
                        widget.tag_configure(tag_name, foreground=name_color, font=("Arial", 10, "bold"))
                    name_tags.append(tag_name)
                elif color and is_valid_color(color):
                    tag_name = f"color_{color.replace('#', 'h').replace(' ', '_')}"
                    if tag_name not in widget.tag_names():
                        widget.tag_configure(tag_name, foreground=color)
                    name_tags.append(tag_name)
                
                widget.insert(END, name, tuple(name_tags))
                widget.insert(END, f"{age_text}\n")
        
        # --- СЕГОДНЯ ---
        if today_events:
            widget.insert(END, "\n" + "─" * 40 + "\n", "debug")
            widget.insert(END, "\nСЕГОДНЯ 🎉\n", "today")
            widget.insert(END, "─" * 40 + "\n\n", "debug")
            
            for item in today_events:
                date_obj, name, age, event_type, color, name_color, days_diff, is_recurring, original_year = item
                event_type = event_type.strip() or "Событие"
                
                # === КЛЮЧЕВОЕ ИЗМЕНЕНИЕ: без года → без возраста ===
                if original_year is not None:
                    date_str = date_obj.strftime('%d/%m/%Y')
                    age_text = f" ({age} {age_word})" if age is not None else ""
                else:
                    date_str = date_obj.strftime('%d/%m')
                    age_text = ""
                
                prefix = f"🎂 {event_type}: {date_str} - "
                widget.insert(END, prefix, "today")
                
                name_tags = ["today", "name"]
                if name_color and is_valid_color(name_color):
                    tag_name = f"name_color_{name_color.replace('#', 'h')}_today"
                    if tag_name not in widget.tag_names():
                        widget.tag_configure(tag_name, foreground=name_color, font=("Arial", 11, "bold"))
                    name_tags.append(tag_name)
                elif color and is_valid_color(color):
                    tag_name = f"color_{color.replace('#', 'h')}_today"
                    if tag_name not in widget.tag_names():
                        widget.tag_configure(tag_name, foreground=color, font=("Arial", 11, "bold"))
                    name_tags.append(tag_name)
                
                widget.insert(END, name, tuple(name_tags))
                widget.insert(END, f"{age_text}\n", "today")
        
        # --- Будущие ---
        for days_diff in future_days:
            events_list = events_by_day[days_diff]
            header = "Завтра" if days_diff == 1 else f"Через {days_diff} дн."
            widget.insert(END, f"\n{header}:\n", "header")
            
            for item in events_list:
                date_obj, name, age, event_type, color, name_color, days_diff, is_recurring, original_year = item
                event_type = event_type.strip() or "Событие"
                
                # === КЛЮЧЕВОЕ ИЗМЕНЕНИЕ: без года → без возраста ===
                if original_year is not None:
                    date_str = date_obj.strftime('%d/%m/%Y')
                    age_text = f" ({age} {age_word})" if age is not None else ""
                else:
                    date_str = date_obj.strftime('%d/%m')
                    age_text = ""
                
                prefix = f"• {event_type}: {date_str} - "
                widget.insert(END, prefix)
                
                name_tags = ["name"]
                if name_color and is_valid_color(name_color):
                    tag_name = f"name_color_{name_color.replace('#', 'h').replace(' ', '_')}"
                    if tag_name not in widget.tag_names():
                        widget.tag_configure(tag_name, foreground=name_color, font=("Arial", 10, "bold"))
                    name_tags.append(tag_name)
                elif color and is_valid_color(color):
                    tag_name = f"color_{color.replace('#', 'h').replace(' ', '_')}"
                    if tag_name not in widget.tag_names():
                        widget.tag_configure(tag_name, foreground=color)
                    name_tags.append(tag_name)
                
                widget.insert(END, name, tuple(name_tags))
                widget.insert(END, f"{age_text}\n")
        
        widget.config(state="disabled")
        if today_events:
            idx = widget.search("СЕГОДНЯ", "1.0", stopindex=END)
            if idx:
                widget.see(idx)
    
    def sync_github():
        repo_dir = SCRIPT_DIR
        try:
            result = subprocess.run(["git", "pull"], cwd=repo_dir, capture_output=True, text=True, check=True)
            subprocess.run(["git", "add", "."], cwd=repo_dir, capture_output=True, text=True, check=True)
            commit_result = subprocess.run(["git", "commit", "-m", "autosync"], cwd=repo_dir, capture_output=True, text=True)
            push_result = subprocess.run(["git", "push"], cwd=repo_dir, capture_output=True, text=True)
            
            message = f"Git Pull:\n{result.stdout}\n\nGit Commit:\n{commit_result.stdout or commit_result.stderr}\n\nGit Push:\n{push_result.stdout + push_result.stderr}"
            messagebox.showinfo("Git Sync", message[:1000] + "..." if len(message) > 1000 else message)
            update_interface()
        except subprocess.CalledProcessError as e:
            messagebox.showerror("Git Sync", f"Ошибка:\n{e.stderr or str(e)}")
        except FileNotFoundError:
            messagebox.showerror("Git Sync", "Команда 'git' не найдена. Установите Git.")
        except Exception as e:
            messagebox.showerror("Git Sync", f"Не удалось выполнить git sync:\n{e}")
    
    def scroll_text():
        canvas.move(text_id, -2, 0)
        coords = canvas.coords(text_id)
        if not coords:
            return
        x = coords[0]
        bbox = canvas.bbox(text_id)
        if bbox and x < -bbox[2]:
            canvas.coords(text_id, 1024, 15)
            aphorisms_list = read_aphorisms(APHORISM_DIR)
            if aphorisms_list:
                canvas.itemconfig(text_id, text=random.choice(aphorisms_list))
        root.after(20, scroll_text)
    
    # === ИНИЦИАЛИЗАЦИЯ ===
    update_interface()
    aphorisms_list = read_aphorisms(APHORISM_DIR)
    if aphorisms_list:
        canvas.itemconfig(text_id, text=random.choice(aphorisms_list))
    scroll_text()
    
    # === МЕНЮ ===
    def edit_file():
        filename = filedialog.askopenfilename(
            title="Выберите файл для редактирования",
            filetypes=[("Текстовые файлы", "*.txt")],
            initialdir=SCRIPT_DIR
        )
        if filename:
            open_file_in_editor(filename)
    
    file_menu.add_command(label="Редактировать файл", command=edit_file)
    file_menu.add_command(label="Обновить данные", command=update_interface)
    file_menu.add_command(label="Засинкаться с github", command=sync_github)
    file_menu.add_separator()
    if create_isc:
        file_menu.add_command(label="Сгенерировать .ics (для календаря)", command=create_isc.main)
    else:
        file_menu.add_command(label="Сгенерировать .ics (недоступно)", state="disabled")
    file_menu.add_separator()
    file_menu.add_command(label="Выход", command=root.destroy)
    
    settings_menu.add_command(label="Диапазон отображения...", command=show_settings_dialog)
    settings_menu.add_separator()
    settings_menu.add_command(label="Горячие клавиши", command=lambda: messagebox.showinfo(
        "Горячие клавиши",
        "Ctrl + / Ctrl = : увеличить диапазон на 1 день\n"
        "Ctrl -          : уменьшить диапазон на 1 день\n"
        "(работает на основной и цифровой клавиатурах)"
    ))
    
    root.mainloop()

def main():
    print("🔍 Загрузка данных...")
    birthday_data = read_files(BIRTHDAY_DIR)
    other_data = read_files(OTHER_DIR)
    aphorisms = read_aphorisms(APHORISM_DIR)
    print(f"✅ Загружено: {len(birthday_data)} дней рождений, {len(other_data)} других событий, {len(aphorisms)} афоризмов")
    create_gui(birthday_data, other_data, aphorisms)

if __name__ == "__main__":
    main()